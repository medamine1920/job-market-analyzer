# 🤖 AI Job Market Analyzer

> Tells ML job seekers exactly which skills are in demand — updated daily.

Built with: Python · FastAPI · Streamlit · SQLAlchemy · spaCy · MLflow · Plotly

---

## Architecture

```
┌──────────────┐    ┌──────────────────┐    ┌──────────────┐
│   Scrapers   │───▶│  Skill Extractor │───▶│   Database   │
│ RemoteOK API │    │  Taxonomy Regex  │    │   SQLite /   │
│ Indeed HTML  │    │  spaCy NER       │    │  PostgreSQL  │
│ Mock (tests) │    └──────────────────┘    └──────┬───────┘
└──────────────┘                                   │
                                            ┌──────▼───────┐
                                            │   Analyzer   │
                                            │  Frequency   │
                                            │  Trends      │
                                            │  Salary      │
                                            └──────┬───────┘
                                      ┌────────────┼───────────┐
                                ┌─────▼────┐  ┌────▼─────┐    │
                                │ FastAPI  │  │Streamlit │  MLflow
                                │  REST    │  │Dashboard │  Tracking
                                └──────────┘  └──────────┘
```

## Quick Start

```bash
# 1. Clone and setup
git clone https://github.com/yourname/job-market-analyzer
cd job-market-analyzer
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python -m spacy download en_core_web_sm

# 2. Copy env and seed data
cp .env.example .env
python scripts/seed_and_run.py

# 3. Start API + Dashboard (two terminals)
uvicorn api.main:app --reload
streamlit run app/dashboard.py

# 4. Run tests
pytest tests/ -v
```

## Project Structure

```
job_analyzer/
├── src/
│   ├── config.py          # Settings from .env
│   ├── database.py        # SQLAlchemy models
│   ├── skills_taxonomy.py # 60+ skills with categories
│   ├── scraper.py         # RemoteOK + Indeed + Mock
│   ├── skill_extractor.py # Regex + spaCy NER
│   ├── pipeline.py        # ETL orchestrator + MLflow
│   └── analyzer.py        # All analytics queries
├── api/
│   └── main.py            # FastAPI REST API
├── app/
│   └── dashboard.py       # Streamlit dashboard
├── tests/
│   └── test_pipeline.py   # Unit + integration tests
└── scripts/
    └── seed_and_run.py    # Quick start script
```

## Key Design Decisions

| Decision | Choice | Why |
|----------|--------|-----|
| ORM | SQLAlchemy | SQLite in dev → PostgreSQL in prod, zero code change |
| Skill extraction | Regex taxonomy + spaCy | Regex = high precision, NER = high recall |
| Experiment tracking | MLflow | Open source, self-hosted, pipeline metrics + model metrics |
| API | FastAPI | Async, auto-docs, Pydantic validation |
| Dashboard | Streamlit | Fastest path from DataFrame to interactive UI |
| Deployment | HuggingFace Spaces | Free, ML-native, shareable URL |
