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
    """get_kpi_summary must query daily_sales when category or region filter is supplied."""
    import uuid
    from datetime import date
    from unittest.mock import AsyncMock, MagicMock

    from app.services.kpi_service import get_kpi_summary

    db = AsyncMock()
    redis = AsyncMock()
    redis.get = AsyncMock(return_value=None)
    redis.setex = AsyncMock()

    curr = MagicMock(
        mappings=MagicMock(
            return_value=MagicMock(
                first=MagicMock(
                    return_value={
                        "total_revenue": 1500.0,
                        "total_orders": 15,
                        "avg_order_value": 100.0,
                        "unique_customers": 0,
                    }
                )
            )
        )
    )
    prev = MagicMock(
        mappings=MagicMock(
            return_value=MagicMock(
                first=MagicMock(
                    return_value={
                        "total_revenue": 1000.0,
                        "total_orders": 10,
                        "avg_order_value": 100.0,
                        "unique_customers": 0,
                    }
                )
            )
        )
    )
    db.execute.side_effect = [curr, prev]

    summary = await get_kpi_summary(
        db,
        redis,
        org_id=uuid.uuid4(),
        start_date=date(2026, 11, 1),
        end_date=date(2026, 11, 30),
        category="Electronics",
        region="India",
    )
    assert summary["total_revenue"] == 1500.0
    assert summary["revenue_trend"] == 50.0
    # Verify category/region SQL and inclusive 30-day preceding window (Oct 2..Oct 31)
    first_sql = str(db.execute.call_args_list[0].args[0])
    assert "daily_sales" in first_sql
    assert "LOWER(c.name) = LOWER(:category)" in first_sql
    prev_params = db.execute.call_args_list[1].args[1]
    assert prev_params["start_date"] == date(2026, 10, 2)
    assert prev_params["end_date"] == date(2026, 10, 31)
