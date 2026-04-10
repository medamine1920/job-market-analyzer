"""
src/db/models.py
─────────────────
SQLAlchemy ORM models. Three tables:

  jobs        ← raw job postings
  skills      ← skill occurrences (job_id → skill_name)
  scrape_runs ← audit log of each scraping run

WHY SQLALCHEMY:
  - Works with SQLite (dev, zero setup) and PostgreSQL (prod)
  - Change DATABASE_URL in .env to switch — zero code changes
  - ORM means no raw SQL = fewer injection risks, easier refactoring
  - Auto-generates schema via create_all()
"""

from datetime import datetime
from sqlalchemy import (
    Column, Integer, String, Float, DateTime,
    Text, Boolean, ForeignKey, Index, JSON
)
from sqlalchemy.orm import relationship, declarative_base

Base = declarative_base()


class Job(Base):
    """
    One row per job posting scraped.
    Stores both raw text and extracted metadata.
    """
    __tablename__ = "jobs"

    id              = Column(Integer, primary_key=True, autoincrement=True)

    # ── Identifiers ──────────────────────────────────────────
    external_id     = Column(String(256), unique=True, nullable=True)   # source's own ID
    source          = Column(String(64), nullable=False)                 # 'remotive', 'indeed', etc.
    url             = Column(String(1024), nullable=True)

    # ── Core Fields ──────────────────────────────────────────
    title           = Column(String(512), nullable=False)
    company         = Column(String(256), nullable=True)
    location        = Column(String(256), nullable=True)
    remote          = Column(Boolean, default=False)
    description     = Column(Text, nullable=True)                        # raw HTML stripped
    description_raw = Column(Text, nullable=True)                        # original HTML

    # ── Salary ───────────────────────────────────────────────
    salary_raw      = Column(String(256), nullable=True)                 # "120k-180k USD"
    salary_min      = Column(Float, nullable=True)                       # parsed: 120000
    salary_max      = Column(Float, nullable=True)                       # parsed: 180000
    salary_currency = Column(String(8), nullable=True)                   # "USD"

    # ── Classification ───────────────────────────────────────
    category        = Column(String(128), nullable=True)                 # "Machine Learning"
    seniority       = Column(String(64), nullable=True)                  # "senior", "mid", "junior"
    job_type        = Column(String(64), nullable=True)                  # "full-time", "contract"

    # ── Meta ─────────────────────────────────────────────────
    posted_at       = Column(DateTime, nullable=True)
    scraped_at      = Column(DateTime, default=datetime.utcnow, nullable=False)
    is_processed    = Column(Boolean, default=False)                     # NLP done?

    # ── Relationships ─────────────────────────────────────────
    job_skills = relationship("JobSkill", back_populates="job", cascade="all, delete-orphan")

    # ── Indexes ──────────────────────────────────────────────
    __table_args__ = (
        Index("ix_jobs_source", "source"),
        Index("ix_jobs_posted_at", "posted_at"),
        Index("ix_jobs_seniority", "seniority"),
        Index("ix_jobs_remote", "remote"),
    )

    def __repr__(self):
        return f"<Job id={self.id} title='{self.title[:40]}' source={self.source}>"


class JobSkill(Base):
    """
    Many-to-many: each row = one skill found in one job.
    Normalized so we can query:
      - "how many jobs require Python?"  (GROUP BY skill_name)
      - "what skills does job X require?" (WHERE job_id = X)
    """
    __tablename__ = "job_skills"

    id           = Column(Integer, primary_key=True, autoincrement=True)
    job_id       = Column(Integer, ForeignKey("jobs.id", ondelete="CASCADE"), nullable=False)
    skill_name   = Column(String(128), nullable=False)
    category     = Column(String(64), nullable=True)
    weight       = Column(Float, default=1.0)
    scraped_at   = Column(DateTime, default=datetime.utcnow)            # when was this extracted

    job = relationship("Job", back_populates="job_skills")

    __table_args__ = (
        Index("ix_job_skills_skill", "skill_name"),
        Index("ix_job_skills_category", "category"),
        Index("ix_job_skills_job_id", "job_id"),
    )

    def __repr__(self):
        return f"<JobSkill job_id={self.job_id} skill='{self.skill_name}'>"


class ScrapeRun(Base):
    """
    Audit log for each scraping run.
    Lets you track: when did we last scrape? how many jobs did we get?
    This is the foundation for a data freshness indicator in the dashboard.
    """
    __tablename__ = "scrape_runs"

    id            = Column(Integer, primary_key=True, autoincrement=True)
    source        = Column(String(64), nullable=False)
    started_at    = Column(DateTime, default=datetime.utcnow)
    finished_at   = Column(DateTime, nullable=True)
    jobs_found    = Column(Integer, default=0)
    jobs_new      = Column(Integer, default=0)
    jobs_skipped  = Column(Integer, default=0)
    success       = Column(Boolean, default=False)
    error_message = Column(Text, nullable=True)

    def duration_seconds(self) -> float:
        if self.finished_at and self.started_at:
            return (self.finished_at - self.started_at).total_seconds()
        return 0.0

    def __repr__(self):
        return (f"<ScrapeRun id={self.id} source={self.source} "
                f"jobs_new={self.jobs_new} success={self.success}>")
