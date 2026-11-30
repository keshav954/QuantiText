"""
Auth service — login, registration, and user lookup.
Business logic only — no HTTP concerns.
"""

from __future__ import annotations

import uuid

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.exceptions import ConflictError, ForbiddenError, NotFoundError
from app.core.security import create_access_token, hash_password, verify_password
from app.models.user import User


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


async def delete_user_account(
    db: AsyncSession,
    *,
    user: User,
    current_password: str,
) -> None:
    """
    Verify current password and permanently delete the user's account
    and personal chat sessions/messages. Prevents deleting the last active org admin.
    """
    if not verify_password(current_password, user.hashed_password):
        raise ForbiddenError("Current password is incorrect")

    if user.role == "admin":
        res = await db.execute(
            text("""
                SELECT COUNT(*) FROM users
                WHERE org_id = :org_id AND role = 'admin' AND is_active = TRUE AND id != :uid
            """),
            {"org_id": str(user.org_id), "uid": str(user.id)},
        )
        remaining_admins = res.scalar()
        if isinstance(remaining_admins, int) and remaining_admins == 0:
            raise ConflictError(
                "Cannot delete the sole active administrator in your organization."
            )

    uid_str = str(user.id)
    await db.execute(
        text(
            "DELETE FROM chat_messages WHERE session_id IN (SELECT id FROM chat_sessions WHERE user_id = :uid)"
        ),
        {"uid": uid_str},
    )
    await db.execute(
        text("DELETE FROM chat_sessions WHERE user_id = :uid"),
        {"uid": uid_str},
    )
    await db.execute(
        text("UPDATE recommendations SET approved_by = NULL WHERE approved_by = :uid"),
        {"uid": uid_str},
    )
    await db.execute(
        text("UPDATE reports SET generated_by = NULL WHERE generated_by = :uid"),
        {"uid": uid_str},
    )
    await db.execute(
        text("DELETE FROM users WHERE id = :uid"),
        {"uid": uid_str},
    )
    await db.commit()
