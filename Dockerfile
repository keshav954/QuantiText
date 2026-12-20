# Root Dockerfile for single-container PaaS hosts (Render, Railway, etc.) and `docker build .`
# Builds BOTH the React frontend (served at /) and the FastAPI backend (/api/v1, /health)
# plus ./data for optional SEED_ON_START=true seeding.
# Docker Compose continues using ./backend/Dockerfile and ./frontend/Dockerfile separately.

# ── Stage 1: Build React frontend static bundle ──────────────────────────────
FROM node:20-alpine AS frontend-builder

WORKDIR /frontend

COPY frontend/package.json frontend/package-lock.json* ./
RUN npm ci || npm install

COPY frontend/ .
RUN npm run build

# ── Stage 2: Build Python backend dependencies ───────────────────────────────
FROM python:3.11-slim AS builder

ARG INSTALL_DEV=false

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /install

RUN apt-get update && \
    apt-get install -y --no-install-recommends gcc libpq-dev && \
    rm -rf /var/lib/apt/lists/*

COPY backend/pyproject.toml ./
RUN pip install --no-cache-dir --upgrade pip && \
    if [ "$INSTALL_DEV" = "true" ]; then \
        pip install --no-cache-dir --prefix=/install ".[ml,llm,dev]"; \
    else \
        pip install --no-cache-dir --prefix=/install ".[ml,llm]"; \
    fi

# ── Stage 3: Production runtime ──────────────────────────────────────────────
FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PATH="/install/bin:$PATH" \
    PYTHONPATH="/install/lib/python3.11/site-packages"

WORKDIR /app

# Install runtime libraries (PostgreSQL client, OpenMP for LightGBM, curl for healthchecks)
RUN apt-get update && \
    apt-get install -y --no-install-recommends libpq5 libgomp1 curl && \
    rm -rf /var/lib/apt/lists/* && \
    useradd --create-home --shell /bin/bash appuser

# Copy installed Python packages from builder
COPY --from=builder /install /install

# Copy backend source code, dataset/seed scripts, and built frontend SPA
COPY --chown=appuser:appuser backend/ .
COPY --chown=appuser:appuser data/ ./data/
COPY --chown=appuser:appuser --from=frontend-builder /frontend/dist ./static/

# Ensure runtime writable directories exist and entrypoint is executable
RUN mkdir -p /app/data/uploads /app/data/reports /app/ml/saved_models && \
    chown -R appuser:appuser /app/data /app/ml/saved_models && \
    chmod +x /app/entrypoint.sh

USER appuser

EXPOSE 8000

ENTRYPOINT ["/bin/sh", "/app/entrypoint.sh"]
CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
