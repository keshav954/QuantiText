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
async def test_health_returns_503_when_postgres_down(async_client):
    """Health endpoint should return 503 when PostgreSQL check raises."""
    from unittest.mock import AsyncMock

    from app.core.database import get_db
    from tests.conftest import _test_app

    broken_db = AsyncMock()
    broken_db.execute = AsyncMock(side_effect=RuntimeError("db down"))

    async def _broken_gen():
        yield broken_db

    _test_app.dependency_overrides[get_db] = _broken_gen
    try:
        response = await async_client.get("/health")
        assert response.status_code == 503
        data = response.json()
        assert data["status"] == "degraded"
        assert data["services"]["postgres"] == "down"
    finally:
        from tests.conftest import _get_mock_db

        _test_app.dependency_overrides[get_db] = _get_mock_db
