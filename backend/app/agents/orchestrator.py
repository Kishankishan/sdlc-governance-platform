"""Layer 1 High-Level Orchestration Agent."""

from datetime import datetime, timezone
from typing import Any, Optional

from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.patterns import execute_council_pattern
from app.agents.registry import COUNCIL_MAP
from app.db.models import ApprovalRequest, CouncilExecution
from app.services.blackboard_service import BlackboardService
from app.services.cache_service import CacheService
from app.services.session_recorder import SessionRecorderService


class HighLevelOrchestrator:
    """Central router, policy validator, and deep-reasoning escalation handler."""

    @staticmethod
    async def run_council(
        db: AsyncSession,
        *,
        org_id: str,
        project_id: str,
        council_id: str,
        triggered_by: str,
        artifact_context: Optional[dict[str, Any]] = None,
        max_iterations: int = 2,
        escalate_to_llm: bool = False,
        request_central_commit: bool = True,
    ) -> CouncilExecution:
        if council_id not in COUNCIL_MAP:
            raise ValueError(f"Unknown council_id: '{council_id}'")

        council = COUNCIL_MAP[council_id]
        context = dict(artifact_context or {})

        # Read-only Central Blackboard context injection
        central_bb = await BlackboardService.get_latest(db, org_id, project_id, scope="central")
        context["central_blackboard_version"] = central_bb.version_number if central_bb else 0

        execution = CouncilExecution(
            org_id=org_id,
            project_id=project_id,
            council_id=council.id,
            council_name=council.name,
            operating_mode=council.operating_mode,
            status="Running",
            triggered_by=triggered_by,
            escalated_to_llm=escalate_to_llm,
            started_at=datetime.now(timezone.utc),
        )
        db.add(execution)
        await db.flush()

        result = await execute_council_pattern(
            db,
            org_id=org_id,
            project_id=project_id,
            council=council,
            council_execution_id=execution.id,
            artifact_context=context,
            max_iterations=max_iterations,
            escalate=escalate_to_llm,
        )

        requires_human_approval = council_id in ("release_readiness", "auditor") or request_central_commit
        execution.status = "Requires Approval" if requires_human_approval else "Completed"
        execution.iterations = result["iterations"]
        execution.summary = (
            f"{council.name} completed {len(result['outputs'])} agent checks "
            f"(Isolated BB v{result['isolated_blackboard_version']})."
        )
        execution.report_payload = result
        execution.completed_at = datetime.now(timezone.utc)

        # Tier 2: High-Level Session Recording
        await SessionRecorderService.record_high_level(
            db,
            org_id=org_id,
            project_id=project_id,
            council_execution_id=execution.id,
            event_type="council_decision",
            payload={
                "council_id": council.id,
                "status": execution.status,
                "summary": execution.summary,
                "escalated_to_llm": escalate_to_llm,
            },
        )

        # Human-in-the-Loop Approval Gate for Central Blackboard commit / Release
        if requires_human_approval:
            action_type = "release" if council_id == "release_readiness" else "blackboard_commit"
            approval = ApprovalRequest(
                org_id=org_id,
                project_id=project_id,
                action_type=action_type,
                title=f"Approve {council.name} Output & Central Blackboard Commit",
                description=execution.summary,
                requested_by=council.id,
                status="Pending",
                payload={
                    "council_execution_id": execution.id,
                    "council_id": council.id,
                    "isolated_bb_version": result["isolated_blackboard_version"],
                    "proposed_central_state": {
                        f"council_{council.id}": {
                            "execution_id": execution.id,
                            "summary": execution.summary,
                            "completed_at": execution.completed_at.isoformat(),
                        }
                    },
                },
            )
            db.add(approval)

        await SessionRecorderService.append_audit_event(
            db,
            org_id=org_id,
            project_id=project_id,
            actor_id=triggered_by,
            action="council.executed",
            resource_type="council_execution",
            resource_id=execution.id,
            result=execution.status,
            details={"council_id": council.id, "escalated": escalate_to_llm},
        )

        await CacheService.invalidate_project(org_id, project_id)
        await db.flush()
        return execution
