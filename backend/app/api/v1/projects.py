"""Projects, Repositories, Requirements (REQ-ID), and Cached Dashboard Summary."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, get_tenant_project, require_permission
from app.core.security import Permission
from app.db.models import (
    ApprovalRequest,
    CouncilExecution,
    Finding,
    Project,
    Repository,
    Requirement,
    User,
)
from app.db.session import get_db
from app.schemas.schemas import ProjectCreate, RepositoryCreate, RequirementCreate
from app.services.blackboard_service import BlackboardService
from app.services.cache_service import CacheService
from app.services.session_recorder import SessionRecorderService

router = APIRouter(prefix="/projects", tags=["Projects & Requirements"])


@router.get("")
async def list_projects(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permission(Permission.DASHBOARD_VIEW)),
):
    rows = (
        await db.execute(select(Project).where(Project.org_id == current_user.org_id).order_by(Project.created_at.desc()))
    ).scalars().all()
    return [
        {
            "id": p.id,
            "name": p.name,
            "description": p.description,
            "license_type": p.license_type,
            "compliance_score": p.compliance_score,
            "blackboard_retention_depth": p.blackboard_retention_depth,
            "created_at": p.created_at,
        }
        for p in rows
    ]


@router.post("", status_code=status.HTTP_201_CREATED)
async def create_project(
    payload: ProjectCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permission(Permission.PROJECT_CONFIGURE)),
):
    existing = (
        await db.execute(
            select(Project).where(Project.org_id == current_user.org_id, Project.name == payload.name)
        )
    ).scalar_one_or_none()
    if existing:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Project name already exists.")

    project = Project(
        org_id=current_user.org_id,
        name=payload.name,
        description=payload.description,
        license_type=payload.license_type,
        blackboard_retention_depth=payload.blackboard_retention_depth,
    )
    db.add(project)
    await db.flush()

    # Initialize Central Blackboard Genesis v1 via Central Memory Maintenance Agent
    await BlackboardService.commit_snapshot(
        db,
        org_id=current_user.org_id,
        project_id=project.id,
        scope="central",
        state_payload={
            "project_name": project.name,
            "license_type": project.license_type,
            "approved_req_ids": [],
        },
        requesting_council="system_init",
        validating_orchestrator_id="sys_high_level_orchestrator",
        committed_by_agent="Central Memory Maintenance & Update Agent",
        reason="Project Genesis Central Blackboard initialization",
    )
    await SessionRecorderService.append_audit_event(
        db,
        org_id=current_user.org_id,
        project_id=project.id,
        actor_id=current_user.id,
        action="project.created",
        resource_type="project",
        resource_id=project.id,
        result="Success",
    )
    await db.commit()
    return {"id": project.id, "name": project.name, "compliance_score": project.compliance_score}


@router.post("/{project_id}/repositories", status_code=status.HTTP_201_CREATED)
async def register_repository(
    payload: RepositoryCreate,
    project: Project = Depends(get_tenant_project),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permission(Permission.PROJECT_CONFIGURE)),
):
    repo = Repository(
        org_id=current_user.org_id,
        project_id=project.id,
        name=payload.name,
        remote_url=payload.remote_url,
        default_branch=payload.default_branch,
        local_path=payload.local_path,
    )
    db.add(repo)
    await db.commit()
    return {"id": repo.id, "name": repo.name, "default_branch": repo.default_branch}


@router.get("/{project_id}/repositories")
async def list_repositories(
    project: Project = Depends(get_tenant_project),
    db: AsyncSession = Depends(get_db),
):
    repos = (await db.execute(select(Repository).where(Repository.project_id == project.id))).scalars().all()
    return [{"id": r.id, "name": r.name, "remote_url": r.remote_url, "default_branch": r.default_branch} for r in repos]


@router.post("/{project_id}/requirements", status_code=status.HTTP_201_CREATED)
async def add_requirement(
    payload: RequirementCreate,
    project: Project = Depends(get_tenant_project),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permission(Permission.COUNCIL_RUN)),
):
    req = Requirement(
        org_id=current_user.org_id,
        project_id=project.id,
        req_id=payload.req_id,
        title=payload.title,
        description=payload.description,
        acceptance_criteria=payload.acceptance_criteria,
        nfr_category=payload.nfr_category,
        linked_tests=payload.linked_tests,
        linked_commits=payload.linked_commits,
    )
    db.add(req)
    await CacheService.invalidate_project(current_user.org_id, project.id)
    await db.commit()
    return {"id": req.id, "req_id": req.req_id, "title": req.title}


@router.get("/{project_id}/requirements")
async def list_requirements(
    project: Project = Depends(get_tenant_project),
    db: AsyncSession = Depends(get_db),
):
    reqs = (await db.execute(select(Requirement).where(Requirement.project_id == project.id))).scalars().all()
    return [
        {
            "id": r.id,
            "req_id": r.req_id,
            "title": r.title,
            "nfr_category": r.nfr_category,
            "status": r.status,
            "linked_tests": r.linked_tests,
            "linked_commits": r.linked_commits,
        }
        for r in reqs
    ]


@router.get("/{project_id}/dashboard")
async def project_dashboard(
    project: Project = Depends(get_tenant_project),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permission(Permission.DASHBOARD_VIEW)),
):
    latest_bb = await BlackboardService.get_latest(db, current_user.org_id, project.id, "central")
    bb_ver = latest_bb.version_number if latest_bb else 0
    cache_key = CacheService.build_key(current_user.org_id, project.id, "dashboard", bb_ver)
    cached = await CacheService.get(cache_key)
    if cached:
        cached["cache_hit"] = True
        return cached

    reqs = (await db.execute(select(Requirement).where(Requirement.project_id == project.id))).scalars().all()
    findings = (await db.execute(select(Finding).where(Finding.project_id == project.id))).scalars().all()
    councils = (
        await db.execute(
            select(CouncilExecution)
            .where(CouncilExecution.project_id == project.id)
            .order_by(CouncilExecution.started_at.desc())
        )
    ).scalars().all()
    approvals = (
        await db.execute(
            select(ApprovalRequest).where(
                ApprovalRequest.project_id == project.id, ApprovalRequest.status == "Pending"
            )
        )
    ).scalars().all()

    total_reqs = len(reqs)
    traced_reqs = sum(1 for r in reqs if len(r.linked_tests or []) > 0)
    traceability_pct = round((traced_reqs / total_reqs) * 100.0, 2) if total_reqs > 0 else 100.0

    open_findings = [f for f in findings if f.status == "Open"]
    critical_open = sum(1 for f in open_findings if f.severity == "Critical")
    high_open = sum(1 for f in open_findings if f.severity == "High")
    score = max(0.0, round(100.0 - (critical_open * 15.0 + high_open * 5.0), 1))

    summary = {
        "project_id": project.id,
        "project_name": project.name,
        "compliance_score": score,
        "traceability_pct": traceability_pct,
        "total_requirements": total_reqs,
        "open_findings": len(open_findings),
        "critical_findings": critical_open,
        "pending_approvals": len(approvals),
        "central_blackboard_version": bb_ver,
        "recent_councils": [
            {
                "id": c.id,
                "council_id": c.council_id,
                "council_name": c.council_name,
                "status": c.status,
                "summary": c.summary,
                "started_at": c.started_at,
            }
            for c in councils[:10]
        ],
        "cache_hit": False,
    }
    await CacheService.set(cache_key, summary, ttl_seconds=120)
    return summary
