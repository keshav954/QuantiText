"""
Tests for application Settings DB URL/CORS normalization and SPA static mounting.
"""

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import mount_spa_static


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


def test_mount_spa_static_serves_spa_without_hijacking_api(tmp_path):
    """SPA fallback should serve index.html for client routes while returning 404 for unknown API routes."""
    (tmp_path / "index.html").write_text("<html><body>QuantiText SPA</body></html>")
    assets = tmp_path / "assets"
    assets.mkdir()
    (assets / "app.js").write_text("console.log('ok');")

    test_app = FastAPI()

    @test_app.get("/health")
    def health():
        return {"status": "healthy"}

    mount_spa_static(test_app, tmp_path)
    client = TestClient(test_app)

    assert client.get("/health").json() == {"status": "healthy"}
    assert "QuantiText SPA" in client.get("/").text
    assert "QuantiText SPA" in client.get("/dashboard").text
    assert "console.log('ok')" in client.get("/assets/app.js").text
    assert client.get("/api/v1/does-not-exist").status_code == 404
