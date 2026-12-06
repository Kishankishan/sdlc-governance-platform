"""Tests for 49-Agent Roster & All 7 SDLC Council Execution Patterns."""

import pytest
from app.agents.registry import verify_agent_headcount


@pytest.mark.asyncio
async def test_49_agent_roster_and_council_executions(client):
    assert verify_agent_headcount() == 49

    roster_res = await client.get("/api/v1/councils/roster")
    assert roster_res.status_code == 200
    roster = roster_res.json()
    assert roster["total_agents"] == 49
    assert len(roster["system_core"]) == 3
    assert len(roster["councils"]) == 7

    # Register and create project
    reg = await client.post(
        "/api/v1/auth/register",
        json={
            "org_name": "Council Test Org",
            "email": "lead@council.example.com",
            "full_name": "Lead Engineer",
            "password": "StrongPassword123!",
            "role": "Organization Admin",
        },
    )
    token = reg.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    proj = await client.post("/api/v1/projects", headers=headers, json={"name": "Governance App"})
    project_id = proj.json()["id"]

    # Execute all 7 councils (Patterns A, B, C, D)
    for council_id in [
        "requirement_analysis",
        "design_analysis",
        "code_review",
        "testing_security",
        "cicd_enforcement",
        "release_readiness",
        "auditor",
    ]:
        res = await client.post(
            f"/api/v1/councils/projects/{project_id}/run",
            headers=headers,
            json={"council_id": council_id, "artifact_context": {"target": "main"}},
        )
        assert res.status_code == 201
        data = res.json()
        assert data["status"] == "Requires Approval"
        assert data["report_payload"]["isolated_blackboard_version"] >= 1

    # Verify Human-in-the-Loop approvals were created and can be approved
    approvals = (await client.get(f"/api/v1/approvals/projects/{project_id}", headers=headers)).json()
    assert len(approvals) == 7

    decide = await client.post(
        f"/api/v1/approvals/{approvals[0]['id']}/decide",
        headers=headers,
        json={"decision": "Approved", "decision_note": "Verified by lead engineer"},
    )
    assert decide.status_code == 200
    assert decide.json()["committed_central_bb_version"] == 2
