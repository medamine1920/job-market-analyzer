"""
tests/test_pipeline.py — Unit and integration tests.

WHY TESTS IN A PORTFOLIO PROJECT?
90% of candidates don't include tests. A clean test file shows you:
1. Know what to test (business logic, not boilerplate)
2. Understand mocking (test skill extraction without DB)
3. Think about edge cases

RUN WITH: pytest tests/ -v
"""

import pytest
from datetime import datetime, timedelta

from src.skill_extractor import TaxonomyExtractor, SkillExtractor, ExtractedSkill
from src.scraper import MockScraper, IndeedScraper


# ── Skill Extraction Tests ────────────────────────────────────────────────────

class TestTaxonomyExtractor:
    """Test the regex-based skill extractor."""

    @pytest.fixture
    def extractor(self):
        return TaxonomyExtractor()

    def test_extracts_python(self, extractor):
        skills = extractor.extract("We need a Python developer with 3 years experience")
        names = [s.canonical_name for s in skills]
        assert "Python" in names

    def test_case_insensitive(self, extractor):
        skills = extractor.extract("Experience with PYTORCH and tensorflow required")
        names = [s.canonical_name for s in skills]
        assert "PyTorch" in names
        assert "TensorFlow" in names

    def test_no_duplicates(self, extractor):
        text = "Python Python python PYTHON" * 5
        skills = extractor.extract(text)
        python_count = sum(1 for s in skills if s.canonical_name == "Python")
        assert python_count == 1, "Same skill should not be extracted multiple times"

    def test_negation_handling(self, extractor):
        # 'no Python required' should not count as Python requirement
        skills = extractor.extract("No Python required. We use Rust instead.")
        python_skills = [s for s in skills if s.canonical_name == "Python"]
        if python_skills:
            assert python_skills[0].confidence < 0.6, "Negated skills should have low confidence"

    def test_empty_text(self, extractor):
        assert extractor.extract("") == []
        assert extractor.extract(None) == []

    def test_extracts_multiple_skills(self, extractor):
        text = """
        Required: Python, PyTorch, Docker, Kubernetes.
        Nice to have: LangChain, MLflow, AWS experience.
        """
        skills = extractor.extract(text)
        names = {s.canonical_name for s in skills}
        assert "Python" in names
        assert "PyTorch" in names
        assert "Docker" in names
        assert "LangChain" in names

    def test_extracts_rag(self, extractor):
        text = "Experience with RAG pipelines and retrieval augmented generation systems"
        skills = extractor.extract(text)
        names = [s.canonical_name for s in skills]
        assert "RAG" in names

    def test_sql_variants(self, extractor):
        text = "PostgreSQL and MySQL experience required"
        skills = extractor.extract(text)
        names = [s.canonical_name for s in skills]
        assert "SQL" in names


# ── Scraper Tests ─────────────────────────────────────────────────────────────

class TestMockScraper:
    """Test mock data generation."""

    @pytest.fixture
    def scraper(self):
        return MockScraper()

    def test_generates_jobs(self, scraper):
        jobs = scraper.fetch("ML Engineer", "Remote", n=10)
        assert len(jobs) == 10

    def test_job_has_required_fields(self, scraper):
        jobs = scraper.fetch("ML Engineer", "Remote", n=1)
        job = jobs[0]
        assert job.external_id
        assert job.title
        assert job.company
        assert job.description
        assert job.source == "mock"

    def test_unique_external_ids(self, scraper):
        jobs = scraper.fetch("ML Engineer", "Remote", n=50)
        ids = [j.external_id for j in jobs]
        assert len(set(ids)) == len(ids), "All external IDs should be unique"

    def test_salary_parsing(self, scraper):
        jobs = scraper.fetch("ML Engineer", "Remote", n=20)
        jobs_with_salary = [j for j in jobs if j.salary_min is not None]
        assert len(jobs_with_salary) > 0
        for job in jobs_with_salary:
            assert job.salary_min <= job.salary_max
            assert job.salary_min > 50000, "Salary should be annualized"


# ── Salary Parser Tests ────────────────────────────────────────────────────────

class TestSalaryParser:
    """Test Indeed salary text parsing."""

    @pytest.fixture
    def parser(self):
        return IndeedScraper()

    def test_annual_range(self, parser):
        mn, mx = parser._parse_salary_text("$120,000 - $160,000 a year")
        assert mn == 120000
        assert mx == 160000

    def test_hourly_converts_to_annual(self, parser):
        mn, mx = parser._parse_salary_text("$60 - $80 an hour")
        assert mn == pytest.approx(60 * 2080, abs=100)
        assert mx == pytest.approx(80 * 2080, abs=100)

    def test_k_notation(self, parser):
        mn, mx = parser._parse_salary_text("$120k - $180k")
        assert mn == 120000
        assert mx == 180000

    def test_empty_returns_none(self, parser):
        mn, mx = parser._parse_salary_text("")
        assert mn is None
        assert mx is None

    def test_no_salary_text(self, parser):
        mn, mx = parser._parse_salary_text("Competitive compensation")
        assert mn is None
        assert mx is None


# ── Integration Test ──────────────────────────────────────────────────────────

class TestSkillExtractorIntegration:
    """Test the full extraction pipeline on realistic text."""

    SAMPLE_JOB = """
    Senior Machine Learning Engineer

    We are looking for a talented ML Engineer to join our AI team at TechCorp.

    Requirements:
    - 4+ years Python development experience
    - Deep expertise in PyTorch or TensorFlow
    - Experience building RAG pipelines with LangChain or LlamaIndex
    - Proficiency with Docker and Kubernetes for ML deployment
    - MLflow or Weights & Biases for experiment tracking
    - AWS (SageMaker) or GCP (Vertex AI) experience required
    - Strong SQL skills for data analysis

    Nice to have:
    - HuggingFace Transformers library experience
    - Fine-tuning experience with LoRA/QLoRA methods
    - Spark/PySpark for large-scale data processing
    - Strong statistics background
    """

    def test_extracts_realistic_job(self):
        extractor = SkillExtractor(use_ner=False)
        skills = extractor.extract(self.SAMPLE_JOB)
        names = {s.canonical_name for s in skills}

        # Core requirements should all be found
        assert "Python" in names
        assert "PyTorch" in names
        assert "RAG" in names
        assert "Docker" in names
        assert "MLflow" in names
        assert "AWS" in names or "GCP" in names
        assert "SQL" in names

    def test_summarize(self):
        extractor = SkillExtractor(use_ner=False)
        skills = extractor.extract(self.SAMPLE_JOB)
        summary = extractor.summarize(skills)

        assert summary["total"] > 5
        assert "by_category" in summary
        assert "language" in summary["by_category"]
