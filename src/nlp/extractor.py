"""
src/nlp/extractor.py
─────────────────────
Extracts skills from raw job description text using a hybrid approach:

  1. EXACT MATCH   — fast dictionary lookup against taxonomy aliases
  2. REGEX MATCH   — handles word boundaries, slash variants, versions
  3. SPACY NER     — catches organization names (AWS, Google) as skills

WHY THIS APPROACH vs pure ML NER:
  - 100% explainable — recruiter asks "how?", you show the dictionary
  - No training data needed
  - Sub-millisecond per document
  - Easy to add new skills without retraining
  - Combines rule precision with spaCy's entity context
"""

import re
import logging
from typing import List, Dict, Set
from dataclasses import dataclass

from src.nlp.taxonomy import TAXONOMY, Skill, skill_name_map

logger = logging.getLogger(__name__)

# ── Try to load spaCy (optional — graceful fallback) ──────────
try:
    import spacy
    try:
        NLP = spacy.load("en_core_web_sm")
        SPACY_AVAILABLE = True
        logger.info("spaCy model loaded: en_core_web_sm")
    except OSError:
        logger.warning("spaCy model not found. Run: python -m spacy download en_core_web_sm")
        SPACY_AVAILABLE = False
        NLP = None
except ImportError:
    SPACY_AVAILABLE = False
    NLP = None
    logger.warning("spaCy not installed — falling back to regex-only extraction")


@dataclass
class ExtractionResult:
    """Result of skill extraction from one job description."""
    skills: List[str]           # canonical skill names found
    skill_details: Dict         # {skill_name: {category, weight, count}}
    raw_text_length: int
    method_counts: Dict         # how many skills found via each method


class SkillExtractor:
    """
    Main skill extractor. Instantiate once, call extract() many times.

    Usage:
        extractor = SkillExtractor()
        result = extractor.extract("We need Python, PyTorch and LangChain experience...")
        print(result.skills)  # ['Python', 'PyTorch', 'LangChain']
    """

    def __init__(self):
        self.alias_map = skill_name_map()          # {alias: canonical_name}
        self.skill_lookup = {s.name: s for s in TAXONOMY}
        self._compile_patterns()

    def _compile_patterns(self):
        """
        Pre-compile regex patterns for each skill.
        Compiling once at init = fast extraction at query time.
        """
        self.patterns: Dict[str, re.Pattern] = {}
        for skill in TAXONOMY:
            # Build alternation from all aliases
            escaped = [re.escape(alias) for alias in skill.aliases]
            pattern_str = "|".join(escaped)
            # Word-boundary aware, case-insensitive
            try:
                self.patterns[skill.name] = re.compile(
                    r"(?i)(?<![a-z0-9_-])(" + pattern_str + r")(?![a-z0-9_-])"
                )
            except re.error:
                # Fallback for complex patterns (e.g. \br\b)
                self.patterns[skill.name] = re.compile(
                    r"(?i)" + pattern_str
                )

    def extract(self, text: str) -> ExtractionResult:
        """
        Extract skills from text. Main entry point.

        Args:
            text: Raw job description text

        Returns:
            ExtractionResult with all found skills
        """
        if not text or len(text.strip()) < 10:
            return ExtractionResult([], {}, 0, {})

        found_skills: Set[str] = set()
        method_counts = {"regex": 0, "spacy": 0}

        # ── METHOD 1: Regex pattern matching ──────────────────
        for skill_name, pattern in self.patterns.items():
            if pattern.search(text):
                found_skills.add(skill_name)
                method_counts["regex"] += 1

        # ── METHOD 2: spaCy ORG entity matching ───────────────
        if SPACY_AVAILABLE and NLP:
            spacy_skills = self._extract_via_spacy(text, found_skills)
            found_skills.update(spacy_skills)
            method_counts["spacy"] = len(spacy_skills)

        # ── Build detailed result ──────────────────────────────
        skill_details = {}
        for name in found_skills:
            skill = self.skill_lookup.get(name)
            if skill:
                skill_details[name] = {
                    "category": skill.category,
                    "weight":   skill.weight,
                }

        return ExtractionResult(
            skills=sorted(found_skills),
            skill_details=skill_details,
            raw_text_length=len(text),
            method_counts=method_counts,
        )

    def _extract_via_spacy(self, text: str, already_found: Set[str]) -> Set[str]:
        """
        Use spaCy NER to find ORG entities that match known tech companies/tools.
        This catches things like 'AWS', 'Google', 'OpenAI' that appear as org names.
        """
        additional: Set[str] = set()
        doc = NLP(text[:5000])  # limit for performance

        org_entities = {ent.text.lower() for ent in doc.ents if ent.label_ in ("ORG", "PRODUCT")}

        for org in org_entities:
            if org in self.alias_map:
                canonical = self.alias_map[org]
                if canonical not in already_found:
                    additional.add(canonical)

        return additional

    def extract_batch(self, texts: List[str]) -> List[ExtractionResult]:
        """Extract skills from multiple texts. Useful for bulk processing."""
        return [self.extract(text) for text in texts]

    def get_skill_frequency(self, texts: List[str]) -> Dict[str, int]:
        """
        Count how many texts mention each skill.
        Used for the trend analysis — top skills across all job postings.
        """
        freq: Dict[str, int] = {}
        for text in texts:
            result = self.extract(text)
            for skill in result.skills:
                freq[skill] = freq.get(skill, 0) + 1
        return dict(sorted(freq.items(), key=lambda x: x[1], reverse=True))


# ── Standalone test ───────────────────────────────────────────
if __name__ == "__main__":
    extractor = SkillExtractor()

    sample_jd = """
    We are looking for a Senior ML Engineer to join our AI team.

    Requirements:
    - Strong Python skills (3+ years)
    - Experience with PyTorch or TensorFlow
    - Familiarity with LLMs, RAG systems, and LangChain
    - Vector databases (ChromaDB, Pinecone, or Weaviate)
    - MLflow or Weights & Biases for experiment tracking
    - Docker and Kubernetes for deployment
    - Experience deploying models on AWS (SageMaker, EC2)
    - SQL and data pipeline experience

    Nice to have:
    - Fine-tuning experience (LoRA, QLoRA)
    - FastAPI for model serving
    - Knowledge of Spark for large-scale data
    """

    result = extractor.extract(sample_jd)
    print(f"\n{'='*50}")
    print(f"Skills found ({len(result.skills)}):")
    for skill in result.skills:
        detail = result.skill_details[skill]
        print(f"  ✓ {skill:<20} [{detail['category']}]  weight={detail['weight']}")
    print(f"\nMethod counts: {result.method_counts}")
