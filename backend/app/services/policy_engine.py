"""Deterministic Policy-as-Code Engine (OPA HTTP + built-in <500ms rule engine)."""

import time
from typing import Any
import httpx

from app.core.config import get_settings


class PolicyEngine:
    """Evaluates SDLC governance policies deterministically."""

    @staticmethod
    async def evaluate_release_gate(context: dict[str, Any]) -> dict[str, Any]:
        start = time.perf_counter()
        settings = get_settings()

        # Try external OPA server if configured
        if settings.OPA_URL:
            try:
                async with httpx.AsyncClient(timeout=0.4) as client:
                    resp = await client.post(settings.OPA_URL, json={"input": context})
                    if resp.status_code == 200:
                        data = resp.json().get("result", {})
                        elapsed_ms = round((time.perf_counter() - start) * 1000, 2)
                        return {
                            "engine": "opa",
                            "allow_release": bool(data.get("allow_release", False)),
                            "denials": list(data.get("deny", [])),
                            "latency_ms": elapsed_ms,
                        }
            except Exception:
                pass  # Fall back to deterministic in-process Rego-equivalent evaluator

        denials: list[str] = []
        if context.get("scanner_failed", False):
            denials.append("Security scanner execution failed; cannot mark compliance gate as clean.")
        if context.get("req_traceability_pct", 0) < 100:
            denials.append(
                f"Requirement traceability is {context.get('req_traceability_pct', 0)}%; 100% is required."
            )
        if context.get("critical_unresolved_findings", 0) > 0:
            denials.append(
                f"{context.get('critical_unresolved_findings')} unresolved Critical security/code findings."
            )
        if not context.get("cicd_passed", False):
            denials.append("CI/CD determinism and coverage gates have not passed.")
        if not context.get("human_approved", False):
            denials.append("Explicit Human-in-the-Loop release approval is required.")

        if context.get("project_license") == "proprietary":
            for lic in context.get("detected_licenses", []):
                if str(lic).upper().startswith("GPL"):
                    denials.append(f"Restrictive OSS license detected in proprietary project: {lic}")

        elapsed_ms = round((time.perf_counter() - start) * 1000, 2)
        return {
            "engine": "deterministic-builtin",
            "allow_release": len(denials) == 0,
            "denials": denials,
            "latency_ms": elapsed_ms,
        }
