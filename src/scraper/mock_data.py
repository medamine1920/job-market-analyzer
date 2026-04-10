"""
src/scraper/mock_data.py
─────────────────────────
Generates realistic mock job postings for development and demos.
Use this when you can't hit the live API (offline, rate-limited, CI/CD).

WHY MOCK DATA:
  - Lets you build and test the full pipeline without internet
  - Makes demos reproducible — same data every time
  - Tests your NLP on controlled inputs you know the expected output for
  - CI/CD pipelines don't hit external APIs
"""

import random
from datetime import datetime, timedelta
from typing import List, Dict


COMPANIES = [
    "DeepMind", "OpenAI", "Anthropic", "Mistral AI", "Cohere",
    "HuggingFace", "Scale AI", "Weights & Biases", "Databricks",
    "Snowflake", "MongoDB", "Stripe", "Spotify", "Netflix",
    "Airbnb", "Uber", "Meta AI", "Google DeepMind", "Microsoft Research",
    "Amazon Science", "Apple ML", "NVIDIA AI", "Stability AI",
]

JOB_TEMPLATES = [
    {
        "title_templates": ["Senior ML Engineer", "Staff ML Engineer", "Lead ML Engineer"],
        "seniority": "senior",
        "salary_range": (150000, 250000),
        "description_template": """
We are looking for a {seniority} Machine Learning Engineer to join our growing AI team.

You will design and maintain production ML systems at scale, working closely with
research and product teams to ship models that impact millions of users.

Requirements:
- 5+ years of experience in machine learning or related fields
- Strong Python programming skills
- Experience with PyTorch or TensorFlow
- Knowledge of LLMs, RAG systems, and LangChain or LlamaIndex
- Vector database experience (Pinecone, ChromaDB, Weaviate)
- MLflow or Weights & Biases for experiment tracking
- Docker and Kubernetes for model deployment
- AWS or GCP for cloud infrastructure
- Experience fine-tuning models (LoRA, QLoRA, PEFT)
- FastAPI for model serving
- Strong understanding of deep learning architectures (transformers, BERT, GPT)

Nice to have:
- Apache Spark or Databricks experience
- CI/CD pipeline experience (GitHub Actions, Jenkins)
- NLP and natural language processing background
- Computer vision experience

We offer competitive salary, equity, and remote work options.
""",
    },
    {
        "title_templates": ["ML Engineer", "Machine Learning Engineer", "AI Engineer"],
        "seniority": "mid",
        "salary_range": (100000, 160000),
        "description_template": """
Join our data science team as a Machine Learning Engineer.

As an ML Engineer, you will build and deploy ML pipelines, work on NLP and computer
vision projects, and collaborate with data scientists to productionize models.

Required skills:
- Python (3+ years)
- Scikit-learn, XGBoost, or LightGBM
- TensorFlow or PyTorch
- SQL and data pipeline development
- Docker for containerization
- Git and version control
- REST API development with FastAPI or Flask

Experience with:
- Natural Language Processing (text classification, NER, sentiment analysis)
- Feature engineering and model evaluation
- Cloud platforms (AWS, GCP, or Azure)
- Jupyter notebooks and experiment tracking

Bonus:
- LLM experience and prompt engineering
- Hugging Face transformers
- MLflow for model registry
- Apache Airflow or dbt
""",
    },
    {
        "title_templates": ["Junior ML Engineer", "ML Engineer - Entry Level", "Graduate ML Engineer"],
        "seniority": "junior",
        "salary_range": (70000, 110000),
        "description_template": """
We're hiring a Junior Machine Learning Engineer to join our team.

This is a great opportunity to work on real ML projects and grow your skills
in a supportive, learning-focused environment.

What we're looking for:
- Python fundamentals
- Basic understanding of machine learning algorithms
- Familiarity with Scikit-learn or similar library
- SQL knowledge
- Jupyter notebooks experience
- Git basics

We'll teach you:
- PyTorch for deep learning
- MLflow for experiment tracking
- Docker for deployment
- Our internal ML platform

Nice to have:
- Personal projects or Kaggle experience
- NLP or computer vision projects
- FastAPI or similar framework
""",
    },
    {
        "title_templates": ["MLOps Engineer", "ML Infrastructure Engineer", "Platform ML Engineer"],
        "seniority": "senior",
        "salary_range": (140000, 220000),
        "description_template": """
We need an MLOps Engineer to build and maintain our ML infrastructure.

You will own the full ML lifecycle — from experiment tracking to production monitoring.

Core responsibilities:
- Build and maintain ML pipelines using Apache Airflow or Prefect
- Container orchestration with Kubernetes and Docker
- Set up MLflow or Weights & Biases for experiment tracking
- Implement model monitoring for drift detection
- CI/CD pipelines for model deployment (GitHub Actions)
- Manage cloud infrastructure on AWS or GCP with Terraform
- Build feature stores and data versioning with DVC

Required:
- Strong Python skills
- Kubernetes and Docker expertise
- AWS or GCP experience (SageMaker, Vertex AI)
- Infrastructure as Code (Terraform, Pulumi)
- Bash scripting and Linux administration

Nice to have:
- Experience with Databricks or Spark
- Triton inference server
- Grafana and Prometheus for monitoring
""",
    },
    {
        "title_templates": ["NLP Engineer", "NLP / ML Engineer", "Senior NLP Engineer"],
        "seniority": "senior",
        "salary_range": (130000, 200000),
        "description_template": """
Join our NLP team to build next-generation language understanding systems.

You will work on large-scale NLP problems including text classification,
named entity recognition, and building LLM-powered products.

Required:
- Python (5+ years)
- Deep NLP expertise: tokenization, transformers, BERT, GPT architectures
- Hugging Face transformers library
- PyTorch for model training and fine-tuning
- LLM experience: RAG, LangChain, prompt engineering
- Vector databases: Pinecone, ChromaDB, or Weaviate
- Model fine-tuning: LoRA, QLoRA, RLHF

Strong plus:
- LlamaIndex for document Q&A systems
- FastAPI for serving NLP models
- Experience with multilingual NLP
- spaCy, NLTK knowledge
- Distributed training with DeepSpeed or FSDP
""",
    },
    {
        "title_templates": ["Data Scientist - ML", "Applied Scientist", "Research Scientist ML"],
        "seniority": "mid",
        "salary_range": (110000, 180000),
        "description_template": """
We are looking for a Data Scientist with strong ML engineering skills.

You will run experiments, build predictive models, and work with engineers
to deploy your work to production.

Required:
- Python and R
- Statistical modeling and A/B testing
- Scikit-learn, XGBoost, LightGBM
- SQL (PostgreSQL, BigQuery, or Redshift)
- Pandas, NumPy for data manipulation
- Matplotlib, Plotly for visualization
- Machine learning fundamentals (classification, regression, clustering)

Engineering skills:
- Docker basics
- MLflow for experiment tracking
- Git workflow
- FastAPI or Flask for prototyping

Data infrastructure:
- BigQuery or Snowflake
- Apache Spark basics
- dbt for transformations
""",
    },
]

LOCATIONS = [
    "Remote", "Remote (US)", "Remote (Europe)", "San Francisco, CA",
    "New York, NY", "London, UK", "Berlin, Germany", "Toronto, Canada",
    "Amsterdam, Netherlands", "Paris, France", "Singapore",
]


def generate_mock_jobs(n: int = 200) -> List[Dict]:
    """Generate N realistic mock job postings."""
    jobs = []
    now = datetime.utcnow()

    for i in range(n):
        template = random.choice(JOB_TEMPLATES)
        company = random.choice(COMPANIES)
        title = random.choice(template["title_templates"])
        location = random.choice(LOCATIONS)
        sal_min, sal_max = template["salary_range"]
        sal_min = random.randint(sal_min, sal_max - 20000)
        sal_max = sal_min + random.randint(20000, 60000)

        description = template["description_template"].format(
            seniority=template["seniority"],
            company=company,
        )

        # Random posted date within last 30 days
        posted_ago = timedelta(days=random.randint(0, 30),
                               hours=random.randint(0, 23))

        jobs.append({
            "external_id":     f"mock_{i:06d}",
            "source":          "mock",
            "url":             f"https://example.com/jobs/{i}",
            "title":           title,
            "company":         company,
            "location":        location,
            "remote":          "remote" in location.lower(),
            "description":     description.strip(),
            "description_raw": description.strip(),
            "salary_raw":      f"${sal_min:,} - ${sal_max:,}",
            "salary_min":      float(sal_min),
            "salary_max":      float(sal_max),
            "salary_currency": "USD",
            "category":        "Machine Learning",
            "seniority":       template["seniority"],
            "job_type":        "full_time",
            "posted_at":       now - posted_ago,
        })

    return jobs
