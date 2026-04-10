"""
scheduler.py — Background scheduler for automated scrape runs.

WHY APScheduler?
We want the pipeline to run automatically every 24h without a cron job
or external service. APScheduler runs inside the FastAPI process — no infra needed.

HOW IT INTEGRATES:
- The scheduler starts on FastAPI startup (lifespan event)
- It runs pipeline.run_all() on the configured interval
- Each run is tracked in MLflow and the ScrapeRun table
- The dashboard always shows fresh data without manual intervention

RECRUITER ANSWER:
"The scheduler is a background thread inside the API process using APScheduler.
It fires pipeline.run_all() every 24 hours. Each run is idempotent — running it
twice gives the same result because we upsert, not insert. MLflow logs every
run with full metrics so I can debug anomalies from the dashboard."
"""

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.interval import IntervalTrigger
from loguru import logger

from src.config import settings
from src.database import create_tables


_scheduler: BackgroundScheduler | None = None


def _run_pipeline():
    """Scheduled task — runs the full pipeline for all configured queries."""
    try:
        # Import here to avoid circular imports
        from src.pipeline import JobPipeline
        logger.info("Scheduled pipeline run starting...")
        pipeline = JobPipeline(use_mock=False)
        results = pipeline.run_all()
        total_new = sum(r.get("inserted", 0) for r in results)
        logger.info(f"Scheduled run complete: {total_new} new jobs across {len(results)} queries")
    except Exception as e:
        logger.error(f"Scheduled pipeline run failed: {e}")


def start_scheduler():
    """
    Start the background scheduler.
    Call this once at app startup.
    """
    global _scheduler

    create_tables()

    _scheduler = BackgroundScheduler(timezone="UTC")
    _scheduler.add_job(
        func=_run_pipeline,
        trigger=IntervalTrigger(hours=settings.SCRAPE_INTERVAL_HOURS),
        id="daily_scrape",
        name="Daily job scrape",
        replace_existing=True,
        max_instances=1,        # never run two pipeline instances simultaneously
        misfire_grace_time=3600  # if missed by <1hr, still run it
    )

    _scheduler.start()
    logger.info(f"Scheduler started — runs every {settings.SCRAPE_INTERVAL_HOURS}h")

    # Log next run time
    job = _scheduler.get_job("daily_scrape")
    if job and job.next_run_time:
        logger.info(f"Next scheduled run: {job.next_run_time}")


def stop_scheduler():
    """Graceful shutdown — call on app teardown."""
    global _scheduler
    if _scheduler and _scheduler.running:
        _scheduler.shutdown(wait=False)
        logger.info("Scheduler stopped")


def get_scheduler_status() -> dict:
    """Returns status dict for the /health endpoint."""
    if not _scheduler:
        return {"running": False, "next_run": None}

    job = _scheduler.get_job("daily_scrape")
    return {
        "running": _scheduler.running,
        "next_run": job.next_run_time.isoformat() if job and job.next_run_time else None,
        "interval_hours": settings.SCRAPE_INTERVAL_HOURS,
    }
