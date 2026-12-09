"""
Tests for the upload/admin endpoints and upload service helpers.
"""

import uuid

import pytest


@pytest.mark.asyncio
async def test_upload_requires_auth(async_client):
    """POST /api/v1/admin/upload should require authentication."""
    response = await async_client.post("/api/v1/admin/upload")
    assert response.status_code in (401, 403, 422)


@pytest.mark.asyncio
async def test_upload_preview_rejects_path_traversal_schema(async_client):
    """Preview endpoint should reject unsafe filenames even for authenticated managers."""
    from app.api.deps import get_current_user
    from tests.conftest import _test_app
    from tests.test_auth import _make_fake_user

    _test_app.dependency_overrides[get_current_user] = lambda: _make_fake_user(role="manager")
    try:
        response = await async_client.post(
            "/api/v1/admin/upload/preview",
            json={"filename": "../../../app/.env"},
        )
        assert response.status_code == 422
    finally:
        _test_app.dependency_overrides.pop(get_current_user, None)


@pytest.mark.asyncio
async def test_upload_service_isolates_orgs_and_validates_files(tmp_path, monkeypatch):
    """Uploads must be isolated per org_id, reject invalid extensions/signatures, and prevent traversal."""
    from app.core.exceptions import NotFoundError, ValidationError
    from app.services import upload_service

    monkeypatch.setenv("UPLOAD_DIR", str(tmp_path))
    org_a = uuid.uuid4()
    org_b = uuid.uuid4()

    stored = await upload_service.save_upload(org_a, "sales.csv", b"InvoiceNo,Quantity\n100,2\n")
    assert stored.endswith("_sales.csv")

    with pytest.raises(NotFoundError):
        await upload_service.preview_upload(org_b, stored)

    with pytest.raises(ValidationError):
        await upload_service.save_upload(org_a, "payload.exe", b"MZ...")

    with pytest.raises(ValidationError):
        await upload_service.save_upload(org_a, "fake.xlsx", b"not-a-zip")

    assert upload_service._neutralize_formula("=CMD()") == "'=CMD()"


@pytest.mark.asyncio
async def test_upload_preview_requires_auth(async_client):
    """POST /api/v1/admin/upload/preview should require authentication."""
    response = await async_client.post(
        "/api/v1/admin/upload/preview",
        json={"filename": "test.csv"},
    )
    assert response.status_code in (401, 403)


@pytest.mark.asyncio
async def test_upload_validate_requires_auth(async_client):
    """POST /api/v1/admin/upload/validate should require authentication."""
    response = await async_client.post(
        "/api/v1/admin/upload/validate",
        json={
            "filename": "test.csv",
            "mappings": [{"source_column": "a", "target_column": "invoice_no", "transform": None}],
        },
    )
    assert response.status_code in (401, 403)


@pytest.mark.asyncio
async def test_upload_confirm_requires_auth(async_client):
    """POST /api/v1/admin/upload/confirm should require authentication."""
    response = await async_client.post(
        "/api/v1/admin/upload/confirm",
        json={
            "filename": "test.csv",
            "mappings": [{"source_column": "a", "target_column": "invoice_no", "transform": None}],
            "replace_existing": False,
        },
    )
    assert response.status_code in (401, 403)


def test_auto_map_columns():
    """Column auto-detection should map known synonyms correctly."""
    from app.services.upload_service import _auto_map_columns

    source_cols = [
        "InvoiceNo",
        "InvoiceDate",
        "StockCode",
        "Description",
        "Quantity",
        "UnitPrice",
        "CustomerID",
        "Country",
    ]
    mappings = _auto_map_columns(source_cols)

    target_cols = {m["target_column"] for m in mappings}
    assert "invoice_no" in target_cols
    assert "quantity" in target_cols
    assert "unit_price" in target_cols


def test_auto_map_empty():
    """Auto-map should return empty list for unrecognized columns."""
    from app.services.upload_service import _auto_map_columns

    mappings = _auto_map_columns(["foo", "bar", "baz"])
    assert len(mappings) == 0


def test_parse_dates_handles_iso_and_dayfirst_without_warnings():
    """_parse_dates should parse both ISO8601 and DD/MM/YYYY dates cleanly."""
    import warnings

    import pandas as pd

    from app.services.upload_service import _parse_dates

    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        parsed = _parse_dates(pd.Series(["2026-11-22 10:15:00", "25/12/2026", "not-a-date"]))

    user_warnings = [w for w in caught if issubclass(w.category, UserWarning)]
    assert len(user_warnings) == 0
    assert parsed.iloc[0].year == 2026 and parsed.iloc[0].month == 11 and parsed.iloc[0].day == 22
    assert parsed.iloc[1].year == 2026 and parsed.iloc[1].month == 12 and parsed.iloc[1].day == 25
    assert pd.isna(parsed.iloc[2])


@pytest.mark.asyncio
async def test_load_upload_creates_inventory_customers_and_order_items(tmp_path, monkeypatch):
    """load_upload should initialize synthetic inventory for new SKUs and link customers/order_items."""
    from unittest.mock import AsyncMock, MagicMock

    from app.services import upload_service

    monkeypatch.setenv("UPLOAD_DIR", str(tmp_path))
    org_id = uuid.uuid4()
    csv_bytes = (
        b"InvoiceNo,InvoiceDate,StockCode,Description,Quantity,UnitPrice,CustomerID,Country\n"
        b"INV-1,2026-11-22 10:00:00,SKU-1,Scanner,4,50.0,CUST-1,India\n"
    )
    stored = await upload_service.save_upload(org_id, "sample.csv", csv_bytes)

    db = AsyncMock()
    db.execute = AsyncMock(return_value=MagicMock(first=MagicMock(return_value=None)))
    db.commit = AsyncMock()

    mappings = [
        {"source_column": "InvoiceNo", "target_column": "invoice_no"},
        {"source_column": "InvoiceDate", "target_column": "invoice_date"},
        {"source_column": "StockCode", "target_column": "sku"},
        {"source_column": "Description", "target_column": "product_name"},
        {"source_column": "Quantity", "target_column": "quantity"},
        {"source_column": "UnitPrice", "target_column": "unit_price"},
        {"source_column": "CustomerID", "target_column": "customer_id"},
        {"source_column": "Country", "target_column": "country"},
    ]
    result = await upload_service.load_upload(db, org_id=org_id, filename=stored, mappings=mappings)
    assert result["success"] is True
    assert result["products_created"] == 1
    assert result["orders_created"] == 1
    sql_calls = " ".join(str(call.args[0]) for call in db.execute.call_args_list)
    assert "INSERT INTO inventory" in sql_calls
    assert "INSERT INTO customers" in sql_calls
    assert "INSERT INTO order_items" in sql_calls
