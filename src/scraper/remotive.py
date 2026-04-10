"""
src/scraper/remotive.py
────────────────────────
Scrapes jobs from Remotive.com public API — completely FREE, no key needed.
Remotive lists remote tech jobs and has a JSON API endpoint.

API endpoint: https://remotive.com/api/remote-jobs?category=software-dev&limit=100

WHY REMOTIVE:
  - 100% free, no authentication
  - JSON API (no HTML parsing needed)
  - Good volume of ML/AI/Data roles
  - Includes salary data for many roles
  - Legitimate use — they have a public API
"""

import re
import logging
import requests
from datetime import datetime
from typing import List, Dict, Optional
from bs4 import BeautifulSoup

logger = logging.getLogger(__name__)

REMOTIVE_API = "https://remotive.com/api/remote-jobs"

# Categories to scrape from Remotive
CATEGORIES = [
    "software-dev",
    "data",
    "devops-sysadmin",
]

# Keywords to filter relevant ML/AI/Data jobs
ML_KEYWORDS = [
    "machine learning", "ml engineer", "data scientist", "ai engineer",
    "nlp", "deep learning", "computer vision", "data engineer",
    "mlops", "llm", "gen ai", "generative ai", "python",
]


def strip_html(html_text: str) -> str:
    """Remove HTML tags from job descriptions."""
    if not html_text:
        return ""
    soup = BeautifulSoup(html_text, "lxml")
    return soup.get_text(separator=" ", strip=True)


def parse_salary(salary_str: str) -> Dict:
    """
    Parse salary strings like '$120,000 - $180,000' or '120k-180k'.
    Returns {min, max, currency}.

    WHY PARSE SALARY:
        We want to correlate skills with salary ranges.
        "Does knowing LangChain pay more than just knowing Python?"
    """
    if not salary_str:
        return {"min": None, "max": None, "currency": None}

    currency = "USD"
    if "€" in salary_str or "EUR" in salary_str:
        currency = "EUR"
    elif "£" in salary_str or "GBP" in salary_str:
        currency = "GBP"

    # Find all numbers (handles 120,000 and 120k)
    numbers = re.findall(r"[\d,]+(?:k)?", salary_str.lower())
    parsed = []
    for n in numbers:
        n = n.replace(",", "")
        if n.endswith("k"):
            parsed.append(float(n[:-1]) * 1000)
        else:
            try:
                val = float(n)
                if val > 1000:   # skip small numbers like "3 years"
                    parsed.append(val)
            except ValueError:
                pass

    if len(parsed) >= 2:
        return {"min": min(parsed), "max": max(parsed), "currency": currency}
    elif len(parsed) == 1:
        return {"min": parsed[0], "max": parsed[0], "currency": currency}
    return {"min": None, "max": None, "currency": currency}


def classify_seniority(title: str, description: str = "") -> str:
    """
    Classify job seniority from title + description.

    WHY:
        Salary and skill requirements vary significantly by level.
        This lets us ask: "What extra skills do senior roles require vs mid-level?"
    """
    text = (title + " " + description[:500]).lower()

    if any(k in text for k in ["staff ", "principal ", "distinguished ", "vp of"]):
        return "staff"
    if any(k in text for k in ["senior", "sr.", "sr ", "lead", "head of"]):
        return "senior"
    if any(k in text for k in ["junior", "jr.", "jr ", "entry level", "entry-level",
                                 "graduate", "intern", "trainee"]):
        return "junior"
    return "mid"


def is_relevant(title: str, description: str = "") -> bool:
    """Filter for ML/Data/AI relevant roles."""
    text = (title + " " + description[:300]).lower()
    return any(kw in text for kw in ML_KEYWORDS)


def fetch_remotive(category: str = "software-dev", limit: int = 100) -> List[Dict]:
    """
    Fetch jobs from Remotive API for one category.
    Returns list of normalized job dicts ready for DB insertion.
    """
    url = f"{REMOTIVE_API}?category={category}&limit={limit}"
    logger.info(f"Fetching Remotive: {url}")

    try:
        resp = requests.get(url, timeout=15, headers={
            "User-Agent": "JobMarketAnalyzer/1.0 (portfolio project)"
        })
        resp.raise_for_status()
        data = resp.json()
    except requests.RequestException as e:
        logger.error(f"Remotive fetch failed: {e}")
        return []

    jobs = data.get("jobs", [])
    logger.info(f"  Got {len(jobs)} raw jobs from Remotive [{category}]")

    normalized = []
    for j in jobs:
        title = j.get("title", "")
        description_raw = j.get("description", "")
        description = strip_html(description_raw)

        if not is_relevant(title, description):
            continue

        salary_info = parse_salary(j.get("salary", ""))

        normalized.append({
            "external_id":     f"remotive_{j.get('id')}",
            "source":          "remotive",
            "url":             j.get("url"),
            "title":           title,
            "company":         j.get("company_name"),
            "location":        j.get("candidate_required_location", "Remote"),
            "remote":          True,                              # Remotive = all remote
            "description":     description,
            "description_raw": description_raw[:10000],          # cap size
            "salary_raw":      j.get("salary"),
            "salary_min":      salary_info["min"],
            "salary_max":      salary_info["max"],
            "salary_currency": salary_info["currency"],
            "category":        j.get("category"),
            "seniority":       classify_seniority(title, description),
            "job_type":        j.get("job_type", "full_time"),
            "posted_at":       _parse_date(j.get("publication_date")),
        })

    logger.info(f"  → {len(normalized)} relevant jobs after filtering")
    return normalized


def _parse_date(date_str: Optional[str]) -> Optional[datetime]:
    if not date_str:
        return None
    for fmt in ("%Y-%m-%dT%H:%M:%S", "%Y-%m-%d"):
        try:
            return datetime.strptime(date_str[:19], fmt)
        except ValueError:
            pass
    return None


def fetch_all_remotive(limit_per_category: int = 100) -> List[Dict]:
    """Fetch from all configured categories."""
    all_jobs = []
    for cat in CATEGORIES:
        jobs = fetch_remotive(cat, limit_per_category)
        all_jobs.extend(jobs)

    # Deduplicate by external_id
    seen = set()
    unique = []
    for j in all_jobs:
        if j["external_id"] not in seen:
            seen.add(j["external_id"])
            unique.append(j)

    logger.info(f"Total unique Remotive jobs: {len(unique)}")
    return unique
