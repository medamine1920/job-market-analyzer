"""
src/scraper/run.py
───────────────────
Orchestrates the full scrape → extract → store pipeline.
Run this directly or via GitHub Actions cron.

Usage:
    python -m src.scraper.run --limit 200
    python -m src.scraper.run --source mock --limit 500
    python -m src.scraper.run --source remotive --limit 100
"""

import argparse
import logging
import sys
from datetime import datetime

from src.db.session import get_db
from src.db.crud import (
    upsert_job, save_skills, mark_job_processed,
    get_unprocessed_jobs, start_scrape_run, finish_scrape_run
)
from src.db.init_db import init_db
from src.nlp.extractor import SkillExtractor

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-8s  %(name)s — %(message)s",
    datefmt="%H:%M:%S"
)
logger = logging.getLogger("scraper.run")


def run_pipeline(source: str = "all", limit: int = 200):
    """
    Full pipeline:
      1. Scrape jobs from source
      2. Upsert into DB
      3. Run NLP on unprocessed jobs
      4. Save extracted skills
      5. Log run metadata
    """
    # ── Ensure DB exists ──────────────────────────────────────
    init_db()

    extractor = SkillExtractor()
    logger.info(f"Starting pipeline — source={source}, limit={limit}")

    # ═══════════════════════════════════════════════════════════
    # STEP 1: Scrape
    # ═══════════════════════════════════════════════════════════
    raw_jobs = []

    if source in ("remotive", "all"):
        logger.info("Fetching from Remotive API...")
        try:
            from src.scraper.remotive import fetch_all_remotive
            jobs = fetch_all_remotive(limit_per_category=limit)
            raw_jobs.extend(jobs)
            logger.info(f"  ✓ Remotive: {len(jobs)} jobs")
        except Exception as e:
            logger.warning(f"  ✗ Remotive failed: {e}. Falling back to mock data.")
            source = "mock"

    if source in ("mock", "all") or (source == "all" and len(raw_jobs) < 50):
        logger.info(f"Generating mock data (limit={limit})...")
        from src.scraper.mock_data import generate_mock_jobs
        mock = generate_mock_jobs(limit)
        raw_jobs.extend(mock)
        logger.info(f"  ✓ Mock: {len(mock)} jobs")

    logger.info(f"Total jobs to process: {len(raw_jobs)}")

    # ═══════════════════════════════════════════════════════════
    # STEP 2: Store jobs in DB
    # ═══════════════════════════════════════════════════════════
    jobs_new = 0
    with get_db() as db:
        run = start_scrape_run(db, source)
        run_id = run.id

        for job_data in raw_jobs:
            try:
                job, is_new = upsert_job(db, job_data)
                if is_new:
                    jobs_new += 1
            except Exception as e:
                logger.warning(f"Failed to insert job: {e}")

        finish_scrape_run(db, run_id,
                          jobs_found=len(raw_jobs),
                          jobs_new=jobs_new,
                          success=True)

    logger.info(f"DB: {jobs_new} new jobs inserted, {len(raw_jobs)-jobs_new} skipped (duplicates)")

    # ═══════════════════════════════════════════════════════════
    # STEP 3: NLP — extract skills from unprocessed jobs
    # ═══════════════════════════════════════════════════════════
    logger.info("Running NLP skill extraction...")

    processed = 0
    total_skills_found = 0

    with get_db() as db:
        unprocessed = get_unprocessed_jobs(db, limit=1000)
        logger.info(f"  Jobs to process: {len(unprocessed)}")

        for job in unprocessed:
            try:
                text = job.description or job.title
                result = extractor.extract(text)

                if result.skills:
                    save_skills(db, job.id, result.skill_details)
                    total_skills_found += len(result.skills)

                mark_job_processed(db, job.id)
                processed += 1

                if processed % 50 == 0:
                    logger.info(f"  Processed {processed}/{len(unprocessed)} jobs...")

            except Exception as e:
                logger.warning(f"NLP failed for job {job.id}: {e}")

    logger.info(f"✓ NLP complete: {processed} jobs, {total_skills_found} skill occurrences")

    # ═══════════════════════════════════════════════════════════
    # STEP 4: Print summary
    # ═══════════════════════════════════════════════════════════
    with get_db() as db:
        from src.db.crud import get_top_skills, get_summary_stats
        stats = get_summary_stats(db)
        top = get_top_skills(db, limit=10)

    print("\n" + "="*55)
    print("  JOB MARKET ANALYZER — RUN COMPLETE")
    print("="*55)
    print(f"  Total jobs in DB:   {stats['total_jobs']}")
    print(f"  Unique companies:   {stats['unique_companies']}")
    print(f"  Unique skills seen: {stats['unique_skills']}")
    print(f"  Last scraped:       {stats['last_scraped']}")
    print("\n  TOP 10 SKILLS:")
    for i, s in enumerate(top, 1):
        bar = "█" * int(s["pct"] / 3)
        print(f"  {i:2}. {s['skill']:<20} {bar} {s['pct']}%  ({s['count']} jobs)")
    print("="*55)
    print("\n  Next: uvicorn api.main:app --reload")
    print("        streamlit run app/dashboard.py\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Job Market Analyzer Pipeline")
    parser.add_argument("--source",  default="all",
                        choices=["all", "remotive", "mock"],
                        help="Data source to use")
    parser.add_argument("--limit",   type=int, default=200,
                        help="Max jobs per source")
    args = parser.parse_args()

    run_pipeline(source=args.source, limit=args.limit)
