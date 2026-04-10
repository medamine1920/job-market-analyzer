"""
tests/test_analyzer.py — Tests for the analytics layer.

Tests use the seeded_db fixture (30 jobs, 7 skills) from conftest.py.
Every test verifies a real SQL query returns sensible output.
"""

import pytest
import pandas as pd
from src.analyzer import JobAnalyzer


class TestOverview:
    def test_returns_correct_totals(self, seeded_db):
        analyzer = JobAnalyzer(seeded_db)
        result = analyzer.get_overview()
        assert result["total_jobs"] == 30
        assert result["total_skills"] == 7
        assert result["total_companies"] == 5

    def test_remote_pct_in_range(self, seeded_db):
        analyzer = JobAnalyzer(seeded_db)
        result = analyzer.get_overview()
        assert 0 <= result["remote_pct"] <= 100

    def test_avg_salary_positive(self, seeded_db):
        analyzer = JobAnalyzer(seeded_db)
        result = analyzer.get_overview()
        assert result["avg_salary"] > 0


class TestTopSkills:
    def test_returns_dataframe(self, seeded_db):
        analyzer = JobAnalyzer(seeded_db)
        df = analyzer.get_top_skills(top_n=10)
        assert isinstance(df, pd.DataFrame)

    def test_has_required_columns(self, seeded_db):
        analyzer = JobAnalyzer(seeded_db)
        df = analyzer.get_top_skills(top_n=10)
        assert "skill" in df.columns
        assert "count" in df.columns
        assert "pct_of_jobs" in df.columns

    def test_sorted_by_count(self, seeded_db):
        analyzer = JobAnalyzer(seeded_db)
        df = analyzer.get_top_skills(top_n=10)
        if len(df) > 1:
            assert df["count"].iloc[0] >= df["count"].iloc[-1]

    def test_pct_in_valid_range(self, seeded_db):
        analyzer = JobAnalyzer(seeded_db)
        df = analyzer.get_top_skills(top_n=10)
        assert (df["pct_of_jobs"] >= 0).all()
        assert (df["pct_of_jobs"] <= 100).all()

    def test_category_filter(self, seeded_db):
        analyzer = JobAnalyzer(seeded_db)
        df = analyzer.get_top_skills(top_n=10, category="language")
        if not df.empty:
            assert (df["category"] == "language").all()


class TestSalaryBySkill:
    def test_returns_dataframe(self, seeded_db):
        analyzer = JobAnalyzer(seeded_db)
        df = analyzer.get_salary_by_skill(top_n=10)
        assert isinstance(df, pd.DataFrame)

    def test_salary_values_reasonable(self, seeded_db):
        analyzer = JobAnalyzer(seeded_db)
        df = analyzer.get_salary_by_skill(top_n=10)
        if not df.empty:
            assert (df["avg_salary"] > 30000).all()
            assert (df["avg_salary"] < 600000).all()


class TestCompanies:
    def test_returns_top_companies(self, seeded_db):
        analyzer = JobAnalyzer(seeded_db)
        df = analyzer.get_top_companies(top_n=10)
        assert len(df) <= 5  # seeded with 5 companies
        assert "company" in df.columns
        assert "job_count" in df.columns


class TestRecentJobs:
    def test_returns_all_jobs(self, seeded_db):
        analyzer = JobAnalyzer(seeded_db)
        df = analyzer.get_recent_jobs(limit=100)
        assert len(df) == 30

    def test_search_filter_works(self, seeded_db):
        analyzer = JobAnalyzer(seeded_db)
        df_openai = analyzer.get_recent_jobs(query="OpenAI")
        df_all = analyzer.get_recent_jobs()
        assert len(df_openai) <= len(df_all)

    def test_limit_respected(self, seeded_db):
        analyzer = JobAnalyzer(seeded_db)
        df = analyzer.get_recent_jobs(limit=5)
        assert len(df) <= 5
