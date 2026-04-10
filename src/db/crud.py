"""
src/db/crud.py
───────────────
All database read/write operations in one place.

WHY SEPARATE CRUD LAYER:
  - Keeps business logic out of routes and scrapers
  - Easy to unit test without HTTP layer
  - Single place to optimize queries (add .limit(), .join(), etc.)
  - Swap DB engine without touching scrapers or API
"""

import logging
from datetime import datetime, timedelta
from typing import List, Optional, Dict
from sqlalchemy.orm import Session
from sqlalchemy import func, desc, and_

from src.db.models import Job, JobSkill, ScrapeRun

logger = logging.getLogger(__name__)


# ═══════════════════════════════════════════════════════════════
# JOB CRUD
# ═══════════════════════════════════════════════════════════════

def upsert_job(db: Session, job_data: dict) -> tuple[Job, bool]:
    """
    Insert job if not exists (by external_id).
    Returns (job, is_new).

    WHY UPSERT (not just INSERT):
        Scraping the same source twice shouldn't create duplicates.
        external_id = the source's own job ID (unique per board).
    """
    external_id = job_data.get("external_id")

    # Check if already exists
    if external_id:
        existing = db.query(Job).filter(Job.external_id == external_id).first()
        if existing:
            return existing, False

    job = Job(**{k: v for k, v in job_data.items() if hasattr(Job, k)})
    db.add(job)
    db.flush()  # get the ID without committing
    return job, True


def save_skills(db: Session, job_id: int, skill_details: Dict) -> int:
    """
    Save extracted skills for a job. Returns count saved.
    Deletes existing skills for this job first (idempotent).
    """
    db.query(JobSkill).filter(JobSkill.job_id == job_id).delete()

    saved = 0
    for skill_name, detail in skill_details.items():
        js = JobSkill(
            job_id=job_id,
            skill_name=skill_name,
            category=detail.get("category"),
            weight=detail.get("weight", 1.0),
        )
        db.add(js)
        saved += 1

    return saved


def get_unprocessed_jobs(db: Session, limit: int = 500) -> List[Job]:
    """Fetch jobs that haven't had NLP run yet."""
    return (db.query(Job)
              .filter(Job.is_processed == False)
              .limit(limit)
              .all())


def mark_job_processed(db: Session, job_id: int):
    db.query(Job).filter(Job.id == job_id).update({"is_processed": True})


def get_total_jobs(db: Session) -> int:
    return db.query(func.count(Job.id)).scalar()


def get_jobs(db: Session, limit: int = 50, offset: int = 0,
             source: Optional[str] = None,
             seniority: Optional[str] = None,
             remote_only: bool = False) -> List[Job]:
    q = db.query(Job)
    if source:
        q = q.filter(Job.source == source)
    if seniority:
        q = q.filter(Job.seniority == seniority)
    if remote_only:
        q = q.filter(Job.remote == True)
    return q.order_by(desc(Job.scraped_at)).offset(offset).limit(limit).all()


# ═══════════════════════════════════════════════════════════════
# ANALYTICS QUERIES
# ═══════════════════════════════════════════════════════════════

def get_top_skills(db: Session, limit: int = 30,
                   days_back: int = 30,
                   category: Optional[str] = None) -> List[dict]:
    """
    Top N skills by job count in last X days.
    Returns: [{"skill": "Python", "count": 450, "category": "Languages"}, ...]
    """
    cutoff = datetime.utcnow() - timedelta(days=days_back)

    q = (db.query(
            JobSkill.skill_name,
            JobSkill.category,
            func.count(JobSkill.job_id.distinct()).label("job_count")
         )
         .join(Job, Job.id == JobSkill.job_id)
         .filter(Job.scraped_at >= cutoff))

    if category:
        q = q.filter(JobSkill.category == category)

    rows = (q.group_by(JobSkill.skill_name, JobSkill.category)
             .order_by(desc("job_count"))
             .limit(limit)
             .all())

    total = get_total_jobs(db) or 1
    return [
        {
            "skill": r.skill_name,
            "category": r.category,
            "count": r.job_count,
            "pct": round(r.job_count / total * 100, 1),
        }
        for r in rows
    ]


def get_skill_trend(db: Session, skill_name: str, days_back: int = 60) -> List[dict]:
    """
    Daily count of jobs mentioning a skill over time.
    Used for the trend sparklines in the dashboard.
    """
    cutoff = datetime.utcnow() - timedelta(days=days_back)

    rows = (db.query(
                func.date(Job.scraped_at).label("date"),
                func.count(JobSkill.job_id.distinct()).label("count")
            )
            .join(JobSkill, JobSkill.job_id == Job.id)
            .filter(
                JobSkill.skill_name == skill_name,
                Job.scraped_at >= cutoff
            )
            .group_by(func.date(Job.scraped_at))
            .order_by("date")
            .all())

    return [{"date": str(r.date), "count": r.count} for r in rows]


def get_skills_by_seniority(db: Session) -> List[dict]:
    """
    Which skills appear most in senior vs mid vs junior roles?
    Returns data for a grouped bar chart.
    """
    rows = (db.query(
                Job.seniority,
                JobSkill.skill_name,
                func.count(JobSkill.id).label("count")
            )
            .join(JobSkill, JobSkill.job_id == Job.id)
            .filter(Job.seniority.isnot(None))
            .group_by(Job.seniority, JobSkill.skill_name)
            .order_by(desc("count"))
            .limit(200)
            .all())

    return [{"seniority": r.seniority, "skill": r.skill_name, "count": r.count}
            for r in rows]


def get_salary_by_skill(db: Session) -> List[dict]:
    """
    Average salary range for jobs that mention each skill.
    Only includes jobs with salary data.
    """
    rows = (db.query(
                JobSkill.skill_name,
                func.avg(Job.salary_min).label("avg_min"),
                func.avg(Job.salary_max).label("avg_max"),
                func.count(Job.id).label("sample_size")
            )
            .join(Job, Job.id == JobSkill.job_id)
            .filter(
                Job.salary_min.isnot(None),
                Job.salary_max.isnot(None)
            )
            .group_by(JobSkill.skill_name)
            .having(func.count(Job.id) >= 5)   # min sample size
            .order_by(desc("avg_max"))
            .limit(20)
            .all())

    return [
        {
            "skill": r.skill_name,
            "avg_min": round(r.avg_min or 0),
            "avg_max": round(r.avg_max or 0),
            "sample_size": r.sample_size,
        }
        for r in rows
    ]


def get_remote_vs_onsite_ratio(db: Session) -> dict:
    total = db.query(func.count(Job.id)).scalar() or 1
    remote = db.query(func.count(Job.id)).filter(Job.remote == True).scalar()
    return {
        "remote": remote,
        "onsite": total - remote,
        "remote_pct": round(remote / total * 100, 1)
    }


def get_top_companies(db: Session, limit: int = 10) -> List[dict]:
    rows = (db.query(Job.company, func.count(Job.id).label("count"))
             .filter(Job.company.isnot(None))
             .group_by(Job.company)
             .order_by(desc("count"))
             .limit(limit)
             .all())
    return [{"company": r.company, "count": r.count} for r in rows]


def get_summary_stats(db: Session) -> dict:
    total_jobs  = db.query(func.count(Job.id)).scalar()
    total_skills= db.query(func.count(JobSkill.id.distinct())).scalar()
    unique_skills=db.query(func.count(JobSkill.skill_name.distinct())).scalar()
    unique_cos  = db.query(func.count(Job.company.distinct())).scalar()

    last_scrape = (db.query(func.max(Job.scraped_at)).scalar())

    return {
        "total_jobs":     total_jobs or 0,
        "total_skills":   total_skills or 0,
        "unique_skills":  unique_skills or 0,
        "unique_companies": unique_cos or 0,
        "last_scraped":   str(last_scrape) if last_scrape else "Never",
    }


# ═══════════════════════════════════════════════════════════════
# SCRAPE RUN CRUD
# ═══════════════════════════════════════════════════════════════

def start_scrape_run(db: Session, source: str) -> ScrapeRun:
    run = ScrapeRun(source=source, started_at=datetime.utcnow())
    db.add(run)
    db.flush()
    return run


def finish_scrape_run(db: Session, run_id: int, jobs_found: int,
                      jobs_new: int, success: bool, error: str = None):
    db.query(ScrapeRun).filter(ScrapeRun.id == run_id).update({
        "finished_at": datetime.utcnow(),
        "jobs_found":  jobs_found,
        "jobs_new":    jobs_new,
        "jobs_skipped":jobs_found - jobs_new,
        "success":     success,
        "error_message": error,
    })
