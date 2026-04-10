"""
skills_taxonomy.py — Master list of ML/AI skills with categories and aliases.

WHY A STATIC TAXONOMY?
Regex + a controlled vocabulary beats NER alone for skill extraction because:
1. Skills are short, ambiguous tokens ("R", "Go", "C") that NER misclassifies
2. We need normalized names (pytorch → PyTorch) for consistent counting
3. We own the signal — no model hallucinations

HOW IT WORKS:
Each skill has a canonical name, category, and list of aliases/variants.
The extractor builds a regex from all aliases and maps matches → canonical name.
"""

SKILLS_TAXONOMY = {
    # ── Programming Languages ──────────────────────────────────────────────
    "Python": {
        "category": "language",
        "aliases": ["python", "python3", "python 3", "py"],
        "weight": 1.0,
    },
    "R": {
        "category": "language",
        "aliases": [r"\bR\b", "r programming", "r language"],
        "weight": 0.8,
    },
    "SQL": {
        "category": "language",
        "aliases": ["sql", "mysql", "postgresql", "postgres", "sqlite", "t-sql", "pl/sql"],
        "weight": 0.9,
    },
    "Scala": {
        "category": "language",
        "aliases": ["scala"],
        "weight": 0.7,
    },
    "Java": {
        "category": "language",
        "aliases": ["java"],
        "weight": 0.6,
    },
    "C++": {
        "category": "language",
        "aliases": ["c\\+\\+", "cpp", "c plus plus"],
        "weight": 0.7,
    },
    "Julia": {
        "category": "language",
        "aliases": ["julia"],
        "weight": 0.5,
    },
    "Rust": {
        "category": "language",
        "aliases": ["rust", "rust-lang"],
        "weight": 0.5,
    },

    # ── ML Frameworks ──────────────────────────────────────────────────────
    "PyTorch": {
        "category": "framework",
        "aliases": ["pytorch", "torch", "py torch"],
        "weight": 1.0,
    },
    "TensorFlow": {
        "category": "framework",
        "aliases": ["tensorflow", "tensor flow", "tf", "tensorflow 2"],
        "weight": 0.9,
    },
    "Keras": {
        "category": "framework",
        "aliases": ["keras"],
        "weight": 0.8,
    },
    "JAX": {
        "category": "framework",
        "aliases": ["jax", "google jax"],
        "weight": 0.7,
    },
    "Scikit-learn": {
        "category": "framework",
        "aliases": ["scikit-learn", "sklearn", "scikit learn"],
        "weight": 0.9,
    },
    "XGBoost": {
        "category": "framework",
        "aliases": ["xgboost", "xgb", "xg boost"],
        "weight": 0.8,
    },
    "LightGBM": {
        "category": "framework",
        "aliases": ["lightgbm", "lgbm", "light gbm"],
        "weight": 0.7,
    },

    # ── LLM / GenAI ────────────────────────────────────────────────────────
    "LangChain": {
        "category": "llm_framework",
        "aliases": ["langchain", "lang chain"],
        "weight": 1.0,
    },
    "LlamaIndex": {
        "category": "llm_framework",
        "aliases": ["llamaindex", "llama index", "gpt index"],
        "weight": 0.9,
    },
    "RAG": {
        "category": "llm_technique",
        "aliases": ["rag", "retrieval augmented generation", "retrieval-augmented"],
        "weight": 1.0,
    },
    "Fine-tuning": {
        "category": "llm_technique",
        "aliases": ["fine-tuning", "fine tuning", "finetuning", "lora", "qlora", "peft"],
        "weight": 1.0,
    },
    "Prompt Engineering": {
        "category": "llm_technique",
        "aliases": ["prompt engineering", "prompt design", "few-shot", "zero-shot", "chain of thought"],
        "weight": 0.9,
    },
    "HuggingFace": {
        "category": "llm_tool",
        "aliases": ["huggingface", "hugging face", "transformers library"],
        "weight": 1.0,
    },
    "OpenAI API": {
        "category": "llm_tool",
        "aliases": ["openai", "gpt-4", "gpt4", "chatgpt api", "openai api"],
        "weight": 0.9,
    },

    # ── MLOps & Infrastructure ─────────────────────────────────────────────
    "MLflow": {
        "category": "mlops",
        "aliases": ["mlflow", "ml flow"],
        "weight": 0.9,
    },
    "Kubeflow": {
        "category": "mlops",
        "aliases": ["kubeflow"],
        "weight": 0.8,
    },
    "Airflow": {
        "category": "mlops",
        "aliases": ["airflow", "apache airflow"],
        "weight": 0.9,
    },
    "Docker": {
        "category": "devops",
        "aliases": ["docker", "dockerfile", "docker container"],
        "weight": 1.0,
    },
    "Kubernetes": {
        "category": "devops",
        "aliases": ["kubernetes", "k8s", "kubectl"],
        "weight": 0.9,
    },
    "CI/CD": {
        "category": "devops",
        "aliases": ["ci/cd", "cicd", "github actions", "gitlab ci", "jenkins"],
        "weight": 0.8,
    },

    # ── Cloud ──────────────────────────────────────────────────────────────
    "AWS": {
        "category": "cloud",
        "aliases": ["aws", "amazon web services", "sagemaker", "ec2", "s3", "lambda"],
        "weight": 1.0,
    },
    "GCP": {
        "category": "cloud",
        "aliases": ["gcp", "google cloud", "google cloud platform", "vertex ai", "bigquery"],
        "weight": 0.9,
    },
    "Azure": {
        "category": "cloud",
        "aliases": ["azure", "microsoft azure", "azure ml"],
        "weight": 0.8,
    },

    # ── Data Engineering ───────────────────────────────────────────────────
    "Spark": {
        "category": "data_engineering",
        "aliases": ["spark", "apache spark", "pyspark"],
        "weight": 0.9,
    },
    "Kafka": {
        "category": "data_engineering",
        "aliases": ["kafka", "apache kafka"],
        "weight": 0.8,
    },
    "dbt": {
        "category": "data_engineering",
        "aliases": ["dbt", "data build tool"],
        "weight": 0.8,
    },

    # ── Vector Databases ───────────────────────────────────────────────────
    "Pinecone": {
        "category": "vector_db",
        "aliases": ["pinecone"],
        "weight": 0.9,
    },
    "ChromaDB": {
        "category": "vector_db",
        "aliases": ["chromadb", "chroma"],
        "weight": 0.8,
    },
    "Weaviate": {
        "category": "vector_db",
        "aliases": ["weaviate"],
        "weight": 0.7,
    },
    "Qdrant": {
        "category": "vector_db",
        "aliases": ["qdrant"],
        "weight": 0.7,
    },

    # ── Statistical / Math ─────────────────────────────────────────────────
    "Statistics": {
        "category": "fundamentals",
        "aliases": ["statistics", "statistical modeling", "bayesian", "hypothesis testing", "a/b testing"],
        "weight": 0.9,
    },
    "Linear Algebra": {
        "category": "fundamentals",
        "aliases": ["linear algebra", "matrix operations", "linear regression"],
        "weight": 0.7,
    },

    # ── Soft Skills ────────────────────────────────────────────────────────
    "Communication": {
        "category": "soft_skill",
        "aliases": ["communication", "stakeholder management", "data storytelling", "presentation"],
        "weight": 0.6,
    },
    "Research": {
        "category": "soft_skill",
        "aliases": ["research", "publications", "arxiv", "academic research"],
        "weight": 0.7,
    },
}


def get_all_skills() -> dict:
    return SKILLS_TAXONOMY


def get_skills_by_category(category: str) -> dict:
    return {k: v for k, v in SKILLS_TAXONOMY.items() if v["category"] == category}


def get_categories() -> list[str]:
    return list(set(v["category"] for v in SKILLS_TAXONOMY.values()))
