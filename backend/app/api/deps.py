"""
Shared FastAPI dependencies — authentication, DB sessions, RBAC.
"""

from __future__ import annotations

import logging
import uuid

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.audit import get_client_ip, log_audit
from app.core.database import get_db, get_readonly_db  # noqa: F401
from app.core.redis import get_redis  # noqa: F401
from app.core.security import (
    decode_access_token,
    is_token_revoked,
    is_user_token_invalidated,
)
from app.models.user import User

log = logging.getLogger(__name__)

# Bearer token extractor
_bearer_scheme = HTTPBearer(auto_error=False)


async def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer_scheme),
    db: AsyncSession = Depends(get_db),
    redis: Redis = Depends(get_redis),
) -> User:
    """
    Extract and validate the JWT from the Authorization header.
    Verifies signature, expiry, Redis jti revocation, password-change timestamp,
    and active DB user state. Returns the User ORM object or raises 401.
    """
    if not credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing authorization header",
            headers={"WWW-Authenticate": "Bearer"},
        )

    payload = decode_access_token(credentials.credentials)
    if not payload:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token",
            headers={"WWW-Authenticate": "Bearer"},
        )

    user_id = payload.get("sub")
    if not user_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token missing subject",
        )

    if await is_token_revoked(redis, payload.get("jti")):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token has been revoked",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if await is_user_token_invalidated(redis, str(user_id), payload.get("iat")):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session invalidated after password change",
            headers={"WWW-Authenticate": "Bearer"},
        )

    from sqlalchemy import select

    try:
        parsed_user_id = uuid.UUID(str(user_id))
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token subject",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc

    stmt = select(User).where(User.id == parsed_user_id)
    result = await db.execute(stmt)
    user = result.scalar_one_or_none()

    if not user or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found or inactive",
        )

    return user


def require_role(minimum_role: str):
    """
    Dependency factory — checks that the current user's role meets or exceeds
    the minimum required role, logging any 403 denials to audit_log.
    """
    from app.core.rbac import ROLE_HIERARCHY

    async def _check(
        request: Request,
        user: User = Depends(get_current_user),
        db: AsyncSession = Depends(get_db),
    ):
        user_level = ROLE_HIERARCHY.get(user.role, 0)
        required_level = ROLE_HIERARCHY.get(minimum_role, 0)

        if user_level < required_level:
            log.warning(
                "RBAC denied user=%s role=%s required=%s path=%s",
                user.id,
                user.role,
                minimum_role,
                request.url.path,
            )
            await log_audit(
                db,
                action="rbac_denied",
                resource="endpoint",
                resource_id=request.url.path[:120],
                user_id=user.id,
                org_id=user.org_id,
                ip_address=get_client_ip(request),
                details={"user_role": user.role, "required_role": minimum_role},
            )
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Role '{user.role}' insufficient. Requires '{minimum_role}' or higher.",
            )
        return user

    return _check
