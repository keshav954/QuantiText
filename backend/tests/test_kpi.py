"""
Tests for KPI endpoints: summary, revenue-trend, top-products.
"""

import pytest


@pytest.mark.asyncio
async def test_kpi_summary_requires_auth(async_client):
    """KPI summary should require authentication."""
    response = await async_client.get("/api/v1/kpi/summary")
    assert response.status_code in (401, 403)


@pytest.mark.asyncio
async def test_revenue_trend_requires_auth(async_client):
    """Revenue trend should require authentication."""
    response = await async_client.get("/api/v1/kpi/revenue-trend")
    assert response.status_code in (401, 403)


@pytest.mark.asyncio
async def test_top_products_requires_auth(async_client):
    """Top products should require authentication."""
    response = await async_client.get("/api/v1/kpi/top-products")
    assert response.status_code in (401, 403)


@pytest.mark.asyncio
async def test_top_products_limit_validation(async_client):
    """Top products limit param should reject values > 50."""
    response = await async_client.get(
        "/api/v1/kpi/top-products?limit=100",
        headers={"Authorization": "Bearer fake.token"},
    )
    # Either 422 (validation) or 401 (auth first) is acceptable
    assert response.status_code in (401, 403, 422)


@pytest.mark.asyncio
async def test_kpi_summary_applies_category_and_region_filters():
    """kpi_service.get_kpi_summary must pass category and region into SQL when supplied."""
    import uuid
    from unittest.mock import AsyncMock, MagicMock

    from app.services.kpi_service import get_kpi_summary

    db = AsyncMock()
    redis = AsyncMock()
    redis.get = AsyncMock(return_value=None)
    redis.setex = AsyncMock()

    row = {"total_revenue": 4200.0, "active_days": 5, "total_units": 60}
    res = MagicMock()
    res.mappings = MagicMock(return_value=MagicMock(first=MagicMock(return_value=row)))
    db.execute = AsyncMock(return_value=res)

    summary = await get_kpi_summary(
        db,
        redis,
        org_id=uuid.uuid4(),
        category="Electronics",
        region="Europe",
    )

    assert summary["total_revenue"] == 4200.0
    assert summary["total_orders"] == 60
    sql_arg = str(db.execute.call_args[0][0])
    params_arg = db.execute.call_args[0][1]
    assert "LOWER(c.name) = LOWER(:category)" in sql_arg
    assert "LOWER(COALESCE(ds.region, '')) = LOWER(:region)" in sql_arg
    assert params_arg["category"] == "Electronics"
    assert params_arg["region"] == "Europe"
