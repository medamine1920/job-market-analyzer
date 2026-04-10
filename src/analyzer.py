"""
analyzer.py — All analysis queries and metrics computation.

WHY SEPARATE FROM DATABASE.PY?
The database layer handles CRUD. The analyzer handles AGGREGATION.
Keeping them separate means:
- Analysis logic can be tested without a real DB (mock the session)
- Adding a new analysis metric doesn't touch data models
- This layer is what the API and dashboard both call

ALL QUERIES RETURN DICTS OR DATAFRAMES — never SQLAlchemy objects.
WHY: API endpoints need JSON-serializable data. Dashboards need DataFrames.
Returning raw ORM objects would couple these layers unnecessarily.
"""

from datetime import datetime, timedelta
from collections import defaultdict
from typing import Optional

import pandas as pd
from sqlalchemy import func, desc, and_, text, case
from sqlalchemy.orm import Session

from src.database import Job, Skill, JobSkill, ScrapeRun


class JobAnalyzer:
    """Computes all analytics metrics from the database."""

    def __init__(self, db: Session):
        self._db = db

    # ── Overview Metrics ──────────────────────────────────────────────────────

    def get_overview(self) -> dict:
        """
        Dashboard summary card metrics.
        Single query per metric — fast for the dashboard header.
        """
        total_jobs   = self._db.query(func.count(Job.id)).scalar() or 0
        total_skills = self._db.query(func.count(Skill.id)).scalar() or 0
        total_companies = self._db.query(func.count(func.distinct(Job.company))).scalar() or 0
        remote_count = self._db.query(func.count(Job.id)).filter(Job.is_remote == 1).scalar() or 0

        # Jobs added in last 7 days
        week_ago = datetime.utcnow() - timedelta(days=7)
        recent_jobs = self._db.query(func.count(Job.id)).filter(
            Job.date_scraped >= week_ago
        ).scalar() or 0

        # Avg salary (only from jobs with salary data)
        avg_salary = self._db.query(
            func.avg((Job.salary_min + Job.salary_max) / 2)
        ).filter(
            Job.salary_min.isnot(None),
            Job.salary_max.isnot(None)
        ).scalar()

        return {
            "total_jobs":      total_jobs,
            "total_skills":    total_skills,
            "total_companies": total_companies,
            "remote_pct":      round(remote_count / max(total_jobs, 1) * 100, 1),
            "recent_jobs":     recent_jobs,
            "avg_salary":      round(avg_salary or 0, 0),
        }

    # ── Skill Frequency ───────────────────────────────────────────────────────

    def get_top_skills(
        self,
        top_n: int = 30,
        category: Optional[str] = None,
        days: int = 90,
        min_count: int = 2
    ) -> pd.DataFrame:
        """
        Most frequently required skills.

        Returns a DataFrame with columns: skill, category, count, pct_of_jobs
        SORTED BY: count descending

        WHY PERCENTAGE?
        Raw counts are misleading if dataset size changes between runs.
        'Python in 94% of jobs' is more meaningful than 'Python in 847 jobs'.
        """
        since = datetime.utcnow() - timedelta(days=days)

        # Subquery: total jobs in the period
        total_jobs = self._db.query(func.count(Job.id)).filter(
            Job.date_scraped >= since
        ).scalar() or 1

        # Main query: count jobs per skill
        query = (
            self._db.query(
                Skill.name.label("skill"),
                Skill.category,
                func.count(func.distinct(JobSkill.job_id)).label("count"),
            )
            .join(JobSkill, Skill.id == JobSkill.skill_id)
            .join(Job, Job.id == JobSkill.job_id)
            .filter(Job.date_scraped >= since)
            .filter(JobSkill.confidence >= 0.7)
        )

        if category:
            query = query.filter(Skill.category == category)

        results = (
            query
            .group_by(Skill.name, Skill.category)
            .having(func.count(func.distinct(JobSkill.job_id)) >= min_count)
            .order_by(desc("count"))
            .limit(top_n)
            .all()
        )

        if not results:
            return pd.DataFrame(columns=["skill", "category", "count", "pct_of_jobs"])

        df = pd.DataFrame(results, columns=["skill", "category", "count"])
        df["pct_of_jobs"] = (df["count"] / total_jobs * 100).round(1)
        df["skill"] = df["skill"].str.title()  # Capitalize for display
        return df

    # ── Skill Trends Over Time ────────────────────────────────────────────────

    def get_skill_trends(self, skills: list[str], days: int = 90) -> pd.DataFrame:
        """
        Weekly skill mention counts over time for a list of skills.

        TREND ANALYSIS:
        This shows which skills are rising vs declining — the most
        valuable insight for job seekers. 'RAG appeared in 2% of jobs in Jan,
        68% in Dec' tells a clear story about market direction.

        Returns a DataFrame: date (weekly) × skill columns
        """
        since = datetime.utcnow() - timedelta(days=days)
        skills_lower = [s.lower() for s in skills]

        rows = (
            self._db.query(
                Skill.name,
                func.date(Job.date_scraped).label("week"),
                func.count(func.distinct(JobSkill.job_id)).label("count"),
            )
            .join(JobSkill, Skill.id == JobSkill.skill_id)
            .join(Job, Job.id == JobSkill.job_id)
            .filter(Skill.name.in_(skills_lower))
            .filter(Job.date_scraped >= since)
            .group_by(Skill.name, func.date(Job.date_scraped))
            .order_by("week")
            .all()
        )

        if not rows:
            return pd.DataFrame()

        df = pd.DataFrame(rows, columns=["skill", "date", "count"])
        df["skill"] = df["skill"].str.title()
        df["date"] = pd.to_datetime(df["date"])

        # Pivot: rows=date, columns=skill
        pivot = df.pivot_table(index="date", columns="skill", values="count", aggfunc="sum").fillna(0)
        pivot = pivot.resample("W").sum()  # aggregate to weekly
        return pivot

    # ── Salary Analysis ───────────────────────────────────────────────────────

    def get_salary_by_skill(self, top_n: int = 15) -> pd.DataFrame:
        """
        Average salary for jobs requiring each skill.

        WHY THIS MATTERS:
        Knowing which skills command higher salaries is directly actionable
        for job seekers — it tells them where to invest learning time.
        """
        rows = (
            self._db.query(
                Skill.name.label("skill"),
                func.avg((Job.salary_min + Job.salary_max) / 2).label("avg_salary"),
                func.count(func.distinct(Job.id)).label("job_count"),
            )
            .join(JobSkill, Skill.id == JobSkill.skill_id)
            .join(Job, Job.id == JobSkill.job_id)
            .filter(Job.salary_min.isnot(None))
            .filter(Job.salary_max.isnot(None))
            .filter(Job.salary_min > 30000)   # filter out hourly rates mistakenly annualized
            .filter(Job.salary_max < 500000)  # filter out obvious data errors
            .group_by(Skill.name)
            .having(func.count(func.distinct(Job.id)) >= 3)
            .order_by(desc("avg_salary"))
            .limit(top_n)
            .all()
        )

        if not rows:
            return pd.DataFrame(columns=["skill", "avg_salary", "job_count"])

        df = pd.DataFrame(rows, columns=["skill", "avg_salary", "job_count"])
        df["avg_salary"] = df["avg_salary"].round(0)
        df["skill"] = df["skill"].str.title()
        return df

    # ── Company Insights ──────────────────────────────────────────────────────

    def get_top_companies(self, top_n: int = 20, days: int = 30) -> pd.DataFrame:
        """Companies posting the most ML jobs recently."""
        since = datetime.utcnow() - timedelta(days=days)

        rows = (
            self._db.query(
                Job.company,
                func.count(Job.id).label("job_count"),
                func.avg(
                    case(
                        (Job.salary_min.isnot(None), (Job.salary_min + Job.salary_max) / 2),
                        else_=None
                    )
                ).label("avg_salary"),
                func.sum(Job.is_remote).label("remote_count"),
            )
            .filter(Job.date_scraped >= since)
            .group_by(Job.company)
            .order_by(desc("job_count"))
            .limit(top_n)
            .all()
        )

        if not rows:
            return pd.DataFrame(columns=["company", "job_count", "avg_salary", "remote_pct"])

        df = pd.DataFrame(rows, columns=["company", "job_count", "avg_salary", "remote_count"])
        df["remote_pct"] = (df["remote_count"] / df["job_count"] * 100).round(1)
        df["avg_salary"] = df["avg_salary"].round(0)
        df = df.drop(columns=["remote_count"])
        return df

    # ── Location Breakdown ────────────────────────────────────────────────────

    def get_jobs_by_location(self) -> pd.DataFrame:
        """Job count by location for the map/bar chart."""
        rows = (
            self._db.query(
                Job.location,
                func.count(Job.id).label("count")
            )
            .group_by(Job.location)
            .order_by(desc("count"))
            .limit(20)
            .all()
        )
        if not rows:
            return pd.DataFrame(columns=["location", "count"])
        return pd.DataFrame(rows, columns=["location", "count"])

    # ── Skill Co-occurrence ────────────────────────────────────────────────────

    def get_skill_cooccurrence(self, top_skills: list[str]) -> pd.DataFrame:
        """
        How often skill pairs appear together in the same job posting.

        USE CASE: 'PyTorch appears with Docker in 73% of jobs' →
        if you know PyTorch, learn Docker next.

        Returns a matrix: rows and cols are skills, values are co-occurrence counts.
        """
        skills_lower = [s.lower() for s in top_skills]

        # Get job IDs and their skills for the top skills only
        rows = (
            self._db.query(JobSkill.job_id, Skill.name)
            .join(Skill, Skill.id == JobSkill.skill_id)
            .filter(Skill.name.in_(skills_lower))
            .all()
        )

        if not rows:
            return pd.DataFrame()

        # Build job → skill mapping
        job_skills: dict[int, set] = defaultdict(set)
        for job_id, skill in rows:
            job_skills[job_id].add(skill)

        # Count co-occurrences
        cooccur: dict = defaultdict(lambda: defaultdict(int))
        for skills_set in job_skills.values():
            skill_list = list(skills_set)
            for i, s1 in enumerate(skill_list):
                for s2 in skill_list[i:]:
                    if s1 != s2:
                        cooccur[s1][s2] += 1
                        cooccur[s2][s1] += 1
                    cooccur[s1][s1] += 1  # diagonal = total occurrences

        df = pd.DataFrame(cooccur).fillna(0).astype(int)
        df.index = [i.title() for i in df.index]
        df.columns = [c.title() for c in df.columns]
        return df

    # ── Recent Jobs Feed ─────────────────────────────────────────────────────

    def get_recent_jobs(self, limit: int = 50, query: str = "") -> pd.DataFrame:
        """Latest job postings, optionally filtered by search query."""
        q = (
            self._db.query(
                Job.id, Job.title, Job.company, Job.location,
                Job.is_remote, Job.salary_min, Job.salary_max,
                Job.url, Job.source, Job.date_posted, Job.date_scraped
            )
            .order_by(desc(Job.date_scraped))
        )

        if query:
            q = q.filter(
                Job.title.ilike(f"%{query}%") |
                Job.company.ilike(f"%{query}%")
            )

        rows = q.limit(limit).all()
        if not rows:
            return pd.DataFrame()

        df = pd.DataFrame(rows, columns=[
            "id", "title", "company", "location", "is_remote",
            "salary_min", "salary_max", "url", "source", "date_posted", "date_scraped"
        ])
        df["is_remote"] = df["is_remote"].astype(bool)
        return df
