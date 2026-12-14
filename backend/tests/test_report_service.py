"""
Tests for the report service — report generation and recommendation approval.
"""

import uuid

import pytest


@pytest.mark.asyncio
async def test_report_generation_endpoint(async_client):
    """POST /api/v1/reports/generate should return 401 without auth."""
    response = await async_client.post(
        "/api/v1/reports/generate",
        json={"title": "Test Report", "report_type": "on_demand"},
    )
    # Should require auth
    assert response.status_code in (401, 403)


@pytest.mark.asyncio
async def test_report_list_endpoint(async_client):
    """GET /api/v1/reports should return 401 without auth."""
    response = await async_client.get("/api/v1/reports")
    assert response.status_code in (401, 403)


@pytest.mark.asyncio
async def test_recommendations_endpoint(async_client):
    """GET /api/v1/reports/recommendations should return 401 without auth."""
    response = await async_client.get("/api/v1/reports/recommendations")
    assert response.status_code in (401, 403)


@pytest.mark.asyncio
async def test_recommendation_decide_requires_manager(async_client):
    """POST /api/v1/reports/recommendations/{id}/decide requires manager role."""
    fake_id = str(uuid.uuid4())
    response = await async_client.post(
        f"/api/v1/reports/recommendations/{fake_id}/decide",
        json={"action": "approve"},
    )
    assert response.status_code in (401, 403)


@pytest.mark.asyncio
async def test_report_export_requires_auth(async_client):
    """GET /api/v1/reports/{id}/export should require auth."""
    fake_id = str(uuid.uuid4())
    response = await async_client.get(f"/api/v1/reports/{fake_id}/export")
    assert response.status_code in (401, 403)


@pytest.mark.asyncio
async def test_recommendation_po_export_requires_auth(async_client):
    """GET /api/v1/reports/recommendations/{id}/po should require auth."""
    fake_id = str(uuid.uuid4())
    response = await async_client.get(f"/api/v1/reports/recommendations/{fake_id}/po")
    assert response.status_code in (401, 403)


def test_template_narrative():
    """The template fallback narrative should produce valid text."""
    from app.services.report_service import _template_narrative

    agg = {
        "period": "2024-01-01 to 2024-01-31",
        "kpi_summary": {
            "total_revenue": 125000.50,
            "total_orders": 450,
            "avg_order_value": 277.78,
            "unique_customers": 200,
        },
        "top_products": [
            {"product_name": "Widget A", "category": "Electronics", "total_revenue": 15000.00},
        ],
        "inventory_flags": {"critical": 3, "low": 7, "healthy": 90},
        "anomaly_summary": {"total_active": 5, "critical": 2, "warnings": 3},
    }

    narrative = _template_narrative(agg)

    assert "£125,000.50" in narrative
    assert "450" in narrative
    assert "Widget A" in narrative
    assert "3 critical" in narrative
    assert "SYNTHETIC" in narrative


@pytest.mark.asyncio
async def test_export_po_pdf_endpoint(async_client):
    """GET /api/v1/reports/recommendations/{id}/po.pdf returns PDF bytes."""
    from unittest.mock import AsyncMock, patch

    from app.api.deps import get_current_user
    from tests.conftest import _test_app
    from tests.test_auth import _make_fake_user

    fake_user = _make_fake_user(role="viewer")
    _test_app.dependency_overrides[get_current_user] = lambda: fake_user
    fake_rec_id = uuid.uuid4()

    try:
        with patch(
            "app.services.report_service.generate_purchase_order_pdf", new_callable=AsyncMock
        ) as mock_pdf:
            mock_pdf.return_value = b"%PDF-1.4 mock pdf content"
            with patch("app.api.report.log_audit", new_callable=AsyncMock):
                response = await async_client.get(
                    f"/api/v1/reports/recommendations/{fake_rec_id}/po.pdf"
                )
                assert response.status_code == 200
                assert response.headers["content-type"] == "application/pdf"
                assert response.content.startswith(b"%PDF")
    finally:
        _test_app.dependency_overrides.pop(get_current_user, None)


@pytest.mark.asyncio
async def test_export_report_pdf_endpoint(async_client):
    """GET /api/v1/reports/{id}/export.pdf returns PDF bytes."""
    from unittest.mock import AsyncMock, patch

    from app.api.deps import get_current_user
    from tests.conftest import _test_app
    from tests.test_auth import _make_fake_user

    fake_user = _make_fake_user(role="viewer")
    _test_app.dependency_overrides[get_current_user] = lambda: fake_user
    fake_rep_id = uuid.uuid4()

    try:
        with patch(
            "app.services.report_service.export_report_pdf_by_id", new_callable=AsyncMock
        ) as mock_pdf:
            mock_pdf.return_value = b"%PDF-1.4 mock report pdf content"
            with patch("app.api.report.log_audit", new_callable=AsyncMock):
                response = await async_client.get(f"/api/v1/reports/{fake_rep_id}/export.pdf")
                assert response.status_code == 200
                assert response.headers["content-type"] == "application/pdf"
                assert response.content.startswith(b"%PDF")
    finally:
        _test_app.dependency_overrides.pop(get_current_user, None)


@pytest.mark.asyncio
async def test_pdf_generation_escapes_xml_and_handles_none_qty():
    """PDF generators must escape &, <, > in text and handle suggested_qty=None cleanly."""
    from datetime import UTC, datetime
    from unittest.mock import AsyncMock, MagicMock, patch

    from app.services.report_service import (
        export_report_pdf_by_id,
        generate_purchase_order_pdf,
    )

    org_id = uuid.uuid4()
    rec_id = uuid.uuid4()

    db = AsyncMock()
    po_row = {
        "id": rec_id,
        "org_id": org_id,
        "product_id": uuid.uuid4(),
        "action_type": "investigate",
        "reason": "Demand < 50% & supplier delay > 3 days",
        "parameters": {"suggested_qty": None, "urgency": "high"},
        "status": "approved",
        "approved_by": uuid.uuid4(),
        "decided_at": datetime.now(UTC),
        "created_at": datetime.now(UTC),
        "product_name": "Widget & Gadget <Pro>",
        "sku": "SKU-1",
        "category_name": "Tools & Parts",
        "stock_on_hand": 10,
        "reorder_point": 25,
        "lead_time_days": 7,
        "unit_cost": 15.0,
        "approver_name": "Admin",
        "approver_email": "admin@demo.local",
        "org_name": "Demo & Co.",
    }
    po_res = MagicMock()
    po_res.mappings = MagicMock(return_value=MagicMock(first=MagicMock(return_value=po_row)))
    db.execute = AsyncMock(return_value=po_res)

    po_pdf = await generate_purchase_order_pdf(db, org_id=org_id, recommendation_id=rec_id)
    assert po_pdf is not None and po_pdf.startswith(b"%PDF")

    fake_report = {
        "id": uuid.uuid4(),
        "org_id": org_id,
        "generated_by": None,
        "title": "Q4 Review & Outlook <2026>",
        "report_type": "weekly",
        "created_at": datetime.now(UTC),
        "narrative": "Revenue grew > 10% in Home & Garden.\n\nStock < target on 2 SKUs.",
        "aggregated_data": {"kpi_summary": {"total_revenue": 1000, "total_orders": 10}},
    }
    with patch("app.services.report_service.get_report", AsyncMock(return_value=fake_report)):
        rep_pdf = await export_report_pdf_by_id(db, org_id=org_id, report_id=fake_report["id"])
        assert rep_pdf is not None and rep_pdf.startswith(b"%PDF")


@pytest.mark.asyncio
async def test_weekly_report_job():
    """Weekly report job should generate reports for each org returned from DB."""
    from unittest.mock import AsyncMock, MagicMock, patch

    from app.jobs.weekly_report import run_weekly_reports

    org_id = str(uuid.uuid4())
    mock_conn = AsyncMock()
    mock_conn.execute = AsyncMock(
        return_value=MagicMock(fetchall=MagicMock(return_value=[(org_id, "Demo Org")]))
    )
    mock_begin_cm = AsyncMock()
    mock_begin_cm.__aenter__.return_value = mock_conn
    mock_begin_cm.__aexit__.return_value = None

    mock_session = AsyncMock()
    mock_session_cm = AsyncMock()
    mock_session_cm.__aenter__.return_value = mock_session
    mock_session_cm.__aexit__.return_value = None

    with (
        patch("app.jobs.weekly_report.engine") as mock_engine,
        patch("app.jobs.weekly_report.AsyncSessionLocal", return_value=mock_session_cm),
        patch("app.jobs.weekly_report.generate_report", new=AsyncMock()) as mock_gen,
    ):
        mock_engine.begin.return_value = mock_begin_cm
        res = await run_weekly_reports()

    assert res == {"orgs_total": 1, "generated": 1, "errors": 0}
    assert mock_gen.await_count == 1
