"""
Auth service — login, registration, and user lookup.
Business logic only — no HTTP concerns.
"""

from __future__ import annotations

import asyncio
import logging
import smtplib
import uuid
from email.message import EmailMessage

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.exceptions import ConflictError, ForbiddenError, NotFoundError
from app.core.security import (
    create_access_token,
    create_password_reset_token,
    decode_password_reset_token,
    hash_password,
    verify_password,
)
from app.models.org import Org
from app.models.user import User

log = logging.getLogger(__name__)
RESET_TOKEN_TTL_SECONDS = 900


async def authenticate_user(
    db: AsyncSession,
    email: str,
    password: str,
) -> User:
    """
    Verify credentials and return the user.
    Raises ForbiddenError if credentials are invalid or account is inactive.
    """
    stmt = select(User).where(User.email == email)
    result = await db.execute(stmt)
    user = result.scalar_one_or_none()

    if not user or not verify_password(password, user.hashed_password):
        raise ForbiddenError("Invalid email or password")

    if not user.is_active:
        raise ForbiddenError("Account is deactivated")

    return user


async def create_user(
    db: AsyncSession,
    *,
    org_id: uuid.UUID,
    email: str,
    password: str,
    full_name: str,
    role: str = "viewer",
) -> User:
    """
    Register a new user. Raises ConflictError if email already taken.
    """
    # Check for existing email
    stmt = select(User).where(User.email == email)
    result = await db.execute(stmt)
    if result.scalar_one_or_none():
        raise ConflictError(f"Email '{email}' is already registered")

    user = User(
        id=uuid.uuid4(),
        org_id=org_id,
        email=email,
        hashed_password=hash_password(password),
        full_name=full_name,
        role=role,
    )
    db.add(user)
    await db.commit()
    await db.refresh(user)
    return user


async def create_org_and_admin_user(
    db: AsyncSession,
    *,
    email: str,
    password: str,
    full_name: str,
    company_name: str | None = None,
) -> tuple[User, Org]:
    """Create a new workspace organization and its admin user ID."""
    import re

    existing = await db.execute(select(User).where(User.email == email))
    if existing.scalar_one_or_none():
        raise ConflictError(f"Email '{email}' is already registered")

    org_title = (company_name or "").strip() or f"{full_name.strip()} Workspace"
    base_slug = re.sub(r"[^a-z0-9]+", "-", org_title.lower()).strip("-")[:60] or "org"
    slug = f"{base_slug}-{uuid.uuid4().hex[:6]}"

    org = Org(
        id=uuid.uuid4(),
        name=org_title,
        slug=slug,
        description="Self-registered organization workspace",
        settings={"source": "self_signup"},
    )
    user = User(
        id=uuid.uuid4(),
        org_id=org.id,
        email=email,
        hashed_password=hash_password(password),
        full_name=full_name,
        role="admin",
    )
    db.add(org)
    db.add(user)
    await db.commit()
    await db.refresh(org)
    await db.refresh(user)
    return user, org


async def get_user_by_id(db: AsyncSession, user_id: uuid.UUID) -> User:
    """Fetch a user by ID. Raises NotFoundError if not found."""
    stmt = select(User).where(User.id == user_id)
    result = await db.execute(stmt)
    user = result.scalar_one_or_none()
    if not user:
        raise NotFoundError("User", str(user_id))
    return user


def build_token_for_user(user: User) -> dict:
    """Create a JWT token payload for the given user."""
    token = create_access_token(
        data={
            "sub": str(user.id),
            "org": str(user.org_id),
            "role": user.role,
            "email": user.email,
        }
    )
    return {
        "access_token": token,
        "token_type": "bearer",
        "expires_in": settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
    }


async def change_password(
    db: AsyncSession,
    *,
    user: User,
    current_password: str,
    new_password: str,
) -> None:
    """
    Verify the current password and update to the new one.
    Raises ForbiddenError if the current password is wrong.
    """
    if not verify_password(current_password, user.hashed_password):
        raise ForbiddenError("Current password is incorrect")

    user.hashed_password = hash_password(new_password)
    db.add(user)
    await db.commit()


async def update_user_profile(
    db: AsyncSession,
    *,
    user: User,
    full_name: str | None = None,
    company_name: str | None = None,
) -> tuple[User, Org | None]:
    """Update the user's full name and (for admins) active organization name."""
    if full_name is not None and full_name.strip():
        user.full_name = full_name.strip()
        db.add(user)

    org = await get_user_org(db, user.org_id)
    if company_name is not None and company_name.strip() and org and user.role == "admin":
        org.name = company_name.strip()
        db.add(org)

    await db.commit()
    await db.refresh(user)
    if org:
        await db.refresh(org)
    return user, org


def infer_org_source(org: Org) -> str:
    """Map org.settings['source'] into a human-friendly source label."""
    raw = (
        str((org.settings or {}).get("source", "")).lower()
        if isinstance(org.settings, dict)
        else ""
    )
    if "kaggle" in raw:
        return "Kaggle"
    if "excel" in raw:
        return "MS Excel"
    if "raw" in raw:
        return "Raw SQL"
    return "Seeded"


async def get_user_org(db: AsyncSession, org_id: uuid.UUID) -> Org | None:
    """Fetch organization metadata for a user's org_id."""
    result = await db.execute(select(Org).where(Org.id == org_id))
    return result.scalar_one_or_none()


async def list_switchable_companies(db: AsyncSession) -> list[dict]:
    """List organizations with an active primary admin account for demo switching."""
    orgs = (await db.execute(select(Org).order_by(Org.name))).scalars().all()
    users = (
        (await db.execute(select(User).where(User.is_active.is_(True)).order_by(User.created_at)))
        .scalars()
        .all()
    )
    primary_email_by_org: dict[uuid.UUID, str] = {}
    for user in users:
        existing = primary_email_by_org.get(user.org_id)
        if existing is None or (user.role == "admin" and not existing.startswith("admin")):
            primary_email_by_org[user.org_id] = user.email

    return [
        {
            "id": org.id,
            "name": org.name,
            "slug": org.slug,
            "source": infer_org_source(org),
            "admin_email": primary_email_by_org.get(org.id),
        }
        for org in orgs
    ]


async def switch_company_token(
    db: AsyncSession,
    *,
    target_org_id: uuid.UUID,
) -> tuple[dict, User]:
    """Issue a fresh JWT for an active user in target_org_id (preferring admin role)."""
    org = await get_user_org(db, target_org_id)
    if not org:
        raise NotFoundError("Organization", str(target_org_id))

    result = await db.execute(
        select(User)
        .where(User.org_id == target_org_id, User.is_active.is_(True))
        .order_by(User.created_at)
    )
    candidates = result.scalars().all()
    if not candidates:
        raise NotFoundError("Active user for organization", str(target_org_id))

    target_user = next((u for u in candidates if u.role == "admin"), candidates[0])
    return build_token_for_user(target_user), target_user


def is_smtp_configured() -> bool:
    """Return True when SMTP credentials are configured for outgoing emails."""
    return bool(
        settings.SMTP_HOST.strip() and settings.SMTP_USER.strip() and settings.SMTP_PASSWORD.strip()
    )


def _send_email_sync(*, to_email: str, subject: str, body: str) -> None:
    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = settings.SMTP_FROM.strip() or settings.SMTP_USER.strip()
    msg["To"] = to_email
    msg.set_content(body)

    host = settings.SMTP_HOST.strip()
    port = settings.SMTP_PORT
    if port == 465:
        with smtplib.SMTP_SSL(host, port, timeout=15) as server:
            server.login(settings.SMTP_USER.strip(), settings.SMTP_PASSWORD)
            server.send_message(msg)
    else:
        with smtplib.SMTP(host, port, timeout=15) as server:
            server.starttls()
            server.login(settings.SMTP_USER.strip(), settings.SMTP_PASSWORD)
            server.send_message(msg)


async def initiate_password_reset(
    db: AsyncSession,
    redis,
    *,
    email: str,
) -> tuple[User | None, bool, str | None]:
    """
    Create a single-use password-reset token and send via SMTP when configured.
    Returns (user_if_found, smtp_configured, dev_token_only_when_debug).
    """
    normalized = email.strip().lower()
    result = await db.execute(select(User).where(func.lower(User.email) == normalized))
    user = result.scalar_one_or_none()
    smtp_ready = is_smtp_configured()

    if not user or not user.is_active:
        return None, smtp_ready, None

    jti = uuid.uuid4().hex
    token = create_password_reset_token(str(user.id), jti, expires_minutes=15)
    await redis.set(f"pwd_reset:{jti}", str(user.id), ex=RESET_TOKEN_TTL_SECONDS)

    reset_url = f"{settings.APP_BASE_URL.rstrip('/')}/login?reset_token={token}"
    if smtp_ready:
        body = (
            f"Hi {user.full_name},\n\n"
            f"Use this link to reset your QuantiText password (valid for 15 minutes):\n\n"
            f"{reset_url}\n\n"
            f"Or paste this reset code:\n{token}\n\n"
            "If you did not request a password reset, you can ignore this email.\n"
        )
        await asyncio.to_thread(
            _send_email_sync,
            to_email=user.email,
            subject="Reset your QuantiText password",
            body=body,
        )
        return user, True, None

    if settings.DEBUG:
        log.info("Password reset requested for %s (dev reset link: %s)", user.email, reset_url)
        return user, False, token

    log.warning("Password reset requested for %s, but SMTP is not configured.", user.email)
    return user, False, None


async def complete_password_reset(
    db: AsyncSession,
    redis,
    *,
    token: str,
    new_password: str,
) -> User:
    """Validate a single-use password reset token and update the user's password."""
    payload = decode_password_reset_token(token.strip())
    if not payload:
        raise ForbiddenError("Reset link is invalid or has expired")

    jti = str(payload["jti"])
    sub = str(payload["sub"])
    redis_key = f"pwd_reset:{jti}"
    stored_uid = await redis.get(redis_key)
    if not stored_uid or str(stored_uid) != sub:
        raise ForbiddenError("Reset link has already been used or expired")

    user = await get_user_by_id(db, uuid.UUID(sub))
    if not user.is_active:
        raise ForbiddenError("Account is deactivated")

    user.hashed_password = hash_password(new_password)
    db.add(user)
    await db.commit()
    await redis.delete(redis_key)
    return user
