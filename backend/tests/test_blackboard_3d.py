"""Tests for 3D Versioned Blackboard, Validated Write Protocol, and Rollback."""

import pytest
from app.services.blackboard_service import BlackboardService


@pytest.mark.asyncio
async def test_validated_write_protocol_and_3d_versioning(db_session):
    # Direct write to Central Blackboard by unauthorized agent must fail
    with pytest.raises(PermissionError):
        await BlackboardService.commit_snapshot(
            db_session,
            org_id="org-1",
            project_id="proj-1",
            scope="central",
            state_payload={"hack": True},
            requesting_council="code_review",
            validating_orchestrator_id="sys_high_level_orchestrator",
            committed_by_agent="Rogue Agent",
            reason="Bypass attempt",
        )

    # Validated commit v1
    v1 = await BlackboardService.commit_snapshot(
        db_session,
        org_id="org-1",
        project_id="proj-1",
        scope="central",
        state_payload={"req_count": 1},
        requesting_council="requirement_analysis",
        validating_orchestrator_id="sys_high_level_orchestrator",
        committed_by_agent="Central Memory Maintenance & Update Agent",
        reason="Initial approved requirements",
    )
    assert v1.version_number == 1
    assert v1.previous_version_hash == "GENESIS"

    # Validated commit v2 with optimistic concurrency
    v2 = await BlackboardService.commit_snapshot(
        db_session,
        org_id="org-1",
        project_id="proj-1",
        scope="central",
        state_payload={"req_count": 5},
        requesting_council="requirement_analysis",
        validating_orchestrator_id="sys_high_level_orchestrator",
        committed_by_agent="Central Memory Maintenance & Update Agent",
        reason="Added 4 NFR requirements",
        expected_version=1,
    )
    assert v2.version_number == 2
    assert v2.previous_version_hash == v1.version_hash

    # Stale expected_version must raise conflict
    with pytest.raises(ValueError):
        await BlackboardService.commit_snapshot(
            db_session,
            org_id="org-1",
            project_id="proj-1",
            scope="central",
            state_payload={"req_count": 99},
            requesting_council="requirement_analysis",
            validating_orchestrator_id="sys_high_level_orchestrator",
            committed_by_agent="Central Memory Maintenance & Update Agent",
            reason="Stale write",
            expected_version=1,
        )

    # Rollback to v1 creates v3 with v1's state
    v3 = await BlackboardService.rollback(
        db_session,
        org_id="org-1",
        project_id="proj-1",
        scope="central",
        target_version=1,
        validating_orchestrator_id="sys_high_level_orchestrator",
        reason="Revert v2",
    )
    assert v3.version_number == 3
    assert v3.state_payload["req_count"] == 1
