#!/usr/bin/env bash
# Beginner-friendly production deployment script for QuantiText.
# Usage:
#   ./deploy.sh              # Build, start, migrate, and verify
#   ./deploy.sh --seed       # Also seed synthetic demo data if DB is empty
#   ./deploy.sh --domain bi.example.com  # Set CORS_ORIGINS in .env on first setup

set -euo pipefail

SEED=false
DOMAIN=""

while [[ $# -gt 0 ]]; do
  case "$1" in
    --seed)
      SEED=true
      shift
      ;;
    --domain)
      DOMAIN="${2:-}"
      shift 2
      ;;
    *)
      echo "Unknown option: $1"
      echo "Usage: ./deploy.sh [--seed] [--domain your-domain.com]"
      exit 1
      ;;
  esac
done

if ! command -v docker >/dev/null 2>&1; then
  echo "ERROR: Docker is not installed. Please install Docker first (see infra/DEPLOY.md)."
  exit 1
fi

if ! docker compose version >/dev/null 2>&1; then
  echo "ERROR: Docker Compose v2 is required ('docker compose')."
  exit 1
fi

# 1. Generate .env from template if missing
if [ ! -f .env ]; then
  echo "[deploy] Creating .env from .env.production.example with secure random credentials..."
  cp .env.production.example .env

  gen_hex() {
    if command -v openssl >/dev/null 2>&1; then
      openssl rand -hex "$1"
    else
      python3 -c "import secrets; print(secrets.token_hex($1))"
    fi
  }

  SECRET_KEY_VAL="$(gen_hex 32)"
  PG_PASS_VAL="$(gen_hex 16)"
  RO_PASS_VAL="$(gen_hex 16)"
  REDIS_PASS_VAL="$(gen_hex 16)"

  python3 - "$SECRET_KEY_VAL" "$PG_PASS_VAL" "$RO_PASS_VAL" "$REDIS_PASS_VAL" "$DOMAIN" <<'PY'
import sys
from pathlib import Path

secret_key, pg_pass, ro_pass, redis_pass, domain = sys.argv[1:6]
env_path = Path(".env")
text = env_path.read_text(encoding="utf-8")
text = text.replace("generate_with_openssl_rand_hex_32", secret_key)
text = text.replace("set_strong_production_postgres_password", pg_pass)
text = text.replace("bi_readonly_secure_password", ro_pass)
text = text.replace("set_strong_production_redis_password", redis_pass)
if domain:
    text = text.replace("https://your-domain.com", f"https://{domain},http://{domain}")
else:
    text = text.replace("https://your-domain.com", "http://localhost")
env_path.write_text(text, encoding="utf-8")
PY
  echo "[deploy] Generated .env. Add your GEMINI_API_KEY in .env anytime (optional — offline fallback works too)."
fi

# 2. Ensure writable data directories for non-root container user (UID 1000)
mkdir -p data/uploads data/reports
chmod -R 777 data/uploads data/reports 2>/dev/null || true

# 3. Build and start production stack
echo "[deploy] Building and starting production containers..."
docker compose -f docker-compose.prod.yml up --build -d

# 4. Wait for backend health
echo "[deploy] Waiting for QuantiText to become healthy..."
for i in $(seq 1 30); do
  if curl -fsS http://localhost/health >/dev/null 2>&1; then
    echo "[deploy] Health check passed!"
    break
  fi
  if [ "$i" -eq 30 ]; then
    echo "[deploy] ERROR: Health check timed out. Check logs with:"
    echo "  docker compose -f docker-compose.prod.yml logs backend --tail 50"
    exit 1
  fi
  sleep 2
done

# 5. Optional demo seed
if [ "$SEED" = "true" ]; then
  echo "[deploy] Seeding demo dataset..."
  docker compose -f docker-compose.prod.yml exec -T backend python -m data.seed --synthetic
  docker compose -f docker-compose.prod.yml exec -T backend python -m data.enrich_demo_data
fi

echo ""
echo "============================================================"
echo "QuantiText is deployed and running!"
echo "  URL:          http://localhost  (or http://<your-server-ip>)"
echo "  Health:       http://localhost/health"
echo "  Default user: admin@demo.local / admin123 (if seeded)"
echo "============================================================"
