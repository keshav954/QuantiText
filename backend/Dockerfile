# ── Stage 1: Build dependencies ────────────────────────────────────────────────
FROM python:3.11-slim AS builder

ARG INSTALL_DEV=false

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /install

RUN apt-get update && \
    apt-get install -y --no-install-recommends gcc libpq-dev && \
    rm -rf /var/lib/apt/lists/*

COPY pyproject.toml ./
RUN pip install --no-cache-dir --upgrade pip && \
    if [ "$INSTALL_DEV" = "true" ]; then \
        pip install --no-cache-dir --prefix=/install ".[ml,llm,dev]"; \
    else \
        pip install --no-cache-dir --prefix=/install ".[ml,llm]"; \
    fi

# ── Stage 2: Production runtime ───────────────────────────────────────────────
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

# Copy installed packages from builder
COPY --from=builder /install /install

# Copy application source code with non-root ownership
COPY --chown=appuser:appuser . .

# Ensure runtime writable directories exist and entrypoint is executable
RUN mkdir -p /app/data/uploads /app/data/reports /app/ml/saved_models && \
    chown -R appuser:appuser /app/data /app/ml/saved_models && \
    chmod +x /app/entrypoint.sh

USER appuser

EXPOSE 8000

ENTRYPOINT ["/bin/sh", "/app/entrypoint.sh"]
CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
