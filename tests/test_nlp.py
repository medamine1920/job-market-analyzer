"""
tests/test_nlp.py
──────────────────
Unit tests for the NLP skill extractor.

WHY WRITE TESTS:
  - Proves your extractor works before demoing
  - Catches regressions when you add new skills
  - Shows recruiters you code with quality in mind
  - Run in CI/CD pipeline automatically

Run: pytest tests/ -v
"""

import pytest
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.nlp.extractor import SkillExtractor
from src.nlp.taxonomy import TAXONOMY, get_categories


@pytest.fixture(scope="module")
def extractor():
    """Shared extractor instance across all tests."""
    return SkillExtractor()


class TestTaxonomy:
    def test_taxonomy_not_empty(self):
        assert len(TAXONOMY) > 50, "Taxonomy should have 50+ skills"

    def test_all_skills_have_name(self):
        for skill in TAXONOMY:
            assert skill.name, f"Skill missing name: {skill}"
            assert skill.aliases, f"Skill {skill.name} has no aliases"

    def test_categories_populated(self):
        cats = get_categories()
        assert len(cats) >= 7
        assert "Languages" in cats
        assert "ML Frameworks" in cats
        assert "LLM / GenAI" in cats


class TestExtractor:
    def test_extracts_python(self, extractor):
        result = extractor.extract("We need Python 3.10 skills")
        assert "Python" in result.skills

    def test_extracts_pytorch(self, extractor):
        result = extractor.extract("Experience with PyTorch or torch preferred")
        assert "PyTorch" in result.skills

    def test_extracts_langchain(self, extractor):
        result = extractor.extract("Build RAG systems with LangChain")
        assert "LangChain" in result.skills
        assert "RAG" in result.skills

    def test_handles_empty_text(self, extractor):
        result = extractor.extract("")
        assert result.skills == []

    def test_handles_none_like_text(self, extractor):
        result = extractor.extract("   ")
        assert result.skills == []

    def test_case_insensitive(self, extractor):
        result = extractor.extract("PYTHON and PYTORCH and DOCKER")
        assert "Python" in result.skills
        assert "PyTorch" in result.skills
        assert "Docker" in result.skills

    def test_full_jd(self, extractor):
        jd = """
        Senior ML Engineer — Remote

        Requirements:
        - Python 3.10+
        - PyTorch or TensorFlow
        - LangChain, RAG pipelines
        - Vector databases: ChromaDB or Pinecone
        - Docker, Kubernetes
        - MLflow for experiment tracking
        - AWS SageMaker experience
        - FastAPI for model serving
        - Strong SQL skills
        """
        result = extractor.extract(jd)
        expected = ["Python", "PyTorch", "TensorFlow", "LangChain", "RAG",
                    "Vector DBs", "Docker", "Kubernetes", "MLflow", "AWS", "FastAPI", "SQL"]
        found = set(result.skills)
        for skill in expected:
            assert skill in found, f"Expected '{skill}' but only found: {sorted(found)}"

    def test_skill_details_populated(self, extractor):
        result = extractor.extract("Python and PyTorch required")
        assert "Python" in result.skill_details
        assert result.skill_details["Python"]["category"] == "Languages"
        assert result.skill_details["Python"]["weight"] > 0

    def test_batch_extraction(self, extractor):
        texts = [
            "Python and PyTorch engineer",
            "NLP with Hugging Face transformers",
            "MLOps with Docker and Kubernetes",
        ]
        results = extractor.extract_batch(texts)
        assert len(results) == 3
        assert "Python" in results[0].skills
        assert "Hugging Face" in results[1].skills
        assert "Docker" in results[2].skills

    def test_frequency_count(self, extractor):
        texts = [
            "Python developer",
            "Python and SQL",
            "Python PyTorch engineer",
        ]
        freq = extractor.get_skill_frequency(texts)
        assert freq["Python"] == 3
        assert freq.get("SQL", 0) == 1


class TestSalaryParser:
    def test_parse_standard(self):
        from src.scraper.remotive import parse_salary
        result = parse_salary("$120,000 - $180,000")
        assert result["min"] == 120000
        assert result["max"] == 180000
        assert result["currency"] == "USD"

    def test_parse_k_notation(self):
        from src.scraper.remotive import parse_salary
        result = parse_salary("120k-180k")
        assert result["min"] == 120000
        assert result["max"] == 180000

    def test_parse_empty(self):
        from src.scraper.remotive import parse_salary
        result = parse_salary("")
        assert result["min"] is None
        assert result["max"] is None

    def test_parse_eur(self):
        from src.scraper.remotive import parse_salary
        result = parse_salary("€80,000 - €120,000")
        assert result["currency"] == "EUR"


class TestSeniorityClassifier:
    def test_senior(self):
        from src.scraper.remotive import classify_seniority
        assert classify_seniority("Senior ML Engineer") == "senior"
        assert classify_seniority("Sr. Data Scientist") == "senior"
        assert classify_seniority("Lead Engineer") == "senior"

    def test_junior(self):
        from src.scraper.remotive import classify_seniority
        assert classify_seniority("Junior ML Engineer") == "junior"
        assert classify_seniority("Graduate Data Scientist") == "junior"

    def test_mid(self):
        from src.scraper.remotive import classify_seniority
        assert classify_seniority("ML Engineer") == "mid"
        assert classify_seniority("Machine Learning Engineer") == "mid"
