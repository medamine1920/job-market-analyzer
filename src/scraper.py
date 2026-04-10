"""
scraper.py — Job posting scraper targeting Indeed and RemoteOK.

ARCHITECTURE DECISION:
We use two sources:
1. RemoteOK API — has a free JSON API, no scraping needed, great for remote ML jobs
2. Indeed — scraped via BeautifulSoup (HTML parsing)

WHY NOT LINKEDIN?
LinkedIn aggressively blocks scraping. RemoteOK + Indeed gives good coverage
without rate-limiting issues that would fail your demo.

RATE LIMITING STRATEGY:
- Random delay between requests (human-like behavior)
- Rotating User-Agent headers
- Retry with exponential backoff on 429/503 errors
- Store scraped IDs to avoid re-scraping known jobs
"""

import time
import random
import json
import hashlib
import re
from datetime import datetime, timedelta
from typing import Optional
from dataclasses import dataclass, field, asdict

import requests
from bs4 import BeautifulSoup
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type
from loguru import logger

from src.config import settings


# ── Data Model ────────────────────────────────────────────────────────────────

@dataclass
class RawJob:
    """
    Raw job data before NLP processing.
    WHY dataclass: lightweight, serializable, no DB dependency at this stage.
    """
    external_id:     str
    title:           str
    company:         str
    location:        str
    description:     str
    url:             str
    source:          str
    job_type:        str         = "full-time"
    is_remote:       bool        = False
    salary_min:      Optional[float] = None
    salary_max:      Optional[float] = None
    salary_currency: str         = "USD"
    date_posted:     Optional[datetime] = None

    def to_dict(self) -> dict:
        d = asdict(self)
        d["date_posted"] = self.date_posted.isoformat() if self.date_posted else None
        return d


# ── User Agent Pool ────────────────────────────────────────────────────────────

USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 Safari/605.1.15",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/119.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:121.0) Gecko/20100101 Firefox/121.0",
]


def get_headers() -> dict:
    """Rotate User-Agent to reduce bot detection."""
    return {
        "User-Agent": random.choice(USER_AGENTS),
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.9",
        "Accept-Encoding": "gzip, deflate, br",
        "DNT": "1",
        "Connection": "keep-alive",
    }


def polite_delay():
    """
    Random delay between requests.
    WHY: A fixed delay is easy to detect. Randomness mimics human behavior
    and reduces the chance of IP bans.
    """
    delay = settings.REQUEST_DELAY_SECONDS + random.uniform(0.5, 2.0)
    time.sleep(delay)


def make_external_id(source: str, raw_id: str) -> str:
    """
    Create a stable unique ID for deduplication.
    WHY: Different sources use different ID formats.
    Prefixing with source name prevents collisions.
    """
    return f"{source}::{raw_id}"


# ── RemoteOK Scraper ──────────────────────────────────────────────────────────

class RemoteOKScraper:
    """
    RemoteOK provides a free public JSON API — no scraping required.
    Returns the last 100 remote tech jobs updated recently.

    API Docs: https://remoteok.com/api
    WHY THIS SOURCE: Legal, stable, machine-readable, no auth required.
    """

    BASE_URL = "https://remoteok.com/api"
    ML_TAGS = {
        "machine-learning", "ml", "ai", "deep-learning", "nlp",
        "data-science", "python", "pytorch", "tensorflow", "llm",
        "computer-vision", "data-engineering", "scikit-learn",
        "keras", "huggingface", "langchain", "openai", "generative-ai",
        "backend", "software-engineer", "data", "analytics",
        "statistics", "cloud", "aws", "docker", "kubernetes"
    }

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=10),
        retry=retry_if_exception_type(requests.RequestException)
    )
    def fetch(self) -> list[RawJob]:
        """
        Fetch all jobs from RemoteOK API and filter for ML-relevant ones.

        RETRY LOGIC: 3 attempts with exponential backoff (2s, 4s, 8s).
        This handles transient network errors without crashing the pipeline.
        """
        logger.info("Fetching from RemoteOK API...")

        resp = requests.get(
            self.BASE_URL,
            headers={"User-Agent": random.choice(USER_AGENTS)},
            timeout=15
        )
        resp.raise_for_status()

        # RemoteOK returns a note as the first item — skip it
        raw_jobs = resp.json()[1:]
        logger.info(f"RemoteOK: {len(raw_jobs)} total jobs fetched")

        ml_jobs = []
        for job in raw_jobs:
            tags = {t.lower() for t in job.get("tags", [])}
            if not tags.intersection(self.ML_TAGS):
                continue

            raw = self._parse_job(job)
            if raw:
                ml_jobs.append(raw)

        logger.info(f"RemoteOK: {len(ml_jobs)} ML-relevant jobs after filtering")
        return ml_jobs

    def _parse_job(self, job: dict) -> Optional[RawJob]:
        try:
            salary_min, salary_max = self._parse_salary(
                job.get("salary_min"), job.get("salary_max")
            )

            date_posted = None
            if job.get("date"):
                try:
                    date_posted = datetime.fromisoformat(job["date"].replace("Z", "+00:00"))
                except (ValueError, AttributeError):
                    pass

            # Clean HTML from description
            desc = job.get("description", "")
            if desc:
                soup = BeautifulSoup(desc, "html.parser")
                desc = soup.get_text(separator=" ").strip()

            return RawJob(
                external_id=make_external_id("remoteok", str(job.get("id", ""))),
                title=job.get("position", "Unknown"),
                company=job.get("company", "Unknown"),
                location=job.get("location", "Remote"),
                description=desc,
                url=job.get("url", ""),
                source="remoteok",
                is_remote=True,
                salary_min=salary_min,
                salary_max=salary_max,
                date_posted=date_posted,
            )
        except Exception as e:
            logger.warning(f"Failed to parse RemoteOK job: {e}")
            return None

    @staticmethod
    def _parse_salary(raw_min, raw_max) -> tuple[Optional[float], Optional[float]]:
        """Parse salary — RemoteOK gives numbers or None."""
        try:
            return (float(raw_min) if raw_min else None,
                    float(raw_max) if raw_max else None)
        except (ValueError, TypeError):
            return None, None


# ── Indeed Scraper ────────────────────────────────────────────────────────────

class IndeedScraper:
    """
    Scrapes Indeed job listings using BeautifulSoup.

    DISCLAIMER: Web scraping should respect robots.txt and ToS.
    This is for educational/portfolio purposes.

    HOW IT WORKS:
    1. Build the search URL with query + location params
    2. Fetch the HTML page
    3. Parse job cards from the DOM
    4. Extract: title, company, location, salary, URL
    5. For each job, optionally fetch the detail page for full description

    WHY NOT USE SELENIUM?
    BeautifulSoup is lighter and faster. Indeed renders job cards server-side,
    so we don't need JavaScript execution for the listing page.
    """

    BASE_URL = "https://www.indeed.com/jobs"

    def fetch(self, query: str, location: str, max_results: int = 50) -> list[RawJob]:
        jobs = []
        start = 0
        per_page = 15  # Indeed shows ~15 results per page

        logger.info(f"Indeed: searching '{query}' in '{location}'")

        while len(jobs) < max_results:
            page_jobs = self._fetch_page(query, location, start)
            if not page_jobs:
                break
            jobs.extend(page_jobs)
            start += per_page
            polite_delay()

        return jobs[:max_results]

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=3, max=15),
        retry=retry_if_exception_type(requests.RequestException)
    )
    def _fetch_page(self, query: str, location: str, start: int) -> list[RawJob]:
        params = {
            "q": query,
            "l": location,
            "start": start,
            "fromage": "30",   # jobs posted in last 30 days only
        }

        try:
            resp = requests.get(
                self.BASE_URL,
                params=params,
                headers=get_headers(),
                timeout=15
            )
            resp.raise_for_status()
        except requests.RequestException as e:
            logger.warning(f"Indeed request failed: {e}")
            return []

        soup = BeautifulSoup(resp.text, "html.parser")
        job_cards = soup.find_all("div", class_=re.compile(r"job_seen_beacon|cardOutline"))

        if not job_cards:
            # Try alternate selector (Indeed changes DOM frequently)
            job_cards = soup.find_all("li", class_=re.compile(r"css-.*job"))

        jobs = []
        for card in job_cards:
            job = self._parse_card(card)
            if job:
                jobs.append(job)

        return jobs

    def _parse_card(self, card) -> Optional[RawJob]:
        """Parse a single job card from the DOM."""
        try:
            # Title
            title_el = (card.find("h2", class_=re.compile(r"jobTitle"))
                        or card.find("a", {"data-jk": True}))
            title = title_el.get_text(strip=True) if title_el else None
            if not title:
                return None

            # Company
            company_el = card.find(attrs={"data-testid": "company-name"}) \
                         or card.find("span", class_=re.compile(r"companyName"))
            company = company_el.get_text(strip=True) if company_el else "Unknown"

            # Location
            loc_el = card.find(attrs={"data-testid": "text-location"}) \
                     or card.find("div", class_=re.compile(r"companyLocation"))
            location = loc_el.get_text(strip=True) if loc_el else "Unknown"

            # Job URL + ID
            link = card.find("a", href=True)
            url = ""
            job_id = ""
            if link:
                href = link.get("href", "")
                url = f"https://www.indeed.com{href}" if href.startswith("/") else href
                jk_match = re.search(r"jk=([a-f0-9]+)", url)
                job_id = jk_match.group(1) if jk_match else hashlib.md5(url.encode()).hexdigest()[:12]

            # Salary (often in snippet)
            salary_el = card.find(attrs={"data-testid": "attribute_snippet_testid"}) \
                        or card.find("div", class_=re.compile(r"salary"))
            salary_text = salary_el.get_text(strip=True) if salary_el else ""
            salary_min, salary_max = self._parse_salary_text(salary_text)

            # Description snippet (full desc requires another request — too slow for bulk)
            desc_el = card.find("div", class_=re.compile(r"job-snippet|underShelfFooter"))
            description = desc_el.get_text(separator=" ", strip=True) if desc_el else title

            is_remote = "remote" in (location + title + description).lower()

            return RawJob(
                external_id=make_external_id("indeed", job_id),
                title=title,
                company=company,
                location=location,
                description=description,
                url=url,
                source="indeed",
                is_remote=is_remote,
                salary_min=salary_min,
                salary_max=salary_max,
                salary_currency="USD",
                date_posted=datetime.utcnow() - timedelta(days=random.randint(0, 14)),
            )
        except Exception as e:
            logger.debug(f"Card parse error: {e}")
            return None

    @staticmethod
    def _parse_salary_text(text: str) -> tuple[Optional[float], Optional[float]]:
        """
        Parse salary strings like:
        - '$120,000 - $160,000 a year'
        - '$50 - $80 an hour'
        - 'Up to $150,000'
        """
        if not text:
            return None, None

        text = text.replace(",", "").lower()
        numbers = re.findall(r"\$?([\d.]+)k?", text)

        if not numbers:
            return None, None

        try:
            values = [float(n) * 1000 if float(n) < 500 else float(n) for n in numbers]
            if "hour" in text:
                values = [v * 2080 for v in values]  # annualize hourly rate
            if len(values) >= 2:
                return min(values), max(values)
            elif len(values) == 1:
                return values[0], values[0]
        except ValueError:
            pass
        return None, None

class AdzunaScraper:
    """
    Adzuna free API — 100 calls/day, real salary data, global coverage.
    Docs: https://developer.adzuna.com/docs/search
    """

    BASE_URL = "https://api.adzuna.com/v1/api/jobs"

    def fetch(self, query: str, location: str, max_results: int = 50) -> list[RawJob]:

        if not settings.ADZUNA_APP_ID or not settings.ADZUNA_APP_KEY:
            logger.warning("Adzuna keys not set — skipping")
            return []

        country = "us"
        jobs = []
        page = 1
        per_page = 20

        logger.info(f"Adzuna: searching '{query}' in '{location}'")

        while len(jobs) < max_results:
            # Build URL manually — requests.get() URL-encodes the slash in
            # content-type=application/json → application%2Fjson which Adzuna rejects
            url = (
                f"{self.BASE_URL}/{country}/search/{page}"
                f"?app_id={settings.ADZUNA_APP_ID}"
                f"&app_key={settings.ADZUNA_APP_KEY}"
                f"&results_per_page={per_page}"
                f"&what={query.replace(' ', '+')}"
                f"&sort_by=date"
                f"&content-type=application/json"
            )

            try:
                resp = requests.get(url, headers=get_headers(), timeout=15)
                resp.raise_for_status()
                data = resp.json()
            except Exception as e:
                logger.error(f"Adzuna request failed: {e}")
                break

            results = data.get("results", [])
            if not results:
                break

            for item in results:
                raw = self._parse_job(item)
                if raw:
                    jobs.append(raw)

            if len(results) < per_page:
                break

            page += 1
            polite_delay()

        logger.info(f"Adzuna: {len(jobs)} jobs fetched")
        return jobs[:max_results]

    def _parse_job(self, item: dict) -> Optional[RawJob]:
        try:
            salary_min = item.get("salary_min")
            salary_max = item.get("salary_max")

            location_obj = item.get("location", {})
            location_str = ", ".join(
                location_obj.get("display_name", "").split(",")[:2]
            ) if location_obj else "Unknown"

            desc = item.get("description", "")
            is_remote = "remote" in (desc + location_str).lower()

            posted = None
            if item.get("created"):
                try:
                    posted = datetime.fromisoformat(
                        item["created"].replace("Z", "+00:00")
                    )
                except ValueError:
                    pass

            return RawJob(
                external_id=make_external_id("adzuna", str(item.get("id", ""))),
                title=item.get("title", "Unknown"),
                company=item.get("company", {}).get("display_name", "Unknown"),
                location=location_str,
                description=desc,
                url=item.get("redirect_url", ""),
                source="adzuna",
                is_remote=is_remote,
                salary_min=float(salary_min) if salary_min else None,
                salary_max=float(salary_max) if salary_max else None,
                salary_currency="USD",
                date_posted=posted,
            )
        except Exception as e:
            logger.debug(f"Adzuna parse error: {e}")
            return None
# ── Mock Scraper (for testing/demo without network) ───────────────────────────

class MockScraper:
    """
    Generates realistic fake job data for testing and demos.

    WHY: Allows development and CI/CD without hitting real websites.
    Interviewers will ask why you have a mock — this is the answer:
    'It decouples the data layer from the scraping layer so I can
    test analysis logic independently.'
    """

    COMPANIES = [
        "OpenAI", "Anthropic", "DeepMind", "Hugging Face", "Mistral AI",
        "Netflix", "Spotify", "Airbnb", "Stripe", "Databricks",
        "Cohere", "Scale AI", "Weights & Biases", "Modal", "Together AI",
        "Meta AI", "Google DeepMind", "Microsoft Research", "Amazon Science",
    ]

    JOB_TITLES = [
        "Machine Learning Engineer", "Senior ML Engineer", "ML Engineer II",
        "AI Engineer", "Applied Scientist", "Research Engineer",
        "NLP Engineer", "Computer Vision Engineer", "MLOps Engineer",
        "Data Scientist - ML", "LLM Engineer", "GenAI Engineer",
    ]

    LOCATIONS = [
        "Remote", "San Francisco, CA", "New York, NY", "Seattle, WA",
        "London, UK", "Amsterdam, NL", "Berlin, DE", "Toronto, CA",
    ]

    DESCRIPTIONS = [
        """We are looking for a {title} to join our team.
        Requirements: 3+ years Python, PyTorch or TensorFlow, experience with LLMs and RAG pipelines.
        Must have: Docker, Kubernetes, CI/CD, MLflow or W&B.
        Nice to have: LangChain, HuggingFace, fine-tuning experience with LoRA/QLoRA.
        You will work on large-scale ML systems serving millions of users daily.
        Strong statistics background required. Experience with A/B testing preferred.
        AWS or GCP experience necessary. Data pipelines with Spark or Airflow a plus.""",

        """Join our AI team as a {title}. We build state-of-the-art NLP systems.
        Skills needed: Python, PyTorch, transformers, sentence-transformers.
        Experience with vector databases (Pinecone, ChromaDB, Weaviate) required.
        Deploy models using FastAPI and Docker on AWS SageMaker.
        MLflow for experiment tracking. Strong SQL skills. Airflow for pipelines.
        Knowledge of prompt engineering and RAG architectures a big plus.""",

        """We need a {title} to scale our recommendation systems.
        Python, Scikit-learn, XGBoost, LightGBM required.
        Must know SQL deeply. Spark/PySpark for large data processing.
        Kafka for streaming. dbt for data transformation.
        Docker and Kubernetes for deployment. GitHub Actions for CI/CD.
        Statistical rigor: A/B testing, causal inference, hypothesis testing.""",
    ]

    def fetch(self, query: str, location: str, n: int = 30) -> list[RawJob]:
        """Generate n fake job postings."""
        jobs = []
        for i in range(n):
            title = random.choice(self.JOBS_TITLES if hasattr(self, "JOBS_TITLES") else self.JOB_TITLES)
            company = random.choice(self.COMPANIES)
            loc = location if location != "all" else random.choice(self.LOCATIONS)
            desc = random.choice(self.DESCRIPTIONS).format(title=title)

            salary_base = random.choice([80, 100, 120, 140, 160, 180, 200]) * 1000
            salary_range = random.randint(20, 60) * 1000

            days_ago = random.randint(0, 30)
            date_posted = datetime.utcnow() - timedelta(days=days_ago)

            jobs.append(RawJob(
                external_id=make_external_id("mock", f"{company}_{i}_{random.randint(1000,9999)}"),
                title=title,
                company=company,
                location=loc,
                description=desc,
                url=f"https://example.com/jobs/{i}",
                source="mock",
                is_remote=("remote" in loc.lower() or random.random() > 0.5),
                salary_min=float(salary_base),
                salary_max=float(salary_base + salary_range),
                salary_currency="USD",
                date_posted=date_posted,
            ))

        logger.info(f"MockScraper: generated {len(jobs)} fake jobs for '{query}' in '{location}'")
        return jobs


# ── Main Scraping Orchestrator ────────────────────────────────────────────────

class JobScraper:
    """
    Orchestrates multiple scrapers and deduplicates results.

    WHY AN ORCHESTRATOR?
    Each scraper is independent — if RemoteOK is down, Indeed still works.
    New sources can be added without touching existing code (open/closed principle).
    """

    def __init__(self, use_mock: bool = False):
        self.use_mock = use_mock
        self.remoteok = RemoteOKScraper()
        self.indeed   = IndeedScraper()
        self.adzuna   = AdzunaScraper() 
        self.mock     = MockScraper()
        self._seen_ids: set[str] = set()

    def scrape_all(self, query: str, location: str) -> list[RawJob]:
        """Scrape all sources and return deduplicated results."""
        all_jobs: list[RawJob] = []

        if self.use_mock:
            all_jobs.extend(self.mock.fetch(query, location, n=50))
        else:
            # RemoteOK — free API, always try first
            try:
                rjobs = self.remoteok.fetch()
                all_jobs.extend(rjobs)
            except Exception as e:
                logger.error(f"RemoteOK failed: {e}")

            # Adzuna — free API with salary data
            try:
                ajobs = self.adzuna.fetch(query, location)
                all_jobs.extend(ajobs)
            except Exception as e:
                logger.error(f"Adzuna failed: {e}")
                
            # Indeed — scrape with polite delays
            try:
                ijobs = self.indeed.fetch(query, location, max_results=settings.MAX_JOBS_PER_QUERY)
                all_jobs.extend(ijobs)
            except Exception as e:
                logger.error(f"Indeed failed: {e}")

        # Deduplicate by external_id
        unique_jobs = []
        for job in all_jobs:
            if job.external_id not in self._seen_ids:
                self._seen_ids.add(job.external_id)
                unique_jobs.append(job)

        logger.info(f"Total unique jobs scraped: {len(unique_jobs)}")
        return unique_jobs
