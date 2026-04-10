"""
api/schemas.py
───────────────
Pydantic v2 response models for the API.

WHY PYDANTIC SCHEMAS:
  - Validates outgoing data automatically
  - Auto-generates OpenAPI docs (visible at /docs)
  - Type safety — no silent type coercions
  - Decouples API shape from DB model shape
"""

from datetime import datetime
from typing import Optional, List
from pydantic import BaseModel, ConfigDict


class SkillCount(BaseModel):
    skill: str
    category: Optional[str]
    count: int
    pct: float


class TrendPoint(BaseModel):
    date: str
    count: int


class SkillTrend(BaseModel):
    skill: str
    trend: List[TrendPoint]


class SalaryBySkill(BaseModel):
    skill: str
    avg_min: int
    avg_max: int
    sample_size: int


class SenioritySkill(BaseModel):
    seniority: str
    skill: str
    count: int


class CompanyCount(BaseModel):
    company: str
    count: int


class SummaryStats(BaseModel):
    total_jobs: int
    total_skills: int
    unique_skills: int
    unique_companies: int
    last_scraped: str


class JobOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    company: Optional[str]
    location: Optional[str]
    remote: bool
    seniority: Optional[str]
    salary_raw: Optional[str]
    salary_min: Optional[float]
    salary_max: Optional[float]
    source: str
    url: Optional[str]
    posted_at: Optional[datetime]
    scraped_at: datetime


class RemoteRatio(BaseModel):
    remote: int
    onsite: int
    remote_pct: float
