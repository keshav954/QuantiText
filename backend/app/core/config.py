"""
Application settings loaded exclusively from environment variables.
Never hardcode secrets. Copy .env.example to .env for local development.
"""

from __future__ import annotations

import logging
import os
import sys

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

log = logging.getLogger(__name__)

_DEFAULT_SECRET = "change-this-to-a-random-64-char-string"


_DEFAULT_DB_URL = "postgresql+asyncpg://quantitext:changeme_dev_only@postgres:5432/quantitext"
_DEFAULT_DB_URL_SYNC = "postgresql+psycopg2://quantitext:changeme_dev_only@postgres:5432/quantitext"


def _normalize_db_url(url: str, driver: str) -> str:
    """Normalize Postgres scheme (including Render postgres://) to the target SQLAlchemy driver."""
    stripped = url.strip()
    if not stripped:
        return stripped
    for prefix in (
        "postgresql+asyncpg://",
        "postgresql+psycopg2://",
        "postgresql://",
        "postgres://",
    ):
        if stripped.startswith(prefix):
            normalized = f"postgresql+{driver}://{stripped[len(prefix) :]}"
            if driver == "asyncpg" and "sslmode=" in normalized:
                normalized = normalized.replace("sslmode=", "ssl=")
            elif driver == "psycopg2" and "ssl=" in normalized and "sslmode=" not in normalized:
                normalized = normalized.replace("ssl=", "sslmode=")
            return normalized
    return stripped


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
    ALLOW_DEMO_ORG_SWITCHER: bool = False
    OWNER_EMAIL: str = ""

    # ── CORS (comma-separated origins) ───────────────────
    CORS_ORIGINS: str = "http://localhost:5173,http://localhost:3000"
    CORS_ORIGIN_REGEX: str = ""

    # ── PostgreSQL ───────────────────────────────────────
    DATABASE_URL: str = _DEFAULT_DB_URL
    DATABASE_URL_SYNC: str = _DEFAULT_DB_URL_SYNC
    DB_READONLY_URL: str = _DEFAULT_DB_URL

    # ── Redis ────────────────────────────────────────────
    REDIS_URL: str = "redis://redis:6379/0"
    REDIS_PASSWORD: str = ""

    # ── Auth / JWT ───────────────────────────────────────
    SECRET_KEY: str = _DEFAULT_SECRET
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60  # 1 hour
    ALGORITHM: str = "HS256"

    # ── Email / Password Reset (optional SMTP) ───────────
    APP_BASE_URL: str = ""
    SMTP_HOST: str = ""
    SMTP_PORT: int = 587
    SMTP_USER: str = ""
    SMTP_PASSWORD: str = ""
    SMTP_FROM: str = ""

    # ── LLM Provider ─────────────────────────────────────
    LLM_PROVIDER: str = "auto"  # ollama | gemini | auto
    GEMINI_API_KEY: str = ""
    LLM_MODEL: str = "gemini-3.5-flash"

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

    @model_validator(mode="after")
    def _normalize_database_urls(self) -> Settings:
        """Ensure Postgres URLs use the right driver and derive sync/readonly URLs when omitted."""
        self.DATABASE_URL = _normalize_db_url(self.DATABASE_URL, "asyncpg")

        if (
            not self.DATABASE_URL_SYNC.strip() or self.DATABASE_URL_SYNC == _DEFAULT_DB_URL_SYNC
        ) and self.DATABASE_URL != _DEFAULT_DB_URL:
            self.DATABASE_URL_SYNC = _normalize_db_url(self.DATABASE_URL, "psycopg2")
        else:
            self.DATABASE_URL_SYNC = _normalize_db_url(self.DATABASE_URL_SYNC, "psycopg2")

        if (
            not self.DB_READONLY_URL.strip() or self.DB_READONLY_URL == _DEFAULT_DB_URL
        ) and self.DATABASE_URL != _DEFAULT_DB_URL:
            self.DB_READONLY_URL = self.DATABASE_URL
        else:
            self.DB_READONLY_URL = _normalize_db_url(self.DB_READONLY_URL, "asyncpg")

        if not self.APP_BASE_URL.strip():
            self.APP_BASE_URL = (
                os.getenv("RENDER_EXTERNAL_URL", "").strip().rstrip("/") or "http://localhost:5173"
            )

        return self

    @property
    def cors_origin_list(self) -> list[str]:
        """Parse comma-separated CORS_ORIGINS into a list (normalizing bare hostnames to https://)."""
        origins: list[str] = []
        for raw in self.CORS_ORIGINS.split(","):
            origin = raw.strip().rstrip("/")
            if not origin:
                continue
            if origin != "*" and "://" not in origin:
                origin = f"https://{origin}"
            origins.append(origin)
        return origins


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


def validate_production_settings() -> None:
    """
    Called at startup. Refuses to boot in production with insecure defaults or placeholders.
    Rejects keys shorter than 32 characters or containing placeholder words.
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
                "SECRET_KEY must be at least 32 characters long and cannot be a placeholder "
                "(rejected if shorter than 32 characters or contains 'generate', 'change', 'set_strong'). "
                "Generate a cryptographically secure key with: openssl rand -hex 32"
            )
            sys.exit(1)
