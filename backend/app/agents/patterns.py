"""Council Execution Patterns A, B, C, and D with Two-Tier Recording & Isolated Blackboards."""

from datetime import datetime, timezone
from typing import Any, List

from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.registry import AgentDefinition, CouncilDefinition
from app.db.models import AgentExecution
from app.services.blackboard_service import BlackboardService
from app.services.llm_gateway import LLMGateway
from app.services.policy_engine import PolicyEngine
from app.services.session_recorder import SessionRecorderService


async def _run_agent_step(
    db: AsyncSession,
    *,
    org_id: str,
    project_id: str,
    council_execution_id: str,
    agent: AgentDefinition,
    recorder_name: str,
    task_prompt: str,
    escalate: bool = False,
) -> dict[str, Any]:
    started = datetime.now(timezone.utc)
    llm_res = await LLMGateway.invoke(
        prompt=task_prompt,
        system_prompt=f"You are {agent.name} ({agent.sub_team}). Role: {agent.description}",
        escalate=escalate,
        fallback_response=f"{agent.name} completed {agent.sub_team.lower()} verification for: {task_prompt[:120]}",
    )
    completed = datetime.now(timezone.utc)

    exec_row = AgentExecution(
        org_id=org_id,
        council_execution_id=council_execution_id,
        agent_id=agent.id,
        agent_name=agent.name,
        sub_team=agent.sub_team,
        status="Completed",
        task_description=task_prompt[:300],
        output_summary=llm_res["content"],
        tokens_used=llm_res["tokens_used"],
        started_at=started,
        completed_at=completed,
    )
    db.add(exec_row)
    await db.flush()

    await SessionRecorderService.record_low_level(
        db,
        org_id=org_id,
        project_id=project_id,
        council_execution_id=council_execution_id,
        recorder_agent=recorder_name,
        event_type="agent_output",
        payload={
            "agent_id": agent.id,
            "agent_name": agent.name,
            "sub_team": agent.sub_team,
            "summary": llm_res["content"],
            "provider": llm_res["provider"],
        },
    )
    return {
        "agent_id": agent.id,
        "agent_name": agent.name,
        "sub_team": agent.sub_team,
        "output": llm_res["content"],
    }


async def execute_council_pattern(
    db: AsyncSession,
    *,
    org_id: str,
    project_id: str,
    council: CouncilDefinition,
    council_execution_id: str,
    artifact_context: dict[str, Any],
    max_iterations: int = 2,
    escalate: bool = False,
) -> dict[str, Any]:
    """Executes Pattern A/B/C/D for the given council using its isolated Blackboard."""
    overhead = [a for a in council.agents if a.sub_team == "Local Overhead"]
    local_orch = next((a for a in overhead if "Orchestrator" in a.name), overhead[0])
    local_rec = next((a for a in overhead if "Recorder" in a.name), overhead[-1])
    workers = [a for a in council.agents if a.sub_team != "Local Overhead"]

    # Record Local Orchestrator initialization
    db.add(
        AgentExecution(
            org_id=org_id,
            council_execution_id=council_execution_id,
            agent_id=local_orch.id,
            agent_name=local_orch.name,
            sub_team="Local Overhead",
            status="Completed",
            task_description=f"Orchestrate {council.name} ({council.operating_mode})",
            output_summary=f"Dispatched {len(workers)} worker agents on isolated blackboard '{council.id}'.",
            completed_at=datetime.now(timezone.utc),
        )
    )

    outputs: List[dict[str, Any]] = []
    iterations_run = 1
    context_str = str(artifact_context)[:600]

    if council.operating_mode == "Collaborative":
        # Pattern A: Parallel peer analysis -> critique -> vote
        for agent in workers:
            outputs.append(
                await _run_agent_step(
                    db,
                    org_id=org_id,
                    project_id=project_id,
                    council_execution_id=council_execution_id,
                    agent=agent,
                    recorder_name=local_rec.name,
                    task_prompt=f"Collaborative analysis of: {context_str}",
                    escalate=escalate,
                )
            )
    elif council.operating_mode.startswith("Competitive"):
        # Pattern B: Blue Team produces, Red Team stress-tests
        blue = [a for a in workers if a.sub_team == "Blue Team"]
        red = [a for a in workers if a.sub_team == "Red Team"]
        for agent in blue:
            outputs.append(
                await _run_agent_step(
                    db,
                    org_id=org_id,
                    project_id=project_id,
                    council_execution_id=council_execution_id,
                    agent=agent,
                    recorder_name=local_rec.name,
                    task_prompt=f"Blue Team consolidation & traceability check: {context_str}",
                    escalate=escalate,
                )
            )
        for agent in red:
            outputs.append(
                await _run_agent_step(
                    db,
                    org_id=org_id,
                    project_id=project_id,
                    council_execution_id=council_execution_id,
                    agent=agent,
                    recorder_name=local_rec.name,
                    task_prompt=f"Red Team adversarial challenge & scanner verification: {context_str}",
                    escalate=escalate,
                )
            )
    elif council.operating_mode.startswith("Hybrid"):
        # Pattern C: Iterative Collab <-> Comp refinement loop
        collab = [a for a in workers if a.sub_team == "Collaborative"]
        comp = [a for a in workers if a.sub_team == "Competitive"]
        iterations_run = min(max_iterations, 2)
        for iteration in range(1, iterations_run + 1):
            for agent in collab:
                outputs.append(
                    await _run_agent_step(
                        db,
                        org_id=org_id,
                        project_id=project_id,
                        council_execution_id=council_execution_id,
                        agent=agent,
                        recorder_name=local_rec.name,
                        task_prompt=f"[Iter {iteration}] Collaborative synthesis/patch: {context_str}",
                        escalate=escalate,
                    )
                )
            for agent in comp:
                outputs.append(
                    await _run_agent_step(
                        db,
                        org_id=org_id,
                        project_id=project_id,
                        council_execution_id=council_execution_id,
                        agent=agent,
                        recorder_name=local_rec.name,
                        task_prompt=f"[Iter {iteration}] Competitive shortcoming review: {context_str}",
                        escalate=escalate,
                    )
                )
    else:
        # Pattern D: Rule-Based & Structured Verification
        policy_result = await PolicyEngine.evaluate_release_gate(artifact_context.get("policy_context", {}))
        for agent in workers:
            outputs.append(
                await _run_agent_step(
                    db,
                    org_id=org_id,
                    project_id=project_id,
                    council_execution_id=council_execution_id,
                    agent=agent,
                    recorder_name=local_rec.name,
                    task_prompt=f"Deterministic verification (policy={policy_result['allow_release']}): {context_str}",
                    escalate=False,
                )
            )

    # Record Local Low-Level Session Recorder completion
    db.add(
        AgentExecution(
            org_id=org_id,
            council_execution_id=council_execution_id,
            agent_id=local_rec.id,
            agent_name=local_rec.name,
            sub_team="Local Overhead",
            status="Completed",
            task_description="Persist low-level council debate and vote log",
            output_summary=f"Recorded {len(outputs)} agent outputs across {iterations_run} iteration(s).",
            completed_at=datetime.now(timezone.utc),
        )
    )

    # Commit to Council's ISOLATED Blackboard (never directly to Central Blackboard)
    isolated_snapshot = await BlackboardService.commit_snapshot(
        db,
        org_id=org_id,
        project_id=project_id,
        scope=council.id,
        state_payload={
            "last_execution_id": council_execution_id,
            "iterations": iterations_run,
            "worker_outputs": outputs,
        },
        requesting_council=council.id,
        validating_orchestrator_id=local_orch.id,
        committed_by_agent=local_orch.name,
        reason=f"Isolated council execution {council_execution_id}",
    )

    return {
        "iterations": iterations_run,
        "outputs": outputs,
        "isolated_blackboard_version": isolated_snapshot.version_number,
        "isolated_blackboard_hash": isolated_snapshot.version_hash,
    }
