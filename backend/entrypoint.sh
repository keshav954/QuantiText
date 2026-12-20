#!/bin/sh
set -eu

# Run database migrations automatically unless disabled
if [ "${RUN_MIGRATIONS:-true}" = "true" ]; then
    echo "[entrypoint] Running Alembic migrations..."
    alembic upgrade head
fi

# Ensure bi_readonly role can log in when DB_READONLY_URL uses bi_readonly:<password>@
python - <<'PY'
from urllib.parse import urlparse
from sqlalchemy import create_engine, text
from app.core.config import settings

ro_url = settings.DB_READONLY_URL
sync_url = settings.DATABASE_URL_SYNC
if ro_url and sync_url:
    parsed = urlparse(ro_url.replace("+asyncpg", "").replace("+psycopg2", ""))
    if parsed.username == "bi_readonly" and parsed.password:
        try:
            engine = create_engine(sync_url)
            with engine.begin() as conn:
                conn.execute(
                    text("ALTER ROLE bi_readonly WITH LOGIN PASSWORD :pwd"),
                    {"pwd": parsed.password},
                )
            engine.dispose()
            print("[entrypoint] Configured bi_readonly login credentials.")
        except Exception as exc:
            print(f"[entrypoint] Skipping bi_readonly role setup (using default read-only session): {exc}")
PY

# Optional one-time demo seed on empty database
if [ "${SEED_ON_START:-false}" = "true" ] && [ -f /app/data/seed.py ]; then
    python - <<'PY'
import subprocess
from sqlalchemy import create_engine, text
from app.core.config import settings

sync_url = settings.DATABASE_URL_SYNC
if sync_url:
    engine = create_engine(sync_url)
    with engine.connect() as conn:
        count = conn.execute(text("SELECT COUNT(*) FROM orgs")).scalar() or 0
    engine.dispose()
    if count == 0:
        print("[entrypoint] Database empty and SEED_ON_START=true — seeding demo data...")
        subprocess.run(["python", "-m", "data.seed", "--synthetic"], check=True)
PY
fi

exec "$@"
