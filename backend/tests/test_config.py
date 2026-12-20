"""
Tests for application Settings DB URL and CORS normalization.
"""

from app.core.config import Settings


def _clear_db_env(monkeypatch) -> None:
    for var in ("DATABASE_URL", "DATABASE_URL_SYNC", "DB_READONLY_URL", "CORS_ORIGINS"):
        monkeypatch.delenv(var, raising=False)


def test_postgres_scheme_normalized_and_derived(monkeypatch):
    """Render-style postgres:// DATABASE_URL should populate asyncpg, sync psycopg2, and readonly URLs."""
    _clear_db_env(monkeypatch)
    s = Settings(
        _env_file=None,
        DATABASE_URL="postgres://user:pass@dpg-123-a:5432/quantitext?sslmode=require",
        SECRET_KEY="a_very_long_production_random_token_1234567890",
    )
    assert s.DATABASE_URL == "postgresql+asyncpg://user:pass@dpg-123-a:5432/quantitext?ssl=require"
    assert (
        s.DATABASE_URL_SYNC
        == "postgresql+psycopg2://user:pass@dpg-123-a:5432/quantitext?sslmode=require"
    )
    assert (
        s.DB_READONLY_URL == "postgresql+asyncpg://user:pass@dpg-123-a:5432/quantitext?ssl=require"
    )


def test_explicit_urls_normalized_independently(monkeypatch):
    """Explicit DATABASE_URL_SYNC and DB_READONLY_URL should retain separate credentials."""
    _clear_db_env(monkeypatch)
    s = Settings(
        _env_file=None,
        DATABASE_URL="postgresql://app:pw1@db:5432/q",
        DATABASE_URL_SYNC="postgresql://app:pw1@db:5432/q",
        DB_READONLY_URL="postgresql://bi_readonly:pw2@db:5432/q",
        SECRET_KEY="a_very_long_production_random_token_1234567890",
    )
    assert s.DATABASE_URL == "postgresql+asyncpg://app:pw1@db:5432/q"
    assert s.DATABASE_URL_SYNC == "postgresql+psycopg2://app:pw1@db:5432/q"
    assert s.DB_READONLY_URL == "postgresql+asyncpg://bi_readonly:pw2@db:5432/q"


def test_cors_origin_list_normalizes_bare_host(monkeypatch):
    """Bare Render hostnames in CORS_ORIGINS should be normalized to https:// origins."""
    _clear_db_env(monkeypatch)
    s = Settings(
        _env_file=None,
        CORS_ORIGINS="quantitext-web.onrender.com/, http://localhost:5173",
        SECRET_KEY="a_very_long_production_random_token_1234567890",
    )
    assert s.cors_origin_list == [
        "https://quantitext-web.onrender.com",
        "http://localhost:5173",
    ]
