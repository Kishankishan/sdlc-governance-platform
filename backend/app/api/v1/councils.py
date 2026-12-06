"""Multi-Agent Council Roster & Execution Endpoints."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.orchestrator import HighLevelOrchestrator
from app.agents.registry import COUNCIL_DEFINITIONS, SYSTEM_CORE_AGENTS, get_all_agents
from app.api.deps import get_tenant_project, require_permission
from app.core.security import Permission
from app.db.models import AgentExecution, CouncilExecution, Project, User
from app.db.session import get_db
from app.schemas.schemas import CouncilRunRequest

router = APIRouter(prefix="/councils", tags=["Councils & 49 Agents"])


@router.get("/roster")
async def get_agent_roster():
    """Returns the complete 49-agent architecture across System Core and 7 SDLC Councils."""
    return {
        "total_agents": len(get_all_agents()),
        "system_core": [
            {"id": a.id, "name": a.name, "sub_team": a.sub_team, "description": a.description}
            for a in SYSTEM_CORE_AGENTS
        ],
        "councils": [
            {
                "id": c.id,
                "name": c.name,
                "operating_mode": c.operating_mode,
                "purpose": c.purpose,
                "agent_count": len(c.agents),
                "agents": [
                    {"id": a.id, "name": a.name, "sub_team": a.sub_team, "description": a.description}
                    for a in c.agents
                ],
            }
            for c in COUNCIL_DEFINITIONS
        ],
    }


@router.post("/projects/{project_id}/run", status_code=status.HTTP_201_CREATED)
async def run_council(
    payload: CouncilRunRequest,
    project: Project = Depends(get_tenant_project),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permission(Permission.COUNCIL_RUN)),
):
    try:
        execution = await HighLevelOrchestrator.run_council(
            db,
            org_id=current_user.org_id,
            project_id=project.id,
            council_id=payload.council_id,
            triggered_by=current_user.id,
            artifact_context=payload.artifact_context,
            max_iterations=payload.max_iterations,
            escalate_to_llm=payload.escalate_to_llm,
            request_central_commit=payload.request_central_commit,
        )
        await db.commit()
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))

    return {
        "execution_id": execution.id,
        "council_id": execution.council_id,
        "council_name": execution.council_name,
        "operating_mode": execution.operating_mode,
        "status": execution.status,
        "iterations": execution.iterations,
        "summary": execution.summary,
        "report_payload": execution.report_payload,
    }


@router.get("/projects/{project_id}/executions")
async def list_council_executions(
    project: Project = Depends(get_tenant_project),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permission(Permission.DASHBOARD_VIEW)),
):
    rows = (
        await db.execute(
            select(CouncilExecution)
            .where(CouncilExecution.project_id == project.id, CouncilExecution.org_id == current_user.org_id)
            .order_by(CouncilExecution.started_at.desc())
        )
    ).scalars().all()
    return [
        {
            "id": r.id,
            "council_id": r.council_id,
            "council_name": r.council_name,
            "operating_mode": r.operating_mode,
            "status": r.status,
            "iterations": r.iterations,
            "summary": r.summary,
            "started_at": r.started_at,
            "completed_at": r.completed_at,
        }
        for r in rows
    ]


@router.get("/executions/{execution_id}/agents")
async def list_execution_agents(
    execution_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permission(Permission.DASHBOARD_VIEW)),
):
    rows = (
        await db.execute(
            select(AgentExecution).where(
                AgentExecution.council_execution_id == execution_id,
                AgentExecution.org_id == current_user.org_id,
            )
        )
    ).scalars().all()
    return [
        {
            "id": a.id,
            "agent_id": a.agent_id,
            "agent_name": a.agent_name,
            "sub_team": a.sub_team,
            "status": a.status,
            "output_summary": a.output_summary,
            "started_at": a.started_at,
            "completed_at": a.completed_at,
        }
        for a in rows
    ]
