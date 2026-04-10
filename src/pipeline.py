"""
pipeline.py — Orchestrates the full ETL: Scrape → Extract → Store → Track.

PIPELINE STAGES:
1. EXTRACT  — Scrape raw job postings from sources
2. TRANSFORM — Run NLP skill extraction on each job description
3. LOAD     — Persist jobs + skills to database (upsert, not insert)
4. TRACK    — Log run metadata to MLflow

WHY MLflow HERE?
MLflow is usually used for model training runs, but it's equally valuable
for tracking data pipeline runs: how many jobs scraped, skill distribution,
data quality metrics. This shows production-level thinking to interviewers.

UPSERT STRATEGY:
We never hard-delete. If a job was scraped before, we UPDATE it (description may change).
If it's new, we INSERT. This keeps historical skill trend data intact.
"""

from datetime import datetime
from typing import Optional

import mlflow
from loguru import logger
from sqlalchemy.orm import Session

from src.config import settings
from src.database import Job, Skill, JobSkill, ScrapeRun, get_db
from src.scraper import JobScraper, RawJob
from src.skill_extractor import SkillExtractor, ExtractedSkill


# ── Skill Registry ─────────────────────────────────────────────────────────────

class SkillRegistry:
    """
    In-memory cache of skill name → skill_id.

    WHY:
    Without this, every skill extraction would need a DB lookup per skill per job.
    For 1000 jobs × 20 skills = 20,000 queries vs 50 (one per unique skill).
    This is a common production optimization called a 'lookup cache'.
    """

    def __init__(self, db: Session):
        self._cache: dict[str, int] = {}
        self._db = db
        self._load_existing()

    def _load_existing(self):
        """Pre-load all known skills into memory."""
        existing = self._db.query(Skill).all()
        for skill in existing:
            self._cache[skill.name.lower()] = skill.id
        logger.debug(f"SkillRegistry: loaded {len(self._cache)} existing skills")

    def get_or_create(self, name: str, category: str) -> int:
        """
        Return skill ID, creating the skill if it doesn't exist.
        Uses cache to avoid redundant DB writes.
        """
        key = name.lower()
        if key in self._cache:
            return self._cache[key]

        # Not in cache — create it
        skill = Skill(name=key, category=category)
        self._db.add(skill)
        self._db.flush()  # flush to get the auto-generated ID without committing
        self._cache[key] = skill.id
        return skill.id


# ── Job Loader ─────────────────────────────────────────────────────────────────

class JobLoader:
    """Handles upsert logic for jobs and their associated skills."""

    def __init__(self, db: Session, skill_registry: SkillRegistry):
        self._db = db
        self._registry = skill_registry

    def upsert_job(self, raw: RawJob, skills: list[ExtractedSkill]) -> tuple[str, int]:
        """
        Insert or update a job + its skills.
        Returns ('inserted'|'updated', job_id).

        UPSERT LOGIC:
        - If external_id exists → update description, title, salary fields
        - If new → insert fresh record
        This ensures our skill data reflects the latest job version.
        """
        existing = self._db.query(Job).filter(
            Job.external_id == raw.external_id
        ).first()

        if existing:
            # Update mutable fields
            existing.title       = raw.title
            existing.description = raw.description
            existing.salary_min  = raw.salary_min
            existing.salary_max  = raw.salary_max
            existing.date_scraped = datetime.utcnow()
            job_id = existing.id
            action = "updated"
        else:
            # Insert new job
            job = Job(
                external_id     = raw.external_id,
                title           = raw.title,
                company         = raw.company,
                location        = raw.location,
                job_type        = raw.job_type,
                description     = raw.description,
                url             = raw.url,
                source          = raw.source,
                is_remote       = int(raw.is_remote),
                salary_min      = raw.salary_min,
                salary_max      = raw.salary_max,
                salary_currency = raw.salary_currency,
                date_posted     = raw.date_posted,
                date_scraped    = datetime.utcnow(),
            )
            self._db.add(job)
            self._db.flush()
            job_id = job.id
            action = "inserted"

        # Upsert skills
        self._upsert_skills(job_id, skills)
        return action, job_id

    def _upsert_skills(self, job_id: int, skills: list[ExtractedSkill]):
        """Link skills to this job. Skip duplicates."""
        for skill in skills:
            skill_id = self._registry.get_or_create(skill.canonical_name, skill.category)

            # Check if this job-skill link already exists
            exists = self._db.query(JobSkill).filter(
                JobSkill.job_id  == job_id,
                JobSkill.skill_id == skill_id
            ).first()

            if not exists:
                self._db.add(JobSkill(
                    job_id     = job_id,
                    skill_id   = skill_id,
                    context    = skill.context[:500] if skill.context else None,
                    confidence = skill.confidence,
                ))


# ── Main Pipeline ──────────────────────────────────────────────────────────────

class JobPipeline:
    """
    Full ETL pipeline: scrape → extract skills → store → track metrics.

    DESIGN PRINCIPLES:
    1. Idempotent: running the pipeline twice gives the same result
    2. Observable: every run is logged to MLflow for debugging
    3. Fault-tolerant: one failed job doesn't stop the whole batch
    """

    def __init__(self, use_mock: bool = False, use_ner: bool = False):
        self.scraper   = JobScraper(use_mock=use_mock)
        self.extractor = SkillExtractor(use_ner=use_ner)

        # Configure MLflow
        mlflow.set_tracking_uri(settings.MLFLOW_TRACKING_URI)
        mlflow.set_experiment(settings.MLFLOW_EXPERIMENT_NAME)

    def run(self, query: str, location: str) -> dict:
        """
        Run the full pipeline for one (query, location) pair.
        Returns a metrics dict summarizing what happened.
        """
        logger.info(f"Pipeline starting: '{query}' / '{location}'")
        run_start = datetime.utcnow()
        metrics = {
            "query": query, "location": location,
            "scraped": 0, "inserted": 0, "updated": 0,
            "skills_extracted": 0, "errors": 0,
            "status": "running"
        }

        with mlflow.start_run(run_name=f"{query}_{location}_{run_start.strftime('%Y%m%d_%H%M')}"):
            mlflow.log_params({
                "query": query, "location": location,
                "use_ner": self.extractor.ner is not None,
            })

            with get_db() as db:
                # Log this run to DB
                run_record = ScrapeRun(
                    started_at=run_start, query=query, location=location
                )
                db.add(run_record)
                db.flush()

                skill_registry = SkillRegistry(db)
                loader = JobLoader(db, skill_registry)

                # ── Stage 1: Scrape ──────────────────────────────────
                raw_jobs = self.scraper.scrape_all(query, location)
                metrics["scraped"] = len(raw_jobs)

                # ── Stage 2 & 3: Extract + Store ────────────────────
                for raw in raw_jobs:
                    try:
                        skills = self.extractor.extract(raw.description or raw.title)
                        action, _ = loader.upsert_job(raw, skills)

                        metrics["skills_extracted"] += len(skills)
                        if action == "inserted":
                            metrics["inserted"] += 1
                        else:
                            metrics["updated"] += 1

                    except Exception as e:
                        logger.error(f"Failed to process job {raw.external_id}: {e}")
                        metrics["errors"] += 1

                # Finalize run record
                run_record.finished_at = datetime.utcnow()
                run_record.jobs_found   = metrics["scraped"]
                run_record.jobs_new     = metrics["inserted"]
                run_record.jobs_updated = metrics["updated"]
                run_record.status       = "success"

            # ── Stage 4: Track metrics ───────────────────────────────
            metrics["status"] = "success"
            mlflow.log_metrics({
                "jobs_scraped":          metrics["scraped"],
                "jobs_inserted":         metrics["inserted"],
                "jobs_updated":          metrics["updated"],
                "skills_extracted_total":metrics["skills_extracted"],
                "errors":                metrics["errors"],
                "avg_skills_per_job": (
                    metrics["skills_extracted"] / max(metrics["scraped"], 1)
                ),
            })

        logger.info(f"Pipeline done: {metrics}")
        return metrics

    def run_all(self) -> list[dict]:
        """
        Run pipeline for all configured (query, location) combinations.
        Each pair is a separate MLflow run for granular tracking.
        """
        all_metrics = []
        for query in settings.queries_list:
            for location in settings.locations_list:
                try:
                    m = self.run(query, location)
                    all_metrics.append(m)
                except Exception as e:
                    logger.error(f"Pipeline failed for {query}/{location}: {e}")
                    all_metrics.append({
                        "query": query, "location": location,
                        "status": "failed", "error": str(e)
                    })
        return all_metrics
