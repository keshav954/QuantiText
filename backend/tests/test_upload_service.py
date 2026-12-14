"""
Tests for the upload/admin endpoints and upload service helpers.
"""

import pytest


@pytest.mark.asyncio
async def test_upload_requires_auth(async_client):
    """POST /api/v1/admin/upload should require authentication."""
    response = await async_client.post("/api/v1/admin/upload")
    assert response.status_code in (401, 403, 422)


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


def test_resolve_upload_path_blocks_traversal(tmp_path, monkeypatch):
    """_resolve_upload_path must neutralize directory traversal and stay inside upload dir."""
    from app.services.upload_service import _resolve_upload_path

    monkeypatch.setenv("UPLOAD_DIR", str(tmp_path))
    resolved = _resolve_upload_path("../../secret.csv")
    assert resolved.parent == tmp_path.resolve()
    assert resolved.name == "secret.csv"

    with pytest.raises(ValueError, match="Invalid upload filename"):
        _resolve_upload_path("..")


@pytest.mark.asyncio
async def test_load_upload_initializes_inventory(tmp_path, monkeypatch):
    """Loading a CSV with new SKUs should also initialize synthetic inventory rows."""
    import uuid
    from unittest.mock import AsyncMock, MagicMock

    from app.services.upload_service import load_upload

    monkeypatch.setenv("UPLOAD_DIR", str(tmp_path))
    csv_file = tmp_path / "sample.csv"
    csv_file.write_text(
        "InvoiceNo,InvoiceDate,StockCode,Description,Quantity,UnitPrice,Country\n"
        "INV-100,2026-11-01,SKU-NEW-1,Widget One,10,12.50,United Kingdom\n",
        encoding="utf-8",
    )

    db = AsyncMock()
    not_found = MagicMock()
    not_found.first.return_value = None
    existing_invs = MagicMock()
    existing_invs.fetchall.return_value = []
    prod_lookup = MagicMock()
    prod_lookup.first.return_value = (uuid.uuid4(),)

    db.execute = AsyncMock(
        side_effect=[
            not_found,  # check existing product
            MagicMock(),  # insert product
            MagicMock(),  # insert synthetic inventory
            existing_invs,  # existing invoices
            MagicMock(),  # insert order
            prod_lookup,  # product lookup for daily_sales
            not_found,  # existing daily_sales check
            MagicMock(),  # insert daily_sales
        ]
    )

    mappings = [
        {"source_column": "InvoiceNo", "target_column": "invoice_no"},
        {"source_column": "InvoiceDate", "target_column": "invoice_date"},
        {"source_column": "StockCode", "target_column": "sku"},
        {"source_column": "Description", "target_column": "product_name"},
        {"source_column": "Quantity", "target_column": "quantity"},
        {"source_column": "UnitPrice", "target_column": "unit_price"},
        {"source_column": "Country", "target_column": "country"},
    ]

    result = await load_upload(
        db,
        org_id=uuid.uuid4(),
        filename="sample.csv",
        mappings=mappings,
        replace_existing=False,
    )

    assert result["success"] is True
    assert result["products_created"] == 1
    executed_sqls = [str(call[0][0]) for call in db.execute.call_args_list]
    assert any("INSERT INTO inventory" in s for s in executed_sqls)


def test_parse_dates_handles_iso_and_dayfirst():
    """_parse_dates must parse ISO dates (day > 12) and DD/MM/YYYY dates without NaT."""
    import pandas as pd

    from app.services.upload_service import _parse_dates

    iso_dates = pd.Series(["2026-11-15", "2026-12-25", "2026-01-31"])
    parsed_iso = _parse_dates(iso_dates)
    assert parsed_iso.isna().sum() == 0
    assert parsed_iso.dt.day.tolist() == [15, 25, 31]

    uk_dates = pd.Series(["15/11/2026", "25/12/2026"])
    parsed_uk = _parse_dates(uk_dates)
    assert parsed_uk.isna().sum() == 0
    assert parsed_uk.dt.day.tolist() == [15, 25]
