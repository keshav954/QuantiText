"""
Daily recommendation outcome evaluation job.

Compares actual sales against the forecast baseline after lead time has elapsed,
logging the variance into both recommendation_outcomes table and recommendation metadata.

Run manually:
    python -m app.jobs.evaluate_outcomes

Production schedule: daily at 04:00 UTC (configured in infra/crontab).
"""

from __future__ import annotations

import asyncio
import logging
import sys
from datetime import UTC, datetime

from app.core.database import AsyncSessionLocal
from app.services.closed_loop_service import evaluate_recommendation_outcomes

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    stream=sys.stdout,
)
log = logging.getLogger(__name__)


async def run_outcome_evaluation() -> dict:
    """Evaluate all approved recommendations whose lead-time evaluation window has elapsed."""
    start = datetime.now(UTC)
    log.info("Outcome evaluation job started at %s", start.isoformat())

    async with AsyncSessionLocal() as db:
        results = await evaluate_recommendation_outcomes(db, force=False)

    evaluated = sum(1 for r in results if r["outcome"].get("status") == "evaluated")
    insufficient = sum(1 for r in results if r["outcome"].get("status") == "insufficient_data")

    log.info(
        "Outcome evaluation completed: total=%d, evaluated=%d, insufficient_data=%d",
        len(results),
        evaluated,
        insufficient,
    )
    return {
        "total": len(results),
        "evaluated": evaluated,
        "insufficient_data": insufficient,
        "items": results,
    }


def main() -> None:
    asyncio.run(run_outcome_evaluation())


if __name__ == "__main__":
    main()
