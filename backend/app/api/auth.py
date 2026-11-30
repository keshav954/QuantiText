"""
Auth router — login, logout, register, profile, and account deletion endpoints.
"""

from datetime import UTC, datetime

from fastapi import APIRouter, Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, get_db, get_redis, require_role
from app.core.audit import get_client_ip, log_audit, mask_email
from app.core.config import settings
from app.core.exceptions import ForbiddenError
from app.core.rate_limit import (
    clear_failed_login,
    enforce_login_protection,
    record_failed_login,
)
from app.core.security import (
    decode_access_token,
    revoke_token,
    revoke_user_tokens_before,
)
from app.models.user import User
from app.schemas.auth import (
    ChangePasswordRequest,
    DeleteAccountRequest,
    LoginRequest,
    RegisterRequest,
    TokenResponse,
    UserRead,
)
from app.services import auth_service

router = APIRouter(prefix="/auth", tags=["auth"])
_bearer_optional = HTTPBearer(auto_error=False)


@router.post("/login", response_model=TokenResponse)
async def login(
    body: LoginRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
    redis: Redis = Depends(get_redis),
) -> TokenResponse:
    """
    Authenticate with email + password, receive a JWT.
    Enforces Redis-backed per-IP and per-account rate limits/lockouts and logs failures.
    """
    ip = get_client_ip(request)
    await enforce_login_protection(redis, ip, body.email)

    try:
        user = await auth_service.authenticate_user(db, body.email, body.password)
    except ForbiddenError:
        await record_failed_login(redis, body.email)
        await log_audit(
            db,
            action="login_failed",
            resource="user",
            ip_address=ip,
            details={"email_masked": mask_email(body.email)},
        )
        raise

    await clear_failed_login(redis, body.email)
    token_data = auth_service.build_token_for_user(user)

    await log_audit(
        db,
        action="login",
        resource="user",
        resource_id=str(user.id),
        user_id=user.id,
        org_id=user.org_id,
        ip_address=ip,
    )

    return TokenResponse(**token_data)


@router.post("/logout", status_code=200)
async def logout(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer_optional),
    db: AsyncSession = Depends(get_db),
    redis: Redis = Depends(get_redis),
    current_user: User = Depends(get_current_user),
) -> dict:
    """Revoke the active JWT in Redis so it cannot be reused after sign-out."""
    if credentials:
        payload = decode_access_token(credentials.credentials)
        if payload and payload.get("jti"):
            exp = int(payload.get("exp") or 0)
            remaining = max(60, exp - int(datetime.now(UTC).timestamp()))
            await revoke_token(redis, str(payload["jti"]), remaining)

    await log_audit(
        db,
        action="logout",
        resource="user",
        resource_id=str(current_user.id),
        user_id=current_user.id,
        org_id=current_user.org_id,
        ip_address=get_client_ip(request),
    )
    return {"status": "logged_out"}


@router.post(
    "/register",
    response_model=UserRead,
    status_code=201,
    dependencies=[Depends(require_role("admin"))],
)
async def register(
    body: RegisterRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> UserRead:
    """
    Register a new user (admin-only).
    The new user is created in the same org as the admin.
    """
    user = await auth_service.create_user(
        db,
        org_id=current_user.org_id,
        email=body.email,
        password=body.password,
        full_name=body.full_name,
        role=body.role,
    )

    await log_audit(
        db,
        action="register",
        resource="user",
        resource_id=str(user.id),
        user_id=current_user.id,
        org_id=current_user.org_id,
        details={"new_user_email": body.email, "role": body.role},
        ip_address=get_client_ip(request),
    )

    return UserRead.model_validate(user)


@router.get("/me", response_model=UserRead)
async def get_me(
    current_user: User = Depends(get_current_user),
) -> UserRead:
    """Get the currently authenticated user's profile."""
    return UserRead.model_validate(current_user)


@router.post("/change-password", status_code=200)
async def change_password(
    body: ChangePasswordRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
    redis: Redis = Depends(get_redis),
    current_user: User = Depends(get_current_user),
) -> dict:
    """
    Change the current user's password and invalidate prior active JWTs.
    """
    ip = get_client_ip(request)
    try:
        await auth_service.change_password(
            db,
            user=current_user,
            current_password=body.current_password,
            new_password=body.new_password,
        )
    except ForbiddenError:
        await log_audit(
            db,
            action="change_password_failed",
            resource="user",
            resource_id=str(current_user.id),
            user_id=current_user.id,
            org_id=current_user.org_id,
            ip_address=ip,
        )
        raise

    await revoke_user_tokens_before(
        redis, str(current_user.id), settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60
    )

    await log_audit(
        db,
        action="change_password",
        resource="user",
        resource_id=str(current_user.id),
        user_id=current_user.id,
        org_id=current_user.org_id,
        ip_address=ip,
    )

    return {"status": "password_changed"}


@router.delete("/me", status_code=200)
async def delete_my_account(
    body: DeleteAccountRequest,
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer_optional),
    db: AsyncSession = Depends(get_db),
    redis: Redis = Depends(get_redis),
    current_user: User = Depends(get_current_user),
) -> dict:
    """
    Self-service permanent account deletion with password confirmation
    and active JWT revocation.
    """
    ip = get_client_ip(request)
    org_id = current_user.org_id
    role = current_user.role

    await auth_service.delete_user_account(
        db,
        user=current_user,
        current_password=body.current_password,
    )

    if credentials:
        payload = decode_access_token(credentials.credentials)
        if payload and payload.get("jti"):
            exp = int(payload.get("exp") or 0)
            remaining = max(60, exp - int(datetime.now(UTC).timestamp()))
            await revoke_token(redis, str(payload["jti"]), remaining)

    await revoke_user_tokens_before(
        redis, str(current_user.id), settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60
    )

    await log_audit(
        db,
        action="delete_account",
        resource="user",
        resource_id=str(current_user.id),
        org_id=org_id,
        ip_address=ip,
        details={"role": role},
    )

    return {"status": "account_deleted"}
