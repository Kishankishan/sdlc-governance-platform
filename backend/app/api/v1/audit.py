"""Two-Tier Session Records, Append-Only Audit Events, and Evidence Bundles."""

from fastapi import APIRouter, Depends, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_tenant_project, require_permission
from app.core.security import Permission
from app.db.models import AuditEvent, EvidenceBundle, Project, SessionRecord, User
from app.db.session import get_db
from app.services.evidence_service import EvidenceService
from app.services.session_recorder import SessionRecorderService

router = APIRouter(prefix="/audit", tags=["Audit, Sessions & Evidence"])


@router.get("/projects/{project_id}/sessions")
async def list_session_records(
    tier: str | None = None,
    project: Project = Depends(get_tenant_project),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permission(Permission.AUDIT_VIEW)),
):
    stmt = select(SessionRecord).where(
        SessionRecord.project_id == project.id, SessionRecord.org_id == current_user.org_id
    )
    if tier:
        stmt = stmt.where(SessionRecord.tier == tier)
    rows = (await db.execute(stmt.order_by(SessionRecord.created_at.desc()).limit(100))).scalars().all()
    return [
        {
            "id": r.id,
            "council_execution_id": r.council_execution_id,
            "tier": r.tier,
            "recorder_agent": r.recorder_agent,
            "event_type": r.event_type,
            "payload": r.payload,
            "created_at": r.created_at,
        }
        for r in rows
    ]


@router.get("/events")
async def list_audit_events(
    limit: int = 100,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permission(Permission.AUDIT_VIEW)),
):
    rows = (
        await db.execute(
            select(AuditEvent)
            .where(AuditEvent.org_id == current_user.org_id)
            .order_by(AuditEvent.created_at.desc())
            .limit(limit)
        )
    ).scalars().all()
    return [
        {
            "id": e.id,
            "actor_id": e.actor_id,
            "action": e.action,
            "resource_type": e.resource_type,
            "resource_id": e.resource_id,
            "result": e.result,
            "event_hash": e.event_hash,
            "previous_hash": e.previous_hash,
            "created_at": e.created_at,
        }
        for e in rows
    ]


@router.get("/verify")
async def verify_audit_chain(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permission(Permission.AUDIT_VIEW)),
):
    return await SessionRecorderService.verify_audit_chain(db, current_user.org_id)


@router.post("/projects/{project_id}/evidence/compile", status_code=status.HTTP_201_CREATED)
async def compile_evidence_bundle(
    project: Project = Depends(get_tenant_project),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permission(Permission.AUDIT_EXPORT)),
):
    bundle = await EvidenceService.compile_bundle(
        db, org_id=current_user.org_id, project_id=project.id, created_by=current_user.id
    )
    await SessionRecorderService.append_audit_event(
        db,
        org_id=current_user.org_id,
        project_id=project.id,
        actor_id=current_user.id,
        action="evidence.compiled",
        resource_type="evidence_bundle",
        resource_id=bundle.id,
        result="Success",
        details={"bundle_hash": bundle.bundle_hash},
    )
    await db.commit()
    return {
        "id": bundle.id,
        "bundle_hash": bundle.bundle_hash,
        "traceability_pct": bundle.traceability_pct,
        "bundle_payload": bundle.bundle_payload,
        "created_at": bundle.created_at,
    }


@router.get("/projects/{project_id}/evidence")
async def list_evidence_bundles(
    project: Project = Depends(get_tenant_project),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permission(Permission.AUDIT_VIEW)),
):
    rows = (
        await db.execute(
            select(EvidenceBundle)
            .where(EvidenceBundle.project_id == project.id, EvidenceBundle.org_id == current_user.org_id)
            .order_by(EvidenceBundle.created_at.desc())
        )
    ).scalars().all()
    return [
        {
            "id": b.id,
            "bundle_hash": b.bundle_hash,
            "traceability_pct": b.traceability_pct,
            "bundle_payload": b.bundle_payload,
            "created_at": b.created_at,
        }
        for b in rows
    ]
