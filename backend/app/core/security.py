"""
Security utilities — JWT token management and password hashing.
Uses argon2 for password hashing per security rules.
Uses python-jose for JWT encode/decode.
"""

import logging
import uuid
from datetime import UTC, datetime, timedelta

from argon2 import PasswordHasher
from argon2.exceptions import VerificationError
from jose import JWTError, jwt

from app.core.config import settings

log = logging.getLogger(__name__)

# ── Password Hashing (argon2) ────────────────────────────

_ph = PasswordHasher(
    time_cost=3,
    memory_cost=65536,
    parallelism=4,
)


def hash_password(plain: str) -> str:
    """Hash a plaintext password using argon2id."""
    return _ph.hash(plain)


def verify_password(plain: str, hashed: str) -> bool:
    """Verify a plaintext password against an argon2id hash."""
    try:
        return _ph.verify(hashed, plain)
    except VerificationError:
        return False


# ── JWT Tokens ───────────────────────────────────────────


def create_access_token(
    data: dict,
    expires_delta: timedelta | None = None,
) -> str:
    """
    Create a signed JWT access token.
    Payload includes 'sub', 'org', 'role', 'jti', 'iat', and 'exp'.
    """
    to_encode = data.copy()
    now = datetime.now(UTC)
    expire = now + (expires_delta or timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES))
    to_encode.update(
        {
            "jti": str(uuid.uuid4()),
            "iat": int(now.timestamp()),
            "exp": expire,
        }
    )
    return jwt.encode(to_encode, settings.SECRET_KEY, algorithm=settings.ALGORITHM)


def decode_access_token(token: str) -> dict | None:
    """
    Decode and validate a JWT token.
    Returns the payload dict or None if invalid/expired.
    """
    try:
        payload = jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
        return payload
    except JWTError:
        return None


async def revoke_token(redis, jti: str | None, ttl_seconds: int) -> None:
    """Add a JWT ID (jti) to the free Redis revocation blocklist until expiry."""
    if not jti or ttl_seconds <= 0:
        return
    try:
        await redis.setex(f"auth:revoked:jti:{jti}", int(ttl_seconds), "1")
    except Exception:
        log.warning("Failed to revoke JWT jti=%s in Redis", jti)


async def is_token_revoked(redis, jti: str | None) -> bool:
    """Check whether a JWT ID (jti) has been explicitly revoked (logged out)."""
    if not jti:
        return False
    try:
        val = await redis.get(f"auth:revoked:jti:{jti}")
        return bool(val and isinstance(val, (str, bytes, int)))
    except Exception:
        log.warning("Failed checking token revocation in Redis")
        return False


async def revoke_user_tokens_before(redis, user_id: str, ttl_seconds: int) -> None:
    """Invalidate all previously issued tokens for user_id (e.g. on password change)."""
    try:
        ts = int(datetime.now(UTC).timestamp())
        await redis.setex(f"auth:pwd_changed_at:{user_id}", max(ttl_seconds, 60), str(ts))
    except Exception:
        log.warning("Failed updating pwd_changed_at marker for user=%s", user_id)


async def is_user_token_invalidated(redis, user_id: str, token_iat: int | float | None) -> bool:
    """Check if the token was issued before the user's latest password change."""
    if token_iat is None:
        return False
    try:
        val = await redis.get(f"auth:pwd_changed_at:{user_id}")
        if val and isinstance(val, (str, bytes, int)):
            return int(token_iat) < int(val)
    except (ValueError, TypeError):
        return False
    except Exception:
        log.warning("Failed checking user token invalidation in Redis")
    return False
