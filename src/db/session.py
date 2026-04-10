"""
src/db/session.py  — SQLAlchemy session factory
src/db/init_db.py  — schema creation
"""
# ── session.py ────────────────────────────────────────────────
import os
from pathlib import Path
from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, Session
from contextlib import contextmanager

load_dotenv()

# Ensure data directory exists for SQLite
Path("data").mkdir(exist_ok=True)

DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./data/jobs.db")

# SQLite needs check_same_thread=False for multi-threaded use (FastAPI)
connect_args = {"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}

engine = create_engine(
    DATABASE_URL,
    connect_args=connect_args,
    echo=False,          # set True to see SQL queries in logs
    pool_pre_ping=True,  # test connection before use
)

SessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine
)

@contextmanager
def get_db() -> Session:
    """
    Context manager for DB sessions.

    Usage:
        with get_db() as db:
            jobs = db.query(Job).all()

    WHY CONTEXT MANAGER:
        Guarantees session is closed even if an exception occurs.
        Prevents connection leaks in long-running processes.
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

def get_db_fastapi():
    """Dependency injection version for FastAPI routes."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
