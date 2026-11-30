"""
Zero-cost Redis rate limiting, login brute-force lockout, AI quotas, and ML cooldowns.
Uses only self-hosted Redis (`redis.asyncio.Redis`). Zero paid services.
"""

from __future__ import annotations

import hashlib
import logging
import uuid

from fastapi import HTTPException, status
from redis.asyncio import Redis

from app.core.config import settings

log = logging.getLogger(__name__)

_LOGIN_MAX_FAILURES = 5
_LOGIN_LOCKOUT_SECONDS = 900  # 15 minutes


def _email_fingerprint(email: str) -> str:
    """Hash normalized email for Redis key privacy."""
    normalized = email.strip().lower().encode("utf-8")
    return hashlib.sha256(normalized).hexdigest()[:24]


async def _safe_get_int(redis: Redis, key: str) -> int:
    """Read an integer counter/flag from Redis, tolerant of unit-test mocks."""
    try:
        val = await redis.get(key)
        if val is None:
            return 0
        if isinstance(val, (int, str, bytes)):
            return int(val)
    except (ValueError, TypeError):
        return 0
    except Exception:
        log.warning("Redis read unavailable for key=%s", key)
    return 0


async def _safe_incr(redis: Redis, key: str, ttl_seconds: int) -> int:
    """Increment a Redis counter and attach a window TTL on first write."""
    try:
        count = await redis.incr(key)
        if isinstance(count, bool) or not isinstance(count, int):
            return 1
        if count == 1:
            await redis.expire(key, ttl_seconds)
        return count
    except Exception:
        log.warning("Redis increment unavailable for key=%s", key)
        return 1


async def enforce_rate_limit(
    redis: Redis,
    *,
    key: str,
    max_requests: int,
    window_seconds: int,
    message: str = "Too many requests. Please slow down.",
) -> None:
    """Enforce a fixed-window counter in Redis, raising HTTP 429 on breach."""
    redis_key = f"rl:{key}"
    count = await _safe_incr(redis, redis_key, window_seconds)
    if count > max_requests:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=message,
            headers={"Retry-After": str(window_seconds)},
        )


async def enforce_login_protection(redis: Redis, ip: str | None, email: str) -> None:
    """Check per-IP and per-account lockouts before verifying passwords."""
    email_fp = _email_fingerprint(email)
    lock_key = f"auth:lockout:{email_fp}"
    if await _safe_get_int(redis, lock_key) >= 1:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Account temporarily locked due to too many failed login attempts. Try again in 15 minutes.",
            headers={"Retry-After": str(_LOGIN_LOCKOUT_SECONDS)},
        )

    client_ip = ip or "unknown"
    await enforce_rate_limit(
        redis,
        key=f"login:ip:{client_ip}",
        max_requests=15,
        window_seconds=300,
        message="Too many login attempts from this network. Please wait a few minutes.",
    )
    await enforce_rate_limit(
        redis,
        key=f"login:acct:{email_fp}",
        max_requests=8,
        window_seconds=900,
        message="Too many login attempts for this account. Please try again later.",
    )


async def record_failed_login(redis: Redis, email: str) -> None:
    """Track consecutive failed password attempts and trigger progressive lockout."""
    email_fp = _email_fingerprint(email)
    failures = await _safe_incr(redis, f"auth:fail:{email_fp}", _LOGIN_LOCKOUT_SECONDS)
    if failures >= _LOGIN_MAX_FAILURES:
        try:
            await redis.setex(f"auth:lockout:{email_fp}", _LOGIN_LOCKOUT_SECONDS, "1")
        except Exception:
            log.warning("Failed setting login lockout flag for account hash=%s", email_fp)


async def clear_failed_login(redis: Redis, email: str) -> None:
    """Reset failed login counters after a valid authentication."""
    email_fp = _email_fingerprint(email)
    try:
        await redis.delete(f"auth:fail:{email_fp}", f"auth:lockout:{email_fp}")
    except Exception:
        log.warning("Failed clearing login counters for account hash=%s", email_fp)


async def enforce_ai_quota(redis: Redis, *, org_id: uuid.UUID, user_id: uuid.UUID) -> None:
    """Enforce per-user per-minute and daily AI invocation caps using free Redis."""
    await enforce_rate_limit(
        redis,
        key=f"ai:rpm:{org_id}:{user_id}",
        max_requests=settings.AI_RPM_PER_USER,
        window_seconds=60,
        message="AI request rate limit reached. Please wait a minute before retrying.",
    )
    await enforce_rate_limit(
        redis,
        key=f"ai:daily:{org_id}:{user_id}",
        max_requests=settings.AI_DAILY_QUOTA_PER_USER,
        window_seconds=86400,
        message="Daily AI usage quota reached for your user account.",
    )


async def enforce_retrain_cooldown(
    redis: Redis,
    *,
    org_id: uuid.UUID,
    product_id: uuid.UUID,
    cooldown_seconds: int = 300,
) -> None:
    """Prevent repeated CPU-heavy LightGBM retraining of the same product."""
    cd_key = f"ml:retrain_cd:{org_id}:{product_id}"
    if await _safe_get_int(redis, cd_key) >= 1:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Model retrain cooldown active for this product. Please wait a few minutes.",
            headers={"Retry-After": str(cooldown_seconds)},
        )
    try:
        await redis.setex(cd_key, cooldown_seconds, "1")
    except Exception:
        log.warning("Failed setting retrain cooldown for key=%s", cd_key)
