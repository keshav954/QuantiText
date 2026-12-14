"""
Weekly executive BI report generation job.

Generates a weekly business intelligence report for every active organization.
Designed to be run as a scheduled cron task.

Run manually:
    python -m app.jobs.weekly_report

Production schedule: every Monday at 05:00 UTC (configured in infra/crontab).
"""

from __future__ import annotations

import asyncio
import logging
import sys
import uuid
from datetime import UTC, datetime

from sqlalchemy import text

from app.core.database import AsyncSessionLocal, engine
from app.services.report_service import generate_report

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    stream=sys.stdout,
)
log = logging.getLogger(__name__)


async def run_weekly_reports() -> dict:
    """Generate weekly reports for all organizations."""
    start = datetime.now(UTC)
    log.info("Weekly report job started at %s", start.isoformat())

    async with engine.begin() as conn:
        res = await conn.execute(text("SELECT id::text, name FROM orgs ORDER BY created_at"))
        orgs = res.fetchall()

    generated = 0
    errors = 0
    title = f"Weekly Business Report — {start.strftime('%Y-%m-%d')}"

    for org_id_str, org_name in orgs:
        try:
            async with AsyncSessionLocal() as db:
                await generate_report(
                    db,
                    org_id=uuid.UUID(org_id_str),
                    user_id=None,
                    title=title,
                    report_type="weekly",
                )
            generated += 1
            log.info("Generated weekly report for org=%s (%s)", org_name, org_id_str[:8])
        except Exception:
            errors += 1
            log.exception("Failed to generate weekly report for org=%s", org_id_str[:8])

    log.info("Weekly report job finished: generated=%d, errors=%d", generated, errors)
    return {"orgs_total": len(orgs), "generated": generated, "errors": errors}


def main() -> None:
    asyncio.run(run_weekly_reports())


if __name__ == "__main__":
    main()
