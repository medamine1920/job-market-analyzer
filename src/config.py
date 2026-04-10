"""
config.py — Centralized settings loaded from .env
All modules import from here. Never hardcode values elsewhere.
"""
from pydantic_settings import BaseSettings
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    # App
    APP_ENV: str = "development"
    LOG_LEVEL: str = "INFO"
    
    ADZUNA_APP_ID: str = ""
    ADZUNA_APP_KEY: str = ""

    # Database
    DATABASE_URL: str = f"sqlite:///{BASE_DIR}/data/jobs.db"

    # Scraping
    SCRAPE_INTERVAL_HOURS: int = 24
    MAX_JOBS_PER_QUERY: int = 100
    REQUEST_DELAY_SECONDS: float = 2.0

    # Search
    SEARCH_QUERIES: str = "Machine Learning Engineer,ML Engineer,AI Engineer"
    SEARCH_LOCATIONS: str = "Remote,New York,San Francisco"

    # MLflow
    MLFLOW_TRACKING_URI: str = "./mlruns"
    MLFLOW_EXPERIMENT_NAME: str = "job_market_analysis"

    # API
    API_HOST: str = "0.0.0.0"
    API_PORT: int = 8000

    class Config:
        env_file = BASE_DIR / ".env"
        env_file_encoding = "utf-8"

    @property
    def queries_list(self) -> list[str]:
        return [q.strip() for q in self.SEARCH_QUERIES.split(",")]

    @property
    def locations_list(self) -> list[str]:
        return [l.strip() for l in self.SEARCH_LOCATIONS.split(",")]


settings = Settings()
