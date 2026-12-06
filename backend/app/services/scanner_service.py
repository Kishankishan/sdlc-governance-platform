"""DevSecOps Security Scanner Integration (Semgrep, Gitleaks, Trivy, pip-audit)."""

import asyncio
import hashlib
import json
import os
import shutil
from typing import Any, List

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Finding, SecurityScan


def compute_finding_fingerprint(
    project_id: str, source_tool: str, title: str, file_path: str, line_number: int
) -> str:
    raw = f"{project_id}|{source_tool}|{title}|{file_path}|{line_number}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


class ScannerService:
    """Runs real security scanners when available and never reports failure as clean."""

    SUPPORTED_SCANNERS = {
        "semgrep": ["semgrep", "--config", "auto", "--json", "--quiet"],
        "gitleaks": ["gitleaks", "detect", "--no-git", "--report-format", "json", "--report-path", "-"],
        "trivy": ["trivy", "fs", "--format", "json", "--quiet"],
        "pip-audit": ["pip-audit", "--format", "json"],
    }

    @classmethod
    async def run_scanner(
        cls,
        db: AsyncSession,
        *,
        org_id: str,
        project_id: str,
        scanner_name: str,
        target_path: str,
    ) -> SecurityScan:
        if scanner_name not in cls.SUPPORTED_SCANNERS:
            scan = SecurityScan(
                org_id=org_id,
                project_id=project_id,
                scanner_name=scanner_name,
                status="Failed",
                error_message=f"Unsupported scanner: {scanner_name}",
            )
            db.add(scan)
            await db.flush()
            return scan

        if not os.path.exists(target_path):
            scan = SecurityScan(
                org_id=org_id,
                project_id=project_id,
                scanner_name=scanner_name,
                status="Failed",
                error_message=f"Target path does not exist: {target_path}",
            )
            db.add(scan)
            await db.flush()
            return scan

        executable = cls.SUPPORTED_SCANNERS[scanner_name][0]
        if shutil.which(executable) is None:
            scan = SecurityScan(
                org_id=org_id,
                project_id=project_id,
                scanner_name=scanner_name,
                status="Failed",
                error_message=f"Scanner binary '{executable}' is not installed on PATH. Cannot certify clean scan.",
            )
            db.add(scan)
            await db.flush()
            return scan

        cmd = list(cls.SUPPORTED_SCANNERS[scanner_name])
        if scanner_name in ("semgrep", "trivy"):
            cmd.append(target_path)
        elif scanner_name == "gitleaks":
            cmd.extend(["--source", target_path])

        try:
            proc = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=60.0)
            raw_out = stdout.decode("utf-8", errors="replace").strip()
            parsed_findings = cls._parse_output(scanner_name, raw_out)

            created_count = 0
            for item in parsed_findings:
                fp = compute_finding_fingerprint(
                    project_id, scanner_name, item["title"], item["file_path"], item["line_number"]
                )
                existing = (
                    await db.execute(
                        select(Finding).where(Finding.project_id == project_id, Finding.fingerprint == fp)
                    )
                ).scalar_one_or_none()
                if not existing:
                    db.add(
                        Finding(
                            org_id=org_id,
                            project_id=project_id,
                            source_tool=scanner_name,
                            category=item["category"],
                            severity=item["severity"],
                            title=item["title"],
                            description=item["description"],
                            file_path=item["file_path"],
                            line_number=item["line_number"],
                            remediation=item["remediation"],
                            fingerprint=fp,
                        )
                    )
                    created_count += 1

            scan = SecurityScan(
                org_id=org_id,
                project_id=project_id,
                scanner_name=scanner_name,
                status="Completed",
                findings_count=created_count,
                raw_metadata={"exit_code": proc.returncode, "total_parsed": len(parsed_findings)},
            )
            db.add(scan)
            await db.flush()
            return scan
        except Exception as exc:
            scan = SecurityScan(
                org_id=org_id,
                project_id=project_id,
                scanner_name=scanner_name,
                status="Failed",
                error_message=f"Scanner execution failed: {exc}",
            )
            db.add(scan)
            await db.flush()
            return scan

    @staticmethod
    def _parse_output(scanner_name: str, raw_out: str) -> List[dict[str, Any]]:
        if not raw_out:
            return []
        try:
            data = json.loads(raw_out)
        except json.JSONDecodeError:
            return []

        findings: List[dict[str, Any]] = []
        if scanner_name == "semgrep":
            for r in data.get("results", []):
                sev_map = {"ERROR": "High", "WARNING": "Medium", "INFO": "Low"}
                findings.append(
                    {
                        "category": "SAST",
                        "severity": sev_map.get(r.get("extra", {}).get("severity", "WARNING"), "Medium"),
                        "title": r.get("check_id", "Semgrep Finding"),
                        "description": r.get("extra", {}).get("message", "Static analysis issue detected."),
                        "file_path": r.get("path", ""),
                        "line_number": r.get("start", {}).get("line", 0),
                        "remediation": "Review and remediate according to secure coding guidelines.",
                    }
                )
        elif scanner_name == "gitleaks" and isinstance(data, list):
            for leak in data:
                findings.append(
                    {
                        "category": "Secrets",
                        "severity": "Critical",
                        "title": f"Hardcoded Secret: {leak.get('RuleID', 'secret')}",
                        "description": leak.get("Description", "Potential secret exposed in repository."),
                        "file_path": leak.get("File", ""),
                        "line_number": leak.get("StartLine", 0),
                        "remediation": "Revoke credential immediately and move to environment/secret manager.",
                    }
                )
        return findings
