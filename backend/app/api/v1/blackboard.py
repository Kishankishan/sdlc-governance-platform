"""3D Versioned Blackboard & Validated Write Protocol Endpoints."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_tenant_project, require_permission
from app.core.security import Permission
from app.db.models import Project, User
from app.db.session import get_db
from app.schemas.schemas import BlackboardChangeRequest, BlackboardRollbackRequest
from app.services.blackboard_service import BlackboardService
from app.services.cache_service import CacheService
from app.services.session_recorder import SessionRecorderService

router = APIRouter(prefix="/blackboard", tags=["3D Blackboard"])


@router.get("/projects/{project_id}/central")
async def read_central_blackboard(
    limit: int = 20,
    project: Project = Depends(get_tenant_project),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permission(Permission.DASHBOARD_VIEW)),
):
    history = await BlackboardService.get_history(db, current_user.org_id, project.id, scope="central", limit=limit)
    return [
        {
            "id": s.id,
            "version_number": s.version_number,
            "version_hash": s.version_hash,
            "previous_version_hash": s.previous_version_hash,
            "requesting_council": s.requesting_council,
            "validating_orchestrator_id": s.validating_orchestrator_id,
            "committed_by_agent": s.committed_by_agent,
            "reason": s.reason,
            "state_payload": s.state_payload,
            "created_at": s.created_at,
        }
        for s in history
    ]


@router.post("/projects/{project_id}/central/commit-request", status_code=status.HTTP_201_CREATED)
async def submit_central_commit_request(
    payload: BlackboardChangeRequest,
    project: Project = Depends(get_tenant_project),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permission(Permission.BLACKBOARD_COMMIT)),
):
    """
    Executes the Validated Write Protocol:
    1. Council submits change request
    2. High-Level Orchestration Agent validates
    3. Central Memory Maintenance & Update Agent commits new 3D snapshot
    """
    try:
        snapshot = await BlackboardService.commit_snapshot(
            db,
            org_id=current_user.org_id,
            project_id=project.id,
            scope="central",
            state_payload=payload.state_patch,
            requesting_council=payload.requesting_council,
            validating_orchestrator_id="sys_high_level_orchestrator",
            committed_by_agent="Central Memory Maintenance & Update Agent",
            reason=payload.reason,
            expected_version=payload.expected_version,
        )
        await SessionRecorderService.append_audit_event(
            db,
            org_id=current_user.org_id,
            project_id=project.id,
            actor_id=current_user.id,
            action="blackboard.central_commit",
            resource_type="blackboard_snapshot",
            resource_id=snapshot.id,
            result="Success",
            details={"version": snapshot.version_number, "reason": payload.reason},
        )
        await CacheService.invalidate_project(current_user.org_id, project.id)
        await db.commit()
    except (ValueError, PermissionError) as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc))

    return {
        "id": snapshot.id,
        "version_number": snapshot.version_number,
        "version_hash": snapshot.version_hash,
        "previous_version_hash": snapshot.previous_version_hash,
    }


@router.post("/projects/{project_id}/central/rollback", status_code=status.HTTP_201_CREATED)
async def rollback_central_blackboard(
    payload: BlackboardRollbackRequest,
    project: Project = Depends(get_tenant_project),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permission(Permission.BLACKBOARD_COMMIT)),
):
    try:
        snapshot = await BlackboardService.rollback(
            db,
            org_id=current_user.org_id,
            project_id=project.id,
            scope="central",
            target_version=payload.target_version,
            validating_orchestrator_id="sys_high_level_orchestrator",
            reason=payload.reason,
        )
        await CacheService.invalidate_project(current_user.org_id, project.id)
        await db.commit()
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))

    return {"version_number": snapshot.version_number, "version_hash": snapshot.version_hash, "reason": snapshot.reason}


@router.get("/projects/{project_id}/councils/{council_id}")
async def read_isolated_council_blackboard(
    council_id: str,
    limit: int = 10,
    project: Project = Depends(get_tenant_project),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permission(Permission.DASHBOARD_VIEW)),
):
    history = await BlackboardService.get_history(db, current_user.org_id, project.id, scope=council_id, limit=limit)
    return [
        {
            "id": s.id,
            "scope": s.scope,
            "version_number": s.version_number,
            "version_hash": s.version_hash,
            "reason": s.reason,
            "state_payload": s.state_payload,
            "created_at": s.created_at,
        }
        for s in history
    ]
