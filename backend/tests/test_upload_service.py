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
