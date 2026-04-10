"""
api/main.py — FastAPI REST API.

ENDPOINTS:
GET  /health              → system status
GET  /overview            → dashboard summary metrics
GET  /skills/top          → top skills with frequency
GET  /skills/trends       → skill trends over time
GET  /skills/salary       → avg salary by skill
GET  /companies           → top hiring companies
POST /pipeline/run        → trigger a scrape run
GET  /jobs                → recent job listings

WHY FASTAPI?
1. Async by default → handles concurrent requests without threads
2. Pydantic models → automatic request validation + clear error messages
3. Auto OpenAPI docs → /docs gives you a working UI to test every endpoint
4. Type hints → IDE autocomplete, fewer bugs
"""

from datetime import datetime
from typing import Optional

from fastapi import FastAPI, HTTPException, Depends, BackgroundTasks, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from sqlalchemy.orm import Session
from loguru import logger

from src.config import settings
from src.database import create_tables, get_db_dependency
from src.analyzer import JobAnalyzer
from src.pipeline import JobPipeline


# ── App Setup ─────────────────────────────────────────────────────────────────

app = FastAPI(
    title="Job Market Analyzer API",
    description="Real-time ML job market intelligence from scraped postings",
    version="1.0.0",
    docs_url="/docs",       # Swagger UI
    redoc_url="/redoc",     # ReDoc UI
)

# CORS — allow the Streamlit frontend to call this API
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],    # tighten in production: ["http://localhost:8501"]
    allow_methods=["*"],
    allow_headers=["*"],
)

# Create tables on startup
@app.on_event("startup")
def on_startup():
    create_tables()
    logger.info("API started. Database ready.")


# ── Request/Response Models ────────────────────────────────────────────────────

class PipelineRequest(BaseModel):
    query:    str = "Machine Learning Engineer"
    location: str = "Remote"
    use_mock: bool = False   # use mock data instead of real scraping


class PipelineResponse(BaseModel):
    status:   str
    metrics:  dict
    message:  str


class SkillResponse(BaseModel):
    skill:      str
    category:   str
    count:      int
    pct_of_jobs: float


class OverviewResponse(BaseModel):
    total_jobs:      int
    total_skills:    int
    total_companies: int
    remote_pct:      float
    recent_jobs:     int
    avg_salary:      float


# ── Background Task: Pipeline Run ─────────────────────────────────────────────

pipeline_status = {"running": False, "last_run": None, "last_metrics": None}

def run_pipeline_task(query: str, location: str, use_mock: bool):
    """
    Background task — runs without blocking the API response.
    WHY BACKGROUND: scraping takes 30-120 seconds. We don't want
    the client to sit waiting for an HTTP response that long.
    The client gets an immediate 202 Accepted, then polls /health for status.
    """
    global pipeline_status
    pipeline_status["running"] = True
    try:
        pipeline = JobPipeline(use_mock=use_mock)
        metrics = pipeline.run(query, location)
        pipeline_status["last_metrics"] = metrics
        pipeline_status["last_run"] = datetime.utcnow().isoformat()
        logger.info(f"Background pipeline complete: {metrics}")
    except Exception as e:
        logger.error(f"Background pipeline failed: {e}")
        pipeline_status["last_metrics"] = {"status": "failed", "error": str(e)}
    finally:
        pipeline_status["running"] = False


# ── Endpoints ─────────────────────────────────────────────────────────────────

@app.get("/health", tags=["System"])
def health():
    """
    Health check. Used by load balancers, monitoring, and the dashboard.
    Returns pipeline status so the frontend knows if a run is in progress.
    """
    return {
        "status": "ok",
        "timestamp": datetime.utcnow().isoformat(),
        "pipeline_running": pipeline_status["running"],
        "last_pipeline_run": pipeline_status["last_run"],
        "database": settings.DATABASE_URL,
    }


@app.get("/overview", response_model=OverviewResponse, tags=["Analytics"])
def get_overview(db: Session = Depends(get_db_dependency)):
    """Summary metrics for dashboard header cards."""
    analyzer = JobAnalyzer(db)
    return analyzer.get_overview()


@app.get("/skills/top", tags=["Analytics"])
def get_top_skills(
    top_n:    int   = Query(default=30, ge=5, le=100),
    category: Optional[str] = Query(default=None),
    days:     int   = Query(default=90, ge=7, le=365),
    db: Session = Depends(get_db_dependency)
):
    """
    Top N skills by frequency.
    Filter by category: language, framework, llm_tool, cloud, mlops, etc.
    """
    analyzer = JobAnalyzer(db)
    df = analyzer.get_top_skills(top_n=top_n, category=category, days=days)

    if df.empty:
        return {"skills": [], "message": "No data yet. Run the pipeline first."}

    return {
        "skills": df.to_dict(orient="records"),
        "total_analyzed": len(df),
        "period_days": days,
    }


@app.get("/skills/trends", tags=["Analytics"])
def get_skill_trends(
    skills: str = Query(
        default="Python,PyTorch,LangChain,Docker,RAG",
        description="Comma-separated skill names"
    ),
    days: int = Query(default=90, ge=14, le=365),
    db: Session = Depends(get_db_dependency)
):
    """Weekly trend for a set of skills. Great for the line chart."""
    skill_list = [s.strip() for s in skills.split(",")]
    analyzer = JobAnalyzer(db)
    df = analyzer.get_skill_trends(skill_list, days=days)

    if df.empty:
        return {"trends": {}, "skills": skill_list}

    return {
        "trends": df.to_dict(orient="index"),
        "skills": list(df.columns),
        "weeks": [str(d) for d in df.index],
    }


@app.get("/skills/salary", tags=["Analytics"])
def get_salary_by_skill(
    top_n: int = Query(default=15, ge=5, le=50),
    db: Session = Depends(get_db_dependency)
):
    """Average salary for jobs requiring each skill."""
    analyzer = JobAnalyzer(db)
    df = analyzer.get_salary_by_skill(top_n=top_n)
    if df.empty:
        return {"data": [], "message": "No salary data available yet."}
    return {"data": df.to_dict(orient="records")}


@app.get("/companies", tags=["Analytics"])
def get_top_companies(
    top_n: int = Query(default=20, ge=5, le=50),
    days:  int = Query(default=30, ge=7, le=365),
    db: Session = Depends(get_db_dependency)
):
    """Top hiring companies by job count."""
    analyzer = JobAnalyzer(db)
    df = analyzer.get_top_companies(top_n=top_n, days=days)
    if df.empty:
        return {"companies": []}
    return {"companies": df.to_dict(orient="records")}


@app.get("/jobs", tags=["Jobs"])
def get_jobs(
    limit:  int            = Query(default=50, ge=1, le=200),
    query:  Optional[str]  = Query(default=None),
    db: Session = Depends(get_db_dependency)
):
    """Recent job listings with optional text search."""
    analyzer = JobAnalyzer(db)
    df = analyzer.get_recent_jobs(limit=limit, query=query or "")
    if df.empty:
        return {"jobs": []}

    # Convert datetime objects to strings for JSON
    for col in ["date_posted", "date_scraped"]:
        if col in df.columns:
            df[col] = df[col].astype(str)

    return {"jobs": df.to_dict(orient="records"), "total": len(df)}


@app.post("/pipeline/run", response_model=PipelineResponse, tags=["Pipeline"])
def run_pipeline(
    request: PipelineRequest,
    background_tasks: BackgroundTasks
):
    """
    Trigger a scrape + analysis pipeline run.
    Returns immediately — pipeline runs in the background.
    Poll GET /health to check if it's still running.
    """
    if pipeline_status["running"]:
        raise HTTPException(
            status_code=409,
            detail="Pipeline already running. Check GET /health for status."
        )

    background_tasks.add_task(
        run_pipeline_task,
        request.query,
        request.location,
        request.use_mock,
    )

    return PipelineResponse(
        status="accepted",
        metrics={},
        message=f"Pipeline started for '{request.query}' in '{request.location}'. "
                f"Poll GET /health to track progress."
    )


@app.post("/pipeline/seed", tags=["Pipeline"])
def seed_mock_data(
    n_queries: int = Query(default=2, ge=1, le=5),
    background_tasks: BackgroundTasks = BackgroundTasks()
):
    """
    Populate database with mock data — no real scraping.
    Useful for demos and testing the dashboard without network access.
    """
    def _seed():
        pipeline = JobPipeline(use_mock=True)
        for query in settings.queries_list[:n_queries]:
            for location in settings.locations_list[:2]:
                try:
                    pipeline.run(query, location)
                except Exception as e:
                    logger.error(f"Seed failed {query}/{location}: {e}")

    background_tasks.add_task(_seed)
    return {"status": "seeding", "message": "Mock data is being loaded. Refresh in 10 seconds."}
