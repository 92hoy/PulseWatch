"""APScheduler background runner for periodic async target checks."""

import logging

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from sqlalchemy import select

from app.core.config import settings
from app.db.session import SessionLocal
from app.models.models import Target, utc_now
from app.services.checker import default_checker
from app.services.metrics import ensure_utc

logger = logging.getLogger(__name__)

_scheduler: AsyncIOScheduler | None = None


async def run_due_checks() -> int:
    """Check active targets whose interval has elapsed since last_checked_at."""
    now = utc_now()
    db = SessionLocal()
    try:
        active_targets = list(
            db.scalars(select(Target).where(Target.is_active.is_(True))).all()
        )
        due_targets = []
        for target in active_targets:
            last_checked = ensure_utc(target.last_checked_at)
            if last_checked is None or (now - last_checked).total_seconds() >= target.interval_seconds:
                due_targets.append(target)

        if not due_targets:
            return 0

        results = await default_checker.check_all_targets(db, due_targets)
        return len(results)
    except Exception as exc:
        logger.exception("Scheduled health check cycle failed: %s", exc)
        return 0
    finally:
        db.close()


def start_scheduler() -> AsyncIOScheduler | None:
    """Start the AsyncIOScheduler if enabled by settings."""
    global _scheduler
    if not settings.ENABLE_SCHEDULER:
        return None
    if _scheduler is not None and _scheduler.running:
        return _scheduler

    scheduler = AsyncIOScheduler(timezone="UTC")
    scheduler.add_job(
        run_due_checks,
        trigger="interval",
        seconds=max(10, settings.SCHEDULER_INTERVAL_SECONDS),
        id="pulsewatch_health_checks",
        replace_existing=True,
        max_instances=1,
        coalesce=True,
    )
    scheduler.start()
    _scheduler = scheduler
    logger.info("APScheduler started (interval=%ss)", settings.SCHEDULER_INTERVAL_SECONDS)
    return scheduler


def stop_scheduler() -> None:
    """Gracefully shut down the background scheduler."""
    global _scheduler
    if _scheduler is not None:
        if _scheduler.running:
            _scheduler.shutdown(wait=False)
        _scheduler = None
        logger.info("APScheduler stopped")
