"""Tests for Deterministic Policy Engine, Scanner Failure Safety, Audit Chain & Evidence."""

import pytest
from app.services.policy_engine import PolicyEngine


@pytest.mark.asyncio
async def test_policy_engine_deterministic_latency_and_rules():
    blocked = await PolicyEngine.evaluate_release_gate(
        {
            "req_traceability_pct": 80,
            "critical_unresolved_findings": 1,
            "scanner_failed": True,
            "cicd_passed": True,
            "human_approved": False,
            "project_license": "proprietary",
            "detected_licenses": ["GPL-3.0"],
        }
    )
    assert blocked["allow_release"] is False
    assert blocked["latency_ms"] < 500
    assert len(blocked["denials"]) >= 4

    allowed = await PolicyEngine.evaluate_release_gate(
        {
            "req_traceability_pct": 100,
            "critical_unresolved_findings": 0,
            "scanner_failed": False,
            "cicd_passed": True,
            "human_approved": True,
            "project_license": "proprietary",
            "detected_licenses": ["MIT"],
        }
    )
    assert allowed["allow_release"] is True
    assert allowed["denials"] == []


@pytest.mark.asyncio
async def test_scanner_failure_never_clean_and_evidence_bundle(client):
    reg = await client.post(
        "/api/v1/auth/register",
        json={
            "org_name": "Audit Test Org",
            "email": "sec@audit.example.com",
            "full_name": "Sec Engineer",
            "password": "StrongPassword123!",
            "role": "Organization Admin",
        },
    )
    headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}
    project_id = (await client.post("/api/v1/projects", headers=headers, json={"name": "SecureSvc"})).json()["id"]

    # Add traced requirement
    req_res = await client.post(
        f"/api/v1/projects/{project_id}/requirements",
        headers=headers,
        json={
            "req_id": "REQ-001",
            "title": "Enforce JWT Auth",
            "description": "All API routes must require valid JWT.",
            "linked_tests": ["test_auth_rbac_and_tenant_isolation"],
        },
    )
    assert req_res.status_code == 201

    # Missing target path must report Failed, never clean
    scan_res = await client.post(
        f"/api/v1/findings/projects/{project_id}/scans/run",
        headers=headers,
        json={"scanner_name": "semgrep", "target_path": "/nonexistent/path"},
    )
    assert scan_res.status_code == 200
    assert scan_res.json()["status"] == "Failed"

    # Compile end-to-end evidence bundle
    ev_res = await client.post(f"/api/v1/audit/projects/{project_id}/evidence/compile", headers=headers)
    assert ev_res.status_code == 201
    assert ev_res.json()["traceability_pct"] == 100.0

    # Verify append-only audit hash chain
    verify_res = await client.get("/api/v1/audit/verify", headers=headers)
    assert verify_res.status_code == 200
    assert verify_res.json()["valid"] is True
