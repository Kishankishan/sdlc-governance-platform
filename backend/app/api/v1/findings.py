"""Security & Code Quality Findings, Scanner Execution, and Suppression Endpoints."""

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_tenant_project, require_permission
from app.core.security import Permission
from app.db.models import Finding, Project, SecurityScan, User
from app.db.session import get_db
from app.schemas.schemas import FindingCreate, FindingSuppressRequest, ScannerRunRequest
from app.services.cache_service import CacheService
from app.services.scanner_service import ScannerService, compute_finding_fingerprint
from app.services.session_recorder import SessionRecorderService

router = APIRouter(prefix="/findings", tags=["Findings & Security Scanners"])


@router.get("/projects/{project_id}")
async def list_findings(
    severity: Optional[str] = None,
    status_filter: Optional[str] = None,
    project: Project = Depends(get_tenant_project),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permission(Permission.FINDINGS_VIEW)),
):
    stmt = select(Finding).where(Finding.project_id == project.id, Finding.org_id == current_user.org_id)
    if severity:
        stmt = stmt.where(Finding.severity == severity)
    if status_filter:
        stmt = stmt.where(Finding.status == status_filter)
    rows = (await db.execute(stmt.order_by(Finding.created_at.desc()))).scalars().all()
    return [
        {
            "id": f.id,
            "source_tool": f.source_tool,
            "category": f.category,
            "severity": f.severity,
            "status": f.status,
            "title": f.title,
            "description": f.description,
            "file_path": f.file_path,
            "line_number": f.line_number,
            "req_id": f.req_id,
            "remediation": f.remediation,
            "created_at": f.created_at,
        }
        for f in rows
    ]


@router.post("/projects/{project_id}", status_code=status.HTTP_201_CREATED)
async def create_finding(
    payload: FindingCreate,
    project: Project = Depends(get_tenant_project),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permission(Permission.FINDINGS_REMEDIATE)),
):
    fp = compute_finding_fingerprint(
        project.id, payload.source_tool, payload.title, payload.file_path, payload.line_number
    )
    existing = (
        await db.execute(select(Finding).where(Finding.project_id == project.id, Finding.fingerprint == fp))
    ).scalar_one_or_none()
    if existing:
        return {"id": existing.id, "deduplicated": True}

    finding = Finding(
        org_id=current_user.org_id,
        project_id=project.id,
        source_tool=payload.source_tool,
        category=payload.category,
        severity=payload.severity,
        title=payload.title,
        description=payload.description,
        file_path=payload.file_path,
        line_number=payload.line_number,
        req_id=payload.req_id,
        remediation=payload.remediation,
        fingerprint=fp,
    )
    db.add(finding)
    await CacheService.invalidate_project(current_user.org_id, project.id)
    await db.commit()
    return {"id": finding.id, "deduplicated": False}


@router.post("/{finding_id}/suppress")
async def suppress_finding(
    finding_id: str,
    payload: FindingSuppressRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permission(Permission.EXCEPTION_APPROVE)),
):
    finding = (
        await db.execute(select(Finding).where(Finding.id == finding_id, Finding.org_id == current_user.org_id))
    ).scalar_one_or_none()
    if not finding:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Finding not found.")

    finding.status = "Suppressed"
    finding.suppression_reason = payload.reason
    finding.suppression_expires_at = payload.expires_at
    await SessionRecorderService.append_audit_event(
        db,
        org_id=current_user.org_id,
        project_id=finding.project_id,
        actor_id=current_user.id,
        action="finding.suppressed",
        resource_type="finding",
        resource_id=finding.id,
        result="Success",
        details={"reason": payload.reason},
    )
    await db.commit()
    return {"id": finding.id, "status": finding.status}


@router.post("/{finding_id}/resolve")
async def resolve_finding(
    finding_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permission(Permission.FINDINGS_REMEDIATE)),
):
    finding = (
        await db.execute(select(Finding).where(Finding.id == finding_id, Finding.org_id == current_user.org_id))
    ).scalar_one_or_none()
    if not finding:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Finding not found.")

    finding.status = "Resolved"
    await CacheService.invalidate_project(current_user.org_id, finding.project_id)
    await db.commit()
    return {"id": finding.id, "status": finding.status}


@router.post("/projects/{project_id}/scans/run")
async def run_security_scan(
    payload: ScannerRunRequest,
    project: Project = Depends(get_tenant_project),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permission(Permission.COUNCIL_RUN)),
):
    scan = await ScannerService.run_scanner(
        db,
        org_id=current_user.org_id,
        project_id=project.id,
        scanner_name=payload.scanner_name,
        target_path=payload.target_path,
    )
    await db.commit()
    return {
        "scan_id": scan.id,
        "scanner_name": scan.scanner_name,
        "status": scan.status,
        "findings_count": scan.findings_count,
        "error_message": scan.error_message,
    }


@router.get("/projects/{project_id}/scans")
async def list_scans(
    project: Project = Depends(get_tenant_project),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permission(Permission.FINDINGS_VIEW)),
):
    scans = (
        await db.execute(
            select(SecurityScan)
            .where(SecurityScan.project_id == project.id, SecurityScan.org_id == current_user.org_id)
            .order_by(SecurityScan.created_at.desc())
        )
    ).scalars().all()
    return [
        {
            "id": s.id,
            "scanner_name": s.scanner_name,
            "status": s.status,
            "findings_count": s.findings_count,
            "error_message": s.error_message,
            "created_at": s.created_at,
        }
        for s in scans
    ]
