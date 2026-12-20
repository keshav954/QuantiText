"""
FastAPI application factory.

Creates the app, registers routers, middleware, and lifespan events.
This is the single entry point — uvicorn loads `app.main:app`.
"""

from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.core.config import settings, validate_production_settings
from app.core.exceptions import register_exception_handlers


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """
    Startup / shutdown lifecycle.
    - Startup: validate settings, verify DB and Redis connections.
    - Shutdown: dispose engine pools.
    """
    # ── Pre-flight checks ────────────────────────────────
    validate_production_settings()

    # ── Startup ──────────────────────────────────────────
    from app.core.database import engine, readonly_engine
    from app.core.redis import redis_pool

    # Verify database connectivity
    async with engine.begin() as conn:
        await conn.execute(__import__("sqlalchemy").text("SELECT 1"))

    # Verify Redis connectivity
    await redis_pool.ping()

    yield

    # ── Shutdown ─────────────────────────────────────────
    await engine.dispose()
    await readonly_engine.dispose()
    await redis_pool.aclose()


def create_app() -> FastAPI:
    """Build and configure the FastAPI application."""

    app = FastAPI(
        title=settings.APP_NAME,
        version="0.1.0",
        description="AI-powered Business Intelligence and Decision Support System",
        docs_url="/docs" if settings.DEBUG else None,
        redoc_url="/redoc" if settings.DEBUG else None,
        lifespan=lifespan,
    )

    # ── CORS ─────────────────────────────────────────────
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_origin_regex=settings.CORS_ORIGIN_REGEX or None,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # ── Exception handlers ───────────────────────────────
    register_exception_handlers(app)

    # ── Routers ──────────────────────────────────────────
    from app.api.admin import router as admin_router
    from app.api.anomaly import router as anomaly_router
    from app.api.auth import router as auth_router
    from app.api.copilot import router as copilot_router
    from app.api.forecast import router as forecast_router
    from app.api.health import router as health_router
    from app.api.inventory import router as inventory_router
    from app.api.kpi import router as kpi_router
    from app.api.report import router as report_router

    # Health is mounted at root (no prefix) for load balancer compatibility
    app.include_router(health_router)

    # API routers under versioned prefix
    app.include_router(auth_router, prefix=settings.API_PREFIX)
    app.include_router(kpi_router, prefix=settings.API_PREFIX)
    app.include_router(forecast_router, prefix=settings.API_PREFIX)
    app.include_router(inventory_router, prefix=settings.API_PREFIX)
    app.include_router(anomaly_router, prefix=settings.API_PREFIX)
    app.include_router(copilot_router, prefix=settings.API_PREFIX)
    app.include_router(report_router, prefix=settings.API_PREFIX)
    app.include_router(admin_router, prefix=settings.API_PREFIX)

    # ── Optional Single-Container SPA Static Serving (Render/PaaS) ──
    static_dir = Path(__file__).resolve().parent.parent / "static"
    mount_spa_static(app, static_dir)

    return app


def mount_spa_static(app: FastAPI, static_dir: Path) -> None:
    """Serve built frontend SPA from static_dir when bundled (single-container builds only)."""
    index_file = static_dir / "index.html"
    if not index_file.is_file():
        return

    assets_dir = static_dir / "assets"
    if assets_dir.is_dir():
        app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="frontend-assets")

    api_prefix_stripped = settings.API_PREFIX.lstrip("/")

    @app.get("/{full_path:path}", include_in_schema=False)
    async def serve_spa(full_path: str) -> FileResponse:
        if full_path.startswith(f"{api_prefix_stripped}/") or full_path == api_prefix_stripped:
            raise HTTPException(status_code=404, detail="Not Found")

        candidate = (static_dir / full_path).resolve()
        if full_path and candidate.is_file() and static_dir.resolve() in candidate.parents:
            return FileResponse(candidate)

        return FileResponse(index_file)


# The app instance uvicorn loads
app = create_app()
