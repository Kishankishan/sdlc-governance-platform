"""End-to-End Traceable Compliance Evidence Bundle Compiler."""

import hashlib
import json
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import (
    ApprovalRequest,
    BlackboardSnapshot,
    CouncilExecution,
    EvidenceBundle,
    Finding,
    Requirement,
)


class EvidenceService:
    """Compiles end-to-end Requirements -> Code -> Tests -> Release compliance evidence."""

    @staticmethod
    async def compile_bundle(
        db: AsyncSession,
        *,
        org_id: str,
        project_id: str,
        created_by: str,
    ) -> EvidenceBundle:
        reqs = list(
            (await db.execute(select(Requirement).where(Requirement.org_id == org_id, Requirement.project_id == project_id)))
            .scalars()
            .all()
        )
        councils = list(
            (
                await db.execute(
                    select(CouncilExecution).where(
                        CouncilExecution.org_id == org_id, CouncilExecution.project_id == project_id
                    )
                )
            )
            .scalars()
            .all()
        )
        findings = list(
            (await db.execute(select(Finding).where(Finding.org_id == org_id, Finding.project_id == project_id)))
            .scalars()
            .all()
        )
        approvals = list(
            (
                await db.execute(
                    select(ApprovalRequest).where(
                        ApprovalRequest.org_id == org_id, ApprovalRequest.project_id == project_id
                    )
                )
            )
            .scalars()
            .all()
        )
        snapshots = list(
            (
                await db.execute(
                    select(BlackboardSnapshot).where(
                        BlackboardSnapshot.org_id == org_id,
                        BlackboardSnapshot.project_id == project_id,
                        BlackboardSnapshot.scope == "central",
                    )
                )
            )
            .scalars()
            .all()
        )

        total_reqs = len(reqs)
        traced_reqs = sum(1 for r in reqs if len(r.linked_tests or []) > 0)
        traceability_pct = round((traced_reqs / total_reqs) * 100.0, 2) if total_reqs > 0 else 100.0

        bundle_payload: dict[str, Any] = {
            "project_id": project_id,
            "requirements_summary": {
                "total": total_reqs,
                "traced_to_tests": traced_reqs,
                "traceability_pct": traceability_pct,
                "items": [
                    {
                        "req_id": r.req_id,
                        "title": r.title,
                        "status": r.status,
                        "linked_tests": r.linked_tests,
                        "linked_commits": r.linked_commits,
                    }
                    for r in reqs
                ],
            },
            "councils_executed": [
                {
                    "id": c.id,
                    "council_id": c.council_id,
                    "council_name": c.council_name,
                    "status": c.status,
                    "summary": c.summary,
                }
                for c in councils
            ],
            "findings_summary": {
                "total": len(findings),
                "open_critical": sum(1 for f in findings if f.status == "Open" and f.severity == "Critical"),
                "open_high": sum(1 for f in findings if f.status == "Open" and f.severity == "High"),
            },
            "human_approvals": [
                {
                    "id": a.id,
                    "action_type": a.action_type,
                    "title": a.title,
                    "status": a.status,
                    "decided_by": a.decided_by,
                }
                for a in approvals
            ],
            "central_blackboard_versions": [
                {
                    "version": s.version_number,
                    "version_hash": s.version_hash,
                    "previous_version_hash": s.previous_version_hash,
                    "reason": s.reason,
                }
                for s in snapshots
            ],
        }

        bundle_hash = hashlib.sha256(
            json.dumps(bundle_payload, sort_keys=True, default=str).encode("utf-8")
        ).hexdigest()

        bundle = EvidenceBundle(
            org_id=org_id,
            project_id=project_id,
            bundle_hash=bundle_hash,
            traceability_pct=traceability_pct,
            bundle_payload=bundle_payload,
            created_by=created_by,
        )
        db.add(bundle)
        await db.flush()
        return bundle
