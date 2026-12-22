"""
Tests for auth endpoints: login, register, and /me.
"""

import uuid
from datetime import UTC, datetime
from unittest.mock import AsyncMock, MagicMock, patch

import pytest


def _make_fake_user(role="admin"):
    """Create a fake User-like object for mocking."""
    user = MagicMock()
    user.id = uuid.uuid4()
    user.org_id = uuid.uuid4()
    user.email = "admin@demo.local"
    user.hashed_password = "hashed"
    user.full_name = "Admin User"
    user.role = role
    user.is_active = True
    user.created_at = datetime.now(UTC)
    user.updated_at = datetime.now(UTC)
    return user


@pytest.mark.asyncio
async def test_login_missing_body(async_client):
    """Login should return 422 if body is missing."""
    response = await async_client.post("/api/v1/auth/login")
    assert response.status_code == 422


@pytest.mark.asyncio
async def test_login_invalid_credentials(async_client):
    """Login should return 403 for wrong credentials."""
    with patch("app.api.auth.auth_service") as mock_svc:
        from app.core.exceptions import ForbiddenError

        mock_svc.authenticate_user = AsyncMock(
            side_effect=ForbiddenError("Invalid email or password")
        )

        response = await async_client.post(
            "/api/v1/auth/login",
            json={"email": "bad@example.com", "password": "wrongpass"},
        )
        assert response.status_code == 403


@pytest.mark.asyncio
async def test_login_success(async_client):
    """Successful login returns a JWT token."""
    fake_user = _make_fake_user()

    with patch("app.api.auth.auth_service") as mock_svc:
        mock_svc.authenticate_user = AsyncMock(return_value=fake_user)
        mock_svc.build_token_for_user = MagicMock(
            return_value={
                "access_token": "fake.jwt.token",
                "token_type": "bearer",
                "expires_in": 1800,
            }
        )
        # Patch audit log to avoid DB write
        with patch("app.api.auth.log_audit", new_callable=AsyncMock):
            response = await async_client.post(
                "/api/v1/auth/login",
                json={"email": "admin@demo.local", "password": "admin123"},
            )

    assert response.status_code == 200
    data = response.json()
    assert "access_token" in data
    assert data["token_type"] == "bearer"
    assert data["expires_in"] == 1800


@pytest.mark.asyncio
async def test_me_unauthenticated(async_client):
    """GET /me without token should return 401 or 403."""
    response = await async_client.get("/api/v1/auth/me")
    assert response.status_code in (401, 403)


@pytest.mark.asyncio
async def test_register_requires_admin(async_client):
    """Register endpoint should reject non-admin users."""
    from app.api.deps import get_current_user
    from tests.conftest import _test_app

    # Viewer user trying to register
    fake_viewer = _make_fake_user(role="viewer")

    _test_app.dependency_overrides[get_current_user] = lambda: fake_viewer
    try:
        response = await async_client.post(
            "/api/v1/auth/register",
            json={
                "email": "new@demo.local",
                "password": "newpassword123",
                "full_name": "New User",
                "role": "analyst",
            },
            headers={"Authorization": "Bearer fake.token"},
        )
        # Should be 403 (insufficient role)
        assert response.status_code == 403
    finally:
        _test_app.dependency_overrides.pop(get_current_user, None)


@pytest.mark.asyncio
async def test_change_password_success(async_client):
    """Authenticated user can change their password."""
    from app.api.deps import get_current_user
    from tests.conftest import _test_app

    fake_user = _make_fake_user(role="viewer")
    _test_app.dependency_overrides[get_current_user] = lambda: fake_user

    try:
        with patch("app.api.auth.auth_service") as mock_svc:
            mock_svc.change_password = AsyncMock(return_value=True)
            with patch("app.api.auth.log_audit", new_callable=AsyncMock):
                response = await async_client.post(
                    "/api/v1/auth/change-password",
                    json={
                        "current_password": "old_password",
                        "new_password": "new_password_123",
                    },
                    headers={"Authorization": "Bearer fake.token"},
                )
        assert response.status_code == 200
        assert response.json() == {"status": "password_changed"}
    finally:
        _test_app.dependency_overrides.pop(get_current_user, None)


@pytest.mark.asyncio
async def test_change_password_wrong_current(async_client):
    """Change password fails if current password is wrong."""
    from app.api.deps import get_current_user
    from app.core.exceptions import ForbiddenError
    from tests.conftest import _test_app

    fake_user = _make_fake_user(role="viewer")
    _test_app.dependency_overrides[get_current_user] = lambda: fake_user

    try:
        with patch("app.api.auth.auth_service") as mock_svc:
            mock_svc.change_password = AsyncMock(
                side_effect=ForbiddenError("Incorrect current password")
            )
            response = await async_client.post(
                "/api/v1/auth/change-password",
                json={
                    "current_password": "wrong_password",
                    "new_password": "new_password_123",
                },
                headers={"Authorization": "Bearer fake.token"},
            )
        assert response.status_code == 403
    finally:
        _test_app.dependency_overrides.pop(get_current_user, None)


def test_validate_production_settings_rejects_insecure_keys():
    """validate_production_settings must exit if DEBUG=False and key is weak or placeholder."""
    from app.core.config import settings, validate_production_settings

    # 1. Too short
    with (
        patch.object(settings, "DEBUG", False),
        patch.object(settings, "SECRET_KEY", "short-key-123"),
    ):
        with pytest.raises(SystemExit) as exc:
            validate_production_settings()
        assert exc.value.code == 1

    # 2. Contains placeholder word 'generate'
    with (
        patch.object(settings, "DEBUG", False),
        patch.object(settings, "SECRET_KEY", "generate_with_openssl_rand_hex_32_extra_padding"),
    ):
        with pytest.raises(SystemExit) as exc:
            validate_production_settings()
        assert exc.value.code == 1

    # 3. Contains placeholder word 'set_strong'
    with (
        patch.object(settings, "DEBUG", False),
        patch.object(settings, "SECRET_KEY", "set_strong_production_postgres_password_key"),
    ):
        with pytest.raises(SystemExit) as exc:
            validate_production_settings()
        assert exc.value.code == 1

    # 4. In DEBUG=True mode, weak key does not exit
    with patch.object(settings, "DEBUG", True), patch.object(settings, "SECRET_KEY", "short"):
        validate_production_settings()  # should not raise

    # 5. Strong key in DEBUG=False passes cleanly
    strong_key = "a1b2c3d4e5f60718293a4b5c6d7e8f90a1b2c3d4e5f60718293a4b5c6d7e8f90"
    with patch.object(settings, "DEBUG", False), patch.object(settings, "SECRET_KEY", strong_key):
        validate_production_settings()  # should not raise


@pytest.mark.asyncio
async def test_me_includes_org_metadata(async_client):
    """GET /auth/me includes org_name and org_slug when org exists."""
    from app.api.deps import get_current_user
    from tests.conftest import _test_app

    fake_user = _make_fake_user()
    fake_org = MagicMock()
    fake_org.name = "Apex Electronics Co."
    fake_org.slug = "apex-electronics"

    _test_app.dependency_overrides[get_current_user] = lambda: fake_user
    try:
        with patch("app.api.auth.auth_service") as mock_svc:
            mock_svc.get_user_org = AsyncMock(return_value=fake_org)
            response = await async_client.get(
                "/api/v1/auth/me",
                headers={"Authorization": "Bearer fake.token"},
            )
        assert response.status_code == 200
        body = response.json()
        assert body["org_name"] == "Apex Electronics Co."
        assert body["org_slug"] == "apex-electronics"
    finally:
        _test_app.dependency_overrides.pop(get_current_user, None)


@pytest.mark.asyncio
async def test_demo_companies_hidden_in_strict_prod(async_client):
    """GET /auth/demo-companies returns [] when DEBUG=False and ALLOW_DEMO_ORG_SWITCHER=False."""
    from app.core.config import settings

    with (
        patch.object(settings, "DEBUG", False),
        patch.object(settings, "ALLOW_DEMO_ORG_SWITCHER", False),
    ):
        response = await async_client.get("/api/v1/auth/demo-companies")
    assert response.status_code == 200
    assert response.json() == []


@pytest.mark.asyncio
async def test_switch_company_blocked_in_strict_prod(async_client):
    """POST /auth/switch-company must return 403 in strict production mode."""
    from app.api.deps import get_current_user
    from app.core.config import settings
    from tests.conftest import _test_app

    fake_user = _make_fake_user()
    _test_app.dependency_overrides[get_current_user] = lambda: fake_user
    try:
        with (
            patch.object(settings, "DEBUG", False),
            patch.object(settings, "ALLOW_DEMO_ORG_SWITCHER", False),
        ):
            response = await async_client.post(
                "/api/v1/auth/switch-company",
                json={"org_id": str(uuid.uuid4())},
                headers={"Authorization": "Bearer fake.token"},
            )
        assert response.status_code == 403
    finally:
        _test_app.dependency_overrides.pop(get_current_user, None)


@pytest.mark.asyncio
async def test_switch_company_success_in_debug(async_client):
    """POST /auth/switch-company issues new JWT when debug/demo mode is enabled."""
    from app.api.deps import get_current_user
    from app.core.config import settings
    from tests.conftest import _test_app

    fake_user = _make_fake_user()
    target_user = _make_fake_user()
    target_org_id = uuid.uuid4()
    target_user.org_id = target_org_id
    target_user.email = "admin@apex.local"

    _test_app.dependency_overrides[get_current_user] = lambda: fake_user
    try:
        with (
            patch.object(settings, "DEBUG", True),
            patch("app.api.auth.auth_service") as mock_svc,
            patch("app.api.auth.log_audit", new_callable=AsyncMock),
        ):
            mock_svc.switch_company_token = AsyncMock(
                return_value=(
                    {
                        "access_token": "switched.jwt.token",
                        "token_type": "bearer",
                        "expires_in": 3600,
                    },
                    target_user,
                )
            )
            response = await async_client.post(
                "/api/v1/auth/switch-company",
                json={"org_id": str(target_org_id)},
                headers={"Authorization": "Bearer fake.token"},
            )
        assert response.status_code == 200
        assert response.json()["access_token"] == "switched.jwt.token"
    finally:
        _test_app.dependency_overrides.pop(get_current_user, None)


@pytest.mark.asyncio
async def test_update_me_unauthenticated(async_client):
    """PATCH /auth/me without token should return 401 or 403."""
    response = await async_client.patch(
        "/api/v1/auth/me",
        json={"full_name": "Updated Name"},
    )
    assert response.status_code in (401, 403)


@pytest.mark.asyncio
async def test_update_me_profile_success(async_client):
    """PATCH /auth/me updates user profile and company name."""
    from app.api.deps import get_current_user
    from tests.conftest import _test_app

    fake_user = _make_fake_user(role="admin")
    updated_user = _make_fake_user(role="admin")
    updated_user.id = fake_user.id
    updated_user.org_id = fake_user.org_id
    updated_user.full_name = "Updated User"

    fake_org = MagicMock()
    fake_org.name = "Updated Company"
    fake_org.slug = "updated-company"

    _test_app.dependency_overrides[get_current_user] = lambda: fake_user
    try:
        with (
            patch("app.api.auth.auth_service") as mock_svc,
            patch("app.api.auth.excel_log_service") as mock_excel,
            patch("app.api.auth.log_audit", new_callable=AsyncMock),
        ):
            mock_svc.update_user_profile = AsyncMock(return_value=(updated_user, fake_org))
            mock_excel.record_customer_visit = AsyncMock(return_value=None)
            response = await async_client.patch(
                "/api/v1/auth/me",
                json={"full_name": "Updated User", "company_name": "Updated Company"},
                headers={"Authorization": "Bearer fake.token"},
            )
        assert response.status_code == 200
        data = response.json()
        assert data["full_name"] == "Updated User"
        assert data["org_name"] == "Updated Company"
    finally:
        _test_app.dependency_overrides.pop(get_current_user, None)


@pytest.mark.asyncio
async def test_forgot_password_returns_generic_message(async_client):
    """POST /auth/forgot-password never leaks account existence and supports SMTP check."""
    fake_user = _make_fake_user(role="admin")
    with (
        patch("app.api.auth.auth_service") as mock_svc,
        patch("app.api.auth.log_audit", new_callable=AsyncMock),
    ):
        mock_svc.initiate_password_reset = AsyncMock(return_value=(fake_user, True, None))
        resp = await async_client.post(
            "/api/v1/auth/forgot-password",
            json={"email": "user@example.com"},
        )
    assert resp.status_code == 200
    body = resp.json()
    assert body["email_configured"] is True
    assert body["dev_reset_token"] is None


@pytest.mark.asyncio
async def test_reset_password_service_single_use_and_rejection():
    """complete_password_reset accepts valid single-use Redis token and rejects reuse."""
    from app.core.exceptions import ForbiddenError
    from app.core.security import create_password_reset_token, verify_password
    from app.services import auth_service

    fake_user = _make_fake_user(role="admin")
    jti = "testjti123456"
    token = create_password_reset_token(str(fake_user.id), jti, expires_minutes=15)

    redis_store = {f"pwd_reset:{jti}": str(fake_user.id)}
    fake_redis = AsyncMock()
    fake_redis.get = AsyncMock(side_effect=lambda k: redis_store.get(k))
    fake_redis.delete = AsyncMock(side_effect=lambda k: redis_store.pop(k, None))

    fake_db = AsyncMock()
    fake_db.commit = AsyncMock()

    with patch("app.services.auth_service.get_user_by_id", new=AsyncMock(return_value=fake_user)):
        user = await auth_service.complete_password_reset(
            fake_db,
            fake_redis,
            token=token,
            new_password="new_secure_password_99",
        )
        assert verify_password("new_secure_password_99", user.hashed_password)
        assert f"pwd_reset:{jti}" not in redis_store

        with pytest.raises(ForbiddenError):
            await auth_service.complete_password_reset(
                fake_db,
                fake_redis,
                token=token,
                new_password="another_password_99",
            )


@pytest.mark.asyncio
async def test_reset_password_endpoint_success(async_client):
    """POST /auth/reset-password completes reset and returns 200."""
    fake_user = _make_fake_user(role="admin")
    with (
        patch("app.api.auth.auth_service") as mock_svc,
        patch("app.api.auth.excel_log_service") as mock_excel,
        patch("app.api.auth.log_audit", new_callable=AsyncMock),
    ):
        mock_svc.complete_password_reset = AsyncMock(return_value=fake_user)
        mock_excel.record_customer_visit = AsyncMock(return_value=None)
        resp = await async_client.post(
            "/api/v1/auth/reset-password",
            json={"token": "signed.reset.token.value", "new_password": "newpassword123"},
        )
    assert resp.status_code == 200
    assert resp.json() == {"status": "password_reset"}
