"""Human-in-the-Loop Approvals & Deterministic Policy Evaluation Endpoints."""

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_tenant_project, require_permission
from app.core.security import Permission
from app.db.models import ApprovalRequest, Project, User
from app.db.session import get_db
from app.schemas.schemas import ApprovalDecisionRequest, PolicyEvaluateRequest
from app.services.blackboard_service import BlackboardService
from app.services.cache_service import CacheService
from app.services.policy_engine import PolicyEngine
from app.services.session_recorder import SessionRecorderService

router = APIRouter(prefix="/approvals", tags=["Human Approvals & Policy Gates"])


@router.get("/projects/{project_id}")
async def list_approvals(
    project: Project = Depends(get_tenant_project),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permission(Permission.DASHBOARD_VIEW)),
):
    rows = (
        await db.execute(
            select(ApprovalRequest)
            .where(ApprovalRequest.project_id == project.id, ApprovalRequest.org_id == current_user.org_id)
            .order_by(ApprovalRequest.created_at.desc())
        )
    ).scalars().all()
    return [
        {
            "id": a.id,
            "action_type": a.action_type,
            "title": a.title,
            "description": a.description,
            "requested_by": a.requested_by,
            "status": a.status,
            "decided_by": a.decided_by,
            "decision_note": a.decision_note,
            "created_at": a.created_at,
            "decided_at": a.decided_at,
        }
        for a in rows
    ]


@router.post("/{approval_id}/decide")
async def decide_approval(
    approval_id: str,
    payload: ApprovalDecisionRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permission(Permission.APPROVAL_DECIDE)),
):
    approval = (
        await db.execute(
            select(ApprovalRequest).where(
                ApprovalRequest.id == approval_id, ApprovalRequest.org_id == current_user.org_id
            )
        )
    ).scalar_one_or_none()
    if not approval:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Approval request not found.")
    if approval.status != "Pending":
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Approval request already decided.")

    approval.status = payload.decision
    approval.decided_by = current_user.id
    approval.decision_note = payload.decision_note
    approval.decided_at = datetime.now(timezone.utc)

    # If approved and carries a proposed Central Blackboard commit, execute Validated Write Protocol
    committed_version = None
    if payload.decision == "Approved" and approval.payload.get("proposed_central_state"):
        snapshot = await BlackboardService.commit_snapshot(
            db,
            org_id=current_user.org_id,
            project_id=approval.project_id,
            scope="central",
            state_payload=approval.payload["proposed_central_state"],
            requesting_council=approval.requested_by,
            validating_orchestrator_id="sys_high_level_orchestrator",
            committed_by_agent="Central Memory Maintenance & Update Agent",
            reason=f"Human-approved ({current_user.email}): {approval.title}",
        )
        committed_version = snapshot.version_number

    await SessionRecorderService.append_audit_event(
        db,
        org_id=current_user.org_id,
        project_id=approval.project_id,
        actor_id=current_user.id,
        action=f"approval.{payload.decision.lower()}",
        resource_type="approval_request",
        resource_id=approval.id,
        result="Success",
        details={"action_type": approval.action_type, "committed_bb_version": committed_version},
    )
    await CacheService.invalidate_project(current_user.org_id, approval.project_id)
    await db.commit()
    return {
        "id": approval.id,
        "status": approval.status,
        "committed_central_bb_version": committed_version,
    }


@router.post("/projects/{project_id}/policy/evaluate")
async def evaluate_release_policy(
    payload: PolicyEvaluateRequest,
    project: Project = Depends(get_tenant_project),
    current_user: User = Depends(require_permission(Permission.DASHBOARD_VIEW)),
):
    return await PolicyEngine.evaluate_release_gate(payload.model_dump())
