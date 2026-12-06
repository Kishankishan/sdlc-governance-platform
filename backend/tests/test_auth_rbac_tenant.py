"""Tests for Authentication, 7-Role RBAC, and Multi-Tenant Isolation."""

import pytest


@pytest.mark.asyncio
async def test_auth_rbac_and_tenant_isolation(client):
    # Register Org A Admin
    r_a = await client.post(
        "/api/v1/auth/register",
        json={
            "org_name": "Org Alpha",
            "email": "admin@alpha.example.com",
            "full_name": "Alice Admin",
            "password": "StrongPassword123!",
            "role": "Organization Admin",
        },
    )
    assert r_a.status_code == 201
    token_a = r_a.json()["access_token"]

    # Create project in Org A
    proj_res = await client.post(
        "/api/v1/projects",
        headers={"Authorization": f"Bearer {token_a}"},
        json={"name": "Alpha Core", "description": "Enterprise payments"},
    )
    assert proj_res.status_code == 201
    project_id = proj_res.json()["id"]

    # Register Viewer in Org A
    r_viewer = await client.post(
        "/api/v1/auth/register",
        json={
            "org_name": "Org Alpha",
            "email": "viewer@alpha.example.com",
            "full_name": "Victor Viewer",
            "password": "StrongPassword123!",
            "role": "Viewer",
        },
    )
    assert r_viewer.status_code == 201
    viewer_token = r_viewer.json()["access_token"]

    # Viewer cannot create projects or run councils (RBAC)
    denied = await client.post(
        "/api/v1/projects",
        headers={"Authorization": f"Bearer {viewer_token}"},
        json={"name": "Unauthorized Project"},
    )
    assert denied.status_code == 403

    # Register Org B Admin (different tenant)
    r_b = await client.post(
        "/api/v1/auth/register",
        json={
            "org_name": "Org Beta",
            "email": "admin@beta.example.com",
            "full_name": "Bob Beta",
            "password": "StrongPassword123!",
            "role": "Organization Admin",
        },
    )
    assert r_b.status_code == 201
    token_b = r_b.json()["access_token"]

    # Org B cannot read Org A's project dashboard (Tenant Isolation)
    cross_tenant = await client.get(
        f"/api/v1/projects/{project_id}/dashboard",
        headers={"Authorization": f"Bearer {token_b}"},
    )
    assert cross_tenant.status_code == 404
