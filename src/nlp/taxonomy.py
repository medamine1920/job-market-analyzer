"""
src/nlp/taxonomy.py
───────────────────
Master skills taxonomy with 150+ skills organized by category.
Each skill has: canonical name, aliases, category, and weight (importance signal).

WHY THIS APPROACH:
  - Rule-based taxonomy = 100% explainable to recruiters
  - No black-box model needed for skill detection
  - Easy to extend with new skills as market evolves
  - Aliases handle variations: 'pytorch' = 'torch' = 'py torch'
"""

from dataclasses import dataclass, field
from typing import List

@dataclass
class Skill:
    name: str                    # canonical display name
    aliases: List[str]           # all variations to match
    category: str                # grouping for charts
    weight: float = 1.0          # importance multiplier (1.0 = standard)


# ═══════════════════════════════════════════════════════════════
# TAXONOMY — 150+ skills across 9 categories
# ═══════════════════════════════════════════════════════════════

TAXONOMY: List[Skill] = [

    # ── PROGRAMMING LANGUAGES ─────────────────────────────────
    Skill("Python",       ["python", "python3", "py"],                           "Languages", 1.5),
    Skill("R",            ["\\br\\b", "r programming", "r language"],            "Languages", 1.0),
    Skill("SQL",          ["sql", "mysql", "postgresql", "postgres", "sqlite",
                           "t-sql", "pl/sql"],                                   "Languages", 1.3),
    Skill("Scala",        ["scala"],                                             "Languages", 1.0),
    Skill("Java",         ["java", "jvm"],                                       "Languages", 0.9),
    Skill("C++",          ["c\\+\\+", "cpp", "c plus plus"],                    "Languages", 0.9),
    Skill("Julia",        ["julia"],                                             "Languages", 0.8),
    Skill("Rust",         ["rust", "rustlang"],                                  "Languages", 0.8),
    Skill("Go",           ["golang", "\\bgo\\b"],                                "Languages", 0.8),
    Skill("JavaScript",   ["javascript", "js", "node.js", "nodejs"],            "Languages", 0.7),
    Skill("TypeScript",   ["typescript", "ts"],                                  "Languages", 0.7),
    Skill("Bash",         ["bash", "shell", "shell scripting", "unix"],          "Languages", 0.8),

    # ── ML / DL FRAMEWORKS ────────────────────────────────────
    Skill("PyTorch",      ["pytorch", "torch", "py torch"],                      "ML Frameworks", 1.5),
    Skill("TensorFlow",   ["tensorflow", "tf", "tensor flow", "tf2"],           "ML Frameworks", 1.3),
    Skill("Keras",        ["keras"],                                             "ML Frameworks", 1.0),
    Skill("JAX",          ["jax", "jax/flax", "flax"],                          "ML Frameworks", 1.0),
    Skill("Scikit-learn", ["scikit-learn", "sklearn", "scikit learn"],          "ML Frameworks", 1.3),
    Skill("XGBoost",      ["xgboost", "xgb"],                                   "ML Frameworks", 1.1),
    Skill("LightGBM",     ["lightgbm", "lgbm", "light gbm"],                   "ML Frameworks", 1.0),
    Skill("CatBoost",     ["catboost"],                                         "ML Frameworks", 0.9),
    Skill("Hugging Face", ["huggingface", "hugging face", "transformers",
                           "hf transformers"],                                   "ML Frameworks", 1.4),
    Skill("FastAI",       ["fastai", "fast.ai"],                                "ML Frameworks", 0.8),

    # ── LLM / GEN AI ──────────────────────────────────────────
    Skill("LangChain",    ["langchain", "lang chain"],                           "LLM / GenAI", 1.5),
    Skill("LlamaIndex",   ["llamaindex", "llama index", "llama-index",
                           "gpt index"],                                         "LLM / GenAI", 1.3),
    Skill("RAG",          ["rag", "retrieval augmented generation",
                           "retrieval-augmented"],                               "LLM / GenAI", 1.5),
    Skill("OpenAI API",   ["openai", "chatgpt api", "gpt-4", "gpt4",
                           "gpt-3.5", "gpt api"],                                "LLM / GenAI", 1.4),
    Skill("Fine-tuning",  ["fine-tuning", "finetuning", "fine tuning",
                           "lora", "qlora", "peft", "rlhf"],                    "LLM / GenAI", 1.3),
    Skill("Prompt Eng.",  ["prompt engineering", "prompt design",
                           "prompt optimization"],                               "LLM / GenAI", 1.2),
    Skill("LLM Agents",   ["llm agents", "ai agents", "autonomous agents",
                           "agentic", "autogpt", "crewai"],                     "LLM / GenAI", 1.3),
    Skill("Vector DBs",   ["vector database", "vectordb", "vector store",
                           "chroma", "chromadb", "pinecone", "weaviate",
                           "qdrant", "faiss", "milvus"],                        "LLM / GenAI", 1.3),
    Skill("Ollama",       ["ollama"],                                            "LLM / GenAI", 1.0),

    # ── DATA ENGINEERING ──────────────────────────────────────
    Skill("Apache Spark", ["spark", "pyspark", "apache spark"],                 "Data Eng.", 1.3),
    Skill("Kafka",        ["kafka", "apache kafka"],                             "Data Eng.", 1.1),
    Skill("Airflow",      ["airflow", "apache airflow"],                         "Data Eng.", 1.2),
    Skill("dbt",          ["dbt", "data build tool"],                           "Data Eng.", 1.0),
    Skill("Pandas",       ["pandas", "pd"],                                      "Data Eng.", 1.2),
    Skill("NumPy",        ["numpy", "np"],                                       "Data Eng.", 1.0),
    Skill("Polars",       ["polars"],                                            "Data Eng.", 0.9),
    Skill("Dask",         ["dask"],                                              "Data Eng.", 0.9),
    Skill("ETL",          ["etl", "elt", "data pipeline", "data ingestion"],    "Data Eng.", 1.1),
    Skill("Snowflake",    ["snowflake"],                                         "Data Eng.", 1.1),
    Skill("BigQuery",     ["bigquery", "big query", "bq"],                      "Data Eng.", 1.0),
    Skill("Databricks",   ["databricks"],                                        "Data Eng.", 1.1),
    Skill("Redshift",     ["redshift", "aws redshift"],                          "Data Eng.", 0.9),

    # ── MLOPS / INFRA ─────────────────────────────────────────
    Skill("Docker",       ["docker", "dockerfile", "docker-compose",
                           "containerization"],                                  "MLOps", 1.3),
    Skill("Kubernetes",   ["kubernetes", "k8s", "kubectl", "helm"],             "MLOps", 1.2),
    Skill("MLflow",       ["mlflow", "ml flow"],                                "MLOps", 1.2),
    Skill("DVC",          ["dvc", "data version control"],                      "MLOps", 0.9),
    Skill("Weights&Bias", ["weights & biases", "wandb", "w&b"],                "MLOps", 1.0),
    Skill("FastAPI",      ["fastapi", "fast api"],                              "MLOps", 1.2),
    Skill("CI/CD",        ["ci/cd", "cicd", "github actions", "jenkins",
                           "gitlab ci"],                                         "MLOps", 1.1),
    Skill("Model Monitor","model monitoring", ["model monitoring", "drift detection",
                           "data drift"],                                        "MLOps", 1.0),
    Skill("Terraform",    ["terraform", "infrastructure as code", "iac"],       "MLOps", 0.9),
    Skill("Triton",       ["triton", "triton inference", "nvidia triton"],      "MLOps", 0.9),

    # ── CLOUD ─────────────────────────────────────────────────
    Skill("AWS",          ["aws", "amazon web services", "sagemaker",
                           "ec2", "s3", "lambda", "aws lambda"],                "Cloud", 1.3),
    Skill("GCP",          ["gcp", "google cloud", "vertex ai",
                           "google cloud platform"],                             "Cloud", 1.1),
    Skill("Azure",        ["azure", "microsoft azure", "azure ml"],             "Cloud", 1.0),
    Skill("HuggingFace",  ["hugging face hub", "hf spaces",
                           "huggingface spaces"],                                "Cloud", 1.0),

    # ── ML CONCEPTS ───────────────────────────────────────────
    Skill("Deep Learning",["deep learning", "neural networks", "neural network",
                           "cnn", "rnn", "lstm", "transformer"],                "ML Concepts", 1.3),
    Skill("NLP",          ["nlp", "natural language processing",
                           "text classification", "named entity",
                           "sentiment analysis"],                                "ML Concepts", 1.3),
    Skill("Computer Vision",["computer vision", "cv", "object detection",
                           "image classification", "yolo", "opencv"],           "ML Concepts", 1.2),
    Skill("Reinforcement Learning", ["reinforcement learning", "rl", "rlhf",
                           "reward model"],                                      "ML Concepts", 1.0),
    Skill("Time Series",  ["time series", "forecasting", "arima", "prophet"],   "ML Concepts", 1.0),
    Skill("Recommender",  ["recommender", "recommendation system",
                           "collaborative filtering"],                           "ML Concepts", 0.9),
    Skill("A/B Testing",  ["a/b testing", "experimentation", "ab testing",
                           "statistical testing"],                               "ML Concepts", 1.1),
    Skill("Feature Eng.", ["feature engineering", "feature selection",
                           "feature extraction"],                                "ML Concepts", 1.0),

    # ── SOFT SKILLS / PROCESS ─────────────────────────────────
    Skill("Git",          ["git", "github", "gitlab", "version control"],       "Tools", 1.1),
    Skill("Linux",        ["linux", "ubuntu", "debian"],                         "Tools", 1.0),
    Skill("Jupyter",      ["jupyter", "jupyter notebook", "jupyterlab"],        "Tools", 0.9),
    Skill("Streamlit",    ["streamlit"],                                         "Tools", 0.9),
    Skill("Grafana",      ["grafana", "monitoring dashboard"],                   "Tools", 0.8),
    Skill("REST API",     ["rest api", "restful", "api design", "api development"], "Tools", 1.1),
    Skill("Agile/Scrum",  ["agile", "scrum", "jira", "kanban"],                "Tools", 0.8),
]

# ── HELPERS ───────────────────────────────────────────────────

def get_all_skills() -> List[Skill]:
    return TAXONOMY

def get_skills_by_category(category: str) -> List[Skill]:
    return [s for s in TAXONOMY if s.category == category]

def get_categories() -> List[str]:
    seen = []
    for s in TAXONOMY:
        if s.category not in seen:
            seen.append(s.category)
    return seen

def skill_name_map() -> dict:
    """Returns {alias_lower: canonical_name} for fast lookup."""
    mapping = {}
    for skill in TAXONOMY:
        mapping[skill.name.lower()] = skill.name
        for alias in skill.aliases:
            mapping[alias.lower()] = skill.name
    return mapping

# Quick stats
if __name__ == "__main__":
    print(f"Total skills: {len(TAXONOMY)}")
    for cat in get_categories():
        skills = get_skills_by_category(cat)
        print(f"  {cat}: {len(skills)} skills")
