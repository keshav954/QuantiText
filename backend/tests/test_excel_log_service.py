"""
Tests for multi-domain Excel persistence, self-service signup, and .xlsx export.
"""

from __future__ import annotations

import uuid
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from openpyxl import load_workbook

from app.services import excel_log_service


@pytest.mark.asyncio
async def test_record_user_created_and_interaction_creates_all_domains(tmp_path):
    """Creating a user ID and interacting logs rows into all-domain Excel sheets."""
    wb_path = tmp_path / "quantitext_all_domains.xlsx"
    uid = uuid.uuid4()
    oid = uuid.uuid4()

    await excel_log_service.record_user_created(
        user_id=uid,
        org_id=oid,
        org_name="Test Corp",
        org_slug="test-corp",
        email="tester@testcorp.local",
        full_name="Test User",
        role="admin",
        source="self_signup",
        workbook_path=wb_path,
    )
    await excel_log_service.record_interaction(
        action="chat_query",
        resource="copilot",
        resource_id="sess-1",
        user_id=uid,
        org_id=oid,
        details={"question": "Top 5 products?", "has_sql": True, "row_count": 5},
        ip_address="127.0.0.1",
        workbook_path=wb_path,
    )

    assert wb_path.exists()
    wb = load_workbook(wb_path)
    for expected_sheet in excel_log_service.DOMAIN_HEADERS:
        assert expected_sheet in wb.sheetnames

    assert wb["Users_Auth"].cell(row=2, column=4).value == "tester@testcorp.local"
    assert wb["Organizations"].cell(row=2, column=2).value == "Test Corp"
    assert wb["Interactions_Log"].cell(row=2, column=2).value == "copilot"
    assert wb["AI_Chatbot"].cell(row=2, column=5).value == "Top 5 products?"


@pytest.mark.asyncio
async def test_signup_endpoint_creates_id_and_logs_excel(async_client):
    """POST /api/v1/auth/signup creates org + user ID and records Excel entry."""
    fake_user = MagicMock()
    fake_user.id = uuid.uuid4()
    fake_user.org_id = uuid.uuid4()
    fake_user.email = "newuser@example.com"
    fake_user.full_name = "New User"
    fake_user.role = "admin"
    fake_user.created_at = None

    fake_org = MagicMock()
    fake_org.id = fake_user.org_id
    fake_org.name = "New Org"
    fake_org.slug = "new-org-123456"

    with (
        patch("app.api.auth.auth_service") as mock_auth,
        patch("app.api.auth.excel_log_service") as mock_excel,
        patch("app.api.auth.log_audit", new_callable=AsyncMock) as mock_audit,
    ):
        mock_auth.create_org_and_admin_user = AsyncMock(return_value=(fake_user, fake_org))
        mock_auth.build_token_for_user = MagicMock(
            return_value={
                "access_token": "signup.jwt.token",
                "token_type": "bearer",
                "expires_in": 3600,
            }
        )
        mock_excel.record_user_created = AsyncMock(return_value=None)

        resp = await async_client.post(
            "/api/v1/auth/signup",
            json={
                "email": "newuser@example.com",
                "password": "password123",
                "full_name": "New User",
                "company_name": "New Org",
            },
        )

    assert resp.status_code == 201
    assert resp.json()["access_token"] == "signup.jwt.token"
    mock_excel.record_user_created.assert_awaited_once()
    mock_audit.assert_awaited_once()


@pytest.mark.asyncio
async def test_export_all_domains_excel_endpoint(async_client):
    """GET /api/v1/reports/export/all-domains.xlsx streams an .xlsx workbook."""
    from app.api.deps import get_current_user
    from tests.conftest import _test_app

    fake_user = MagicMock()
    fake_user.id = uuid.uuid4()
    fake_user.org_id = uuid.uuid4()
    fake_user.role = "viewer"
    fake_user.is_active = True

    _test_app.dependency_overrides[get_current_user] = lambda: fake_user
    try:
        with (
            patch(
                "app.services.excel_log_service.export_all_domains_workbook",
                new_callable=AsyncMock,
                return_value=b"PK\x03\x04fake-xlsx-bytes",
            ),
            patch("app.api.report.log_audit", new_callable=AsyncMock),
        ):
            resp = await async_client.get(
                "/api/v1/reports/export/all-domains.xlsx",
                headers={"Authorization": "Bearer fake.token"},
            )
        assert resp.status_code == 200
        assert "spreadsheetml.sheet" in resp.headers["content-type"]
        assert resp.content.startswith(b"PK\x03\x04")
    finally:
        _test_app.dependency_overrides.pop(get_current_user, None)
