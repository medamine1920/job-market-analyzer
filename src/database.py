"""
database.py — SQLAlchemy models and database engine setup.

WHY SQLAlchemy ORM?
- Abstracts raw SQL so we can swap SQLite (dev) → PostgreSQL (prod)
  by changing one line in .env — zero code changes.
- Type-safe models catch schema errors at write time, not runtime.
- Built-in connection pooling handles concurrent API requests.
"""
from datetime import datetime
from sqlalchemy import (
    create_engine, Column, Integer, String, Float,
    DateTime, Text, ForeignKey, UniqueConstraint, Index
)
from sqlalchemy.orm import declarative_base, relationship, sessionmaker, Session
from contextlib import contextmanager
from loguru import logger

from src.config import settings

# ── Engine ────────────────────────────────────────────────────────────────────
# connect_args only needed for SQLite (thread safety)
connect_args = {"check_same_thread": False} if "sqlite" in settings.DATABASE_URL else {}

engine = create_engine(
    settings.DATABASE_URL,
    connect_args=connect_args,
    echo=False,        # set True to log all SQL — useful for debugging
    pool_pre_ping=True # test connection before use — prevents stale connections
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


# ── Models ────────────────────────────────────────────────────────────────────

class Job(Base):
    """
    Core job posting. One row per unique job.
    WHY: Central entity everything else references.
    """
    __tablename__ = "jobs"

    id              = Column(Integer, primary_key=True, index=True)
    external_id     = Column(String(255), unique=True, nullable=False)   # platform's own ID
    title           = Column(String(255), nullable=False)
    company         = Column(String(255), nullable=False)
    location        = Column(String(255))
    job_type        = Column(String(50))       # full-time, part-time, contract
    experience_level= Column(String(50))       # entry, mid, senior
    salary_min      = Column(Float, nullable=True)
    salary_max      = Column(Float, nullable=True)
    salary_currency = Column(String(10), default="USD")
    description     = Column(Text)
    url             = Column(String(500))
    source          = Column(String(50))       # indeed, linkedin, glassdoor
    is_remote       = Column(Integer, default=0)   # 0/1 — SQLite has no bool
    date_posted     = Column(DateTime)
    date_scraped    = Column(DateTime, default=datetime.utcnow)

    # Relationships
    job_skills = relationship("JobSkill", back_populates="job", cascade="all, delete-orphan")

    # Indexes for common query patterns
    __table_args__ = (
        Index("ix_jobs_date_posted", "date_posted"),
        Index("ix_jobs_source_date", "source", "date_posted"),
    )

    def __repr__(self):
        return f"<Job {self.title} @ {self.company}>"


class Skill(Base):
    """
    Master skill list. Each skill is stored once.
    WHY: Normalizing skills enables frequency counting, trend tracking,
    and avoids duplicates like 'python', 'Python', 'PYTHON'.
    """
    __tablename__ = "skills"

    id          = Column(Integer, primary_key=True, index=True)
    name        = Column(String(100), unique=True, nullable=False)  # always lowercase
    category    = Column(String(50))   # language, framework, tool, cloud, soft_skill
    aliases     = Column(Text)         # JSON list of alternative names

    job_skills  = relationship("JobSkill", back_populates="skill")

    def __repr__(self):
        return f"<Skill {self.name}>"


class JobSkill(Base):
    """
    Many-to-many: one job has many skills, one skill appears in many jobs.
    WHY: This join table + the unique constraint prevents double-counting
    a skill per job, which would skew frequency metrics.
    """
    __tablename__ = "job_skills"

    id          = Column(Integer, primary_key=True)
    job_id      = Column(Integer, ForeignKey("jobs.id"), nullable=False)
    skill_id    = Column(Integer, ForeignKey("skills.id"), nullable=False)
    context     = Column(Text)     # the sentence where the skill was mentioned
    confidence  = Column(Float, default=1.0)  # NER confidence score

    job         = relationship("Job", back_populates="job_skills")
    skill       = relationship("Skill", back_populates="job_skills")

    __table_args__ = (
        UniqueConstraint("job_id", "skill_id", name="uq_job_skill"),
        Index("ix_job_skills_skill_id", "skill_id"),
    )


class ScrapeRun(Base):
    """
    Audit log of every scraping run.
    WHY: Lets you debug failures, track data freshness,
    and show MLflow-style metadata in the dashboard.
    """
    __tablename__ = "scrape_runs"

    id              = Column(Integer, primary_key=True)
    started_at      = Column(DateTime, default=datetime.utcnow)
    finished_at     = Column(DateTime, nullable=True)
    query           = Column(String(255))
    location        = Column(String(255))
    jobs_found      = Column(Integer, default=0)
    jobs_new        = Column(Integer, default=0)
    jobs_updated    = Column(Integer, default=0)
    status          = Column(String(20), default="running")  # running, success, failed
    error_message   = Column(Text, nullable=True)


# ── Helpers ───────────────────────────────────────────────────────────────────

def create_tables():
    """Create all tables. Safe to call multiple times (CREATE IF NOT EXISTS)."""
    Base.metadata.create_all(bind=engine)
    logger.info("Database tables ready")


@contextmanager
def get_db() -> Session:
    """
    Context manager for database sessions.
    WHY: Guarantees session.close() is always called,
    even if an exception occurs mid-query.

    Usage:
        with get_db() as db:
            jobs = db.query(Job).all()
    """
    db = SessionLocal()
    try:
        yield db
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


# FastAPI dependency injection version
def get_db_dependency():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
