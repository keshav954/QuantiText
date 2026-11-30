"""
Application settings loaded exclusively from environment variables.
Never hardcode secrets. Copy .env.example to .env for local development.
"""

from __future__ import annotations

import logging
import sys
from urllib.parse import urlsplit

from pydantic_settings import BaseSettings, SettingsConfigDict

log = logging.getLogger(__name__)

_DEFAULT_SECRET = "change-this-to-a-random-64-char-string"


class Settings(BaseSettings):
    """
    All configuration is read from environment variables (or .env file).
    Fields use UPPER_SNAKE_CASE matching the env var names exactly.
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
    )

    # ── App ──────────────────────────────────────────────
    APP_NAME: str = "QuantiText"
    DEBUG: bool = False
    API_PREFIX: str = "/api/v1"

    # ── CORS (comma-separated origins) ───────────────────
    CORS_ORIGINS: str = "http://localhost:5173,http://localhost:3000"

    # ── PostgreSQL ───────────────────────────────────────
    DATABASE_URL: str = "postgresql+asyncpg://quantitext:changeme_dev_only@postgres:5432/quantitext"
    DATABASE_URL_SYNC: str = (
        "postgresql+psycopg2://quantitext:changeme_dev_only@postgres:5432/quantitext"
    )
    DB_READONLY_URL: str = (
        "postgresql+asyncpg://quantitext:changeme_dev_only@postgres:5432/quantitext"
    )

    # ── Redis ────────────────────────────────────────────
    REDIS_URL: str = "redis://redis:6379/0"
    REDIS_PASSWORD: str = ""

    # ── Auth / JWT ───────────────────────────────────────
    SECRET_KEY: str = _DEFAULT_SECRET
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60  # 1 hour
    ALGORITHM: str = "HS256"

    # ── LLM Provider ─────────────────────────────────────
    LLM_PROVIDER: str = "auto"  # ollama | gemini | auto
    GEMINI_API_KEY: str = ""
    LLM_MODEL: str = "gemini-3.5-flash"
    GEMINI_TIMEOUT_SECONDS: float = 30.0
    ALLOW_CLOUD_LLM_PRIORITY: bool = False  # Keep free local-first routing unless opted in
    AI_RPM_PER_USER: int = 20
    AI_DAILY_QUOTA_PER_USER: int = 150

    # ── Ollama (local LLM) ───────────────────────────────
    OLLAMA_BASE_URL: str = "http://ollama:11434"
    OLLAMA_SQL_MODEL: str = "qwen2.5-coder:7b"
    OLLAMA_TEXT_MODEL: str = "llama3:8b"

    # ── Embeddings ───────────────────────────────────────
    EMBEDDING_MODEL: str = "all-MiniLM-L6-v2"
    EMBEDDING_DIMENSION: int = 384

    # ── MLflow ───────────────────────────────────────────
    MLFLOW_TRACKING_URI: str = "http://localhost:5000"

    # ── SQL Safety (seconds) ─────────────────────────────
    SQL_STATEMENT_TIMEOUT: int = 10

    @property
    def cors_origin_list(self) -> list[str]:
        """Parse comma-separated CORS_ORIGINS into a list."""
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]


# Singleton — import this everywhere
settings = Settings()


_INSECURE_SECRET_SUBSTRINGS = (
    "generate",
    "change",
    "set_strong",
    "placeholder",
    "secret",
    "default",
    "quantitext",
)

_INSECURE_PASSWORD_SUBSTRINGS = (
    "changeme",
    "set_strong",
    "placeholder",
    "password",
    "example",
)


def _is_weak_password(pw: str | None) -> bool:
    if not pw:
        return True
    lower = pw.lower().strip()
    return any(sub in lower for sub in _INSECURE_PASSWORD_SUBSTRINGS)


def validate_production_settings() -> None:
    """
    Called at startup. Refuses to boot in production with insecure defaults or placeholders.
    Enforces strong SECRET_KEY, non-placeholder DB/Redis passwords, bi_readonly isolation,
    and explicit CORS origins.
    """
    if not settings.DEBUG:
        key = settings.SECRET_KEY.lower().strip()
        if (
            len(settings.SECRET_KEY) < 32
            or settings.SECRET_KEY == _DEFAULT_SECRET
            or any(sub in key for sub in _INSECURE_SECRET_SUBSTRINGS)
        ):
            log.critical(
                "FATAL: Insecure SECRET_KEY detected in production environment. "
                "SECRET_KEY must be at least 32 characters long and cannot be a placeholder. "
                "Generate a cryptographically secure key with: openssl rand -hex 32"
            )
            sys.exit(1)

        db_pw = urlsplit(settings.DATABASE_URL).password
        if _is_weak_password(db_pw):
            log.critical("FATAL: Weak or placeholder DATABASE_URL password detected in production.")
            sys.exit(1)

        ro_parts = urlsplit(settings.DB_READONLY_URL)
        if ro_parts.username == "quantitext" or _is_weak_password(ro_parts.password):
            log.critical(
                "FATAL: DB_READONLY_URL in production must use dedicated bi_readonly role "
                "with a strong non-placeholder password."
            )
            sys.exit(1)

        redis_pw = settings.REDIS_PASSWORD or urlsplit(settings.REDIS_URL).password
        if _is_weak_password(redis_pw):
            log.critical("FATAL: Missing or placeholder Redis password detected in production.")
            sys.exit(1)

        if "*" in settings.cors_origin_list:
            log.critical("FATAL: Wildcard '*' is forbidden in CORS_ORIGINS in production.")
            sys.exit(1)
