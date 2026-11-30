"""
Tests for the /health endpoint.
"""

import pytest


@pytest.mark.asyncio
async def test_health_returns_200(async_client):
    """Health endpoint should return 200 with status and version fields."""
    response = await async_client.get("/health")
    assert response.status_code == 200

    data = response.json()
    assert "status" in data
    assert "version" in data
    assert "timestamp" in data
    assert "services" in data
    assert data["version"] == "0.1.0"


@pytest.mark.asyncio
async def test_health_contains_service_checks(async_client):
    """Health response should report on postgres and redis services."""
    response = await async_client.get("/health")
    data = response.json()

    services = data["services"]
    assert "postgres" in services
    assert "redis" in services


@pytest.mark.asyncio
async def test_metrics_requires_admin_role(async_client):
    """/metrics must reject unauthenticated callers and non-admin roles."""
    from app.api.deps import get_current_user
    from tests.conftest import _test_app
    from tests.test_auth import _make_fake_user

    unauth_res = await async_client.get("/metrics")
    assert unauth_res.status_code in (401, 403)

    _test_app.dependency_overrides[get_current_user] = lambda: _make_fake_user(role="viewer")
    try:
        viewer_res = await async_client.get("/metrics")
        assert viewer_res.status_code == 403
    finally:
        _test_app.dependency_overrides.pop(get_current_user, None)

    _test_app.dependency_overrides[get_current_user] = lambda: _make_fake_user(role="admin")
    try:
        admin_res = await async_client.get("/metrics")
        assert admin_res.status_code == 200
    finally:
        _test_app.dependency_overrides.pop(get_current_user, None)
