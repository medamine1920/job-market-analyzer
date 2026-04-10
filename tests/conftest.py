"""
conftest.py — Shared pytest fixtures.

WHY conftest.py?
Fixtures defined here are available to ALL test files automatically —
no imports needed. This avoids copy-pasting setup code across test files.

FIXTURE STRATEGY:
- Use in-memory SQLite for tests (`:memory:`) — no file, no cleanup
- Rebuild tables fresh for each test function (function scope)
- Use MockScraper so tests never hit real network
"""

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from src.database import Base, Job, Skill, JobSkill
from src.skill_extractor import SkillExtractor
from src.scraper import MockScraper


# ── Database Fixtures ─────────────────────────────────────────────────────────

@pytest.fixture(scope="function")
def test_engine():
    """
    In-memory SQLite engine for each test.
    WHY in-memory: faster than file-based, auto-cleaned after test.
    scope="function" means a fresh DB per test — no shared state.
    """
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False}
    )
    Base.metadata.create_all(engine)
    yield engine
    Base.metadata.drop_all(engine)
    engine.dispose()


@pytest.fixture(scope="function")
def db_session(test_engine):
    """Database session bound to the test engine."""
    TestSession = sessionmaker(bind=test_engine)
    session = TestSession()
    yield session
    session.rollback()
    session.close()


# ── Seeded Database Fixture ───────────────────────────────────────────────────

@pytest.fixture(scope="function")
def seeded_db(db_session):
    """
    Database pre-populated with realistic test data.
    Use this for tests that need existing data (analyzer queries, etc.)
    """
    from datetime import datetime, timedelta
    import random

    # Add skills
    skills = [
        Skill(name="python", category="language"),
        Skill(name="pytorch", category="framework"),
        Skill(name="langchain", category="llm_framework"),
        Skill(name="docker", category="devops"),
        Skill(name="aws", category="cloud"),
        Skill(name="rag", category="llm_technique"),
        Skill(name="mlflow", category="mlops"),
    ]
    db_session.add_all(skills)
    db_session.flush()

    skill_map = {s.name: s.id for s in skills}

    # Add jobs
    companies = ["OpenAI", "Anthropic", "Mistral", "HuggingFace", "Cohere"]
    for i in range(30):
        job = Job(
            external_id=f"test::job_{i}",
            title=f"ML Engineer Level {i % 3}",
            company=companies[i % len(companies)],
            location="Remote" if i % 2 == 0 else "New York",
            description="Python PyTorch LangChain Docker AWS",
            url=f"https://example.com/job/{i}",
            source="test",
            is_remote=int(i % 2 == 0),
            salary_min=float(100000 + i * 2000),
            salary_max=float(150000 + i * 2000),
            date_posted=datetime.utcnow() - timedelta(days=i),
            date_scraped=datetime.utcnow() - timedelta(days=i // 2),
        )
        db_session.add(job)
        db_session.flush()

        # Link 3-5 random skills to each job
        job_skills = random.sample(list(skill_map.keys()), k=min(5, len(skill_map)))
        for skill_name in job_skills:
            db_session.add(JobSkill(
                job_id=job.id,
                skill_id=skill_map[skill_name],
                confidence=0.95,
            ))

    db_session.commit()
    return db_session


# ── NLP Fixtures ───────────────────────────────────────────────────────────────

@pytest.fixture(scope="module")
def extractor():
    """
    SkillExtractor shared across all tests in a module.
    scope="module" because building the regex patterns takes ~50ms —
    wasteful to rebuild per test function.
    """
    return SkillExtractor(use_ner=False)


# ── Scraper Fixtures ──────────────────────────────────────────────────────────

@pytest.fixture
def mock_scraper():
    return MockScraper()


# ── Sample Text Fixtures ──────────────────────────────────────────────────────

@pytest.fixture
def sample_job_description():
    return """
    Senior Machine Learning Engineer — Remote

    We are building the next generation of AI infrastructure.
    You will design and deploy production RAG pipelines using LangChain.

    Required:
    - 4+ years Python
    - PyTorch or TensorFlow
    - Docker and Kubernetes
    - MLflow for experiment tracking
    - AWS SageMaker or GCP Vertex AI
    - Strong SQL skills

    Nice to have:
    - HuggingFace Transformers
    - Fine-tuning with LoRA/QLoRA
    - Apache Spark for data pipelines
    - Experience with Pinecone or ChromaDB
    """
