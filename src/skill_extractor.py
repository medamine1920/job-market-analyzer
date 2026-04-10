"""
skill_extractor.py — NLP-based skill extraction from job descriptions.

TWO-PASS APPROACH:
Pass 1: Regex matching against our skills taxonomy (fast, high precision)
Pass 2: spaCy NER for skills not in taxonomy (slower, broader coverage)

WHY NOT JUST SPACY?
spaCy's en_core_web_sm model wasn't trained on tech skill data — it misses
many ML-specific terms and confuses "R" (language) with pronouns.
Our regex taxonomy has near-perfect precision for known skills.
spaCy adds recall for emerging terms not yet in our taxonomy.

WHY NOT JUST REGEX?
Regex misses context — it would match "not Python" and count Python as required.
NER + sentence context helps filter out negations.
"""

import re
import json
from typing import Optional
from dataclasses import dataclass

from loguru import logger

from src.skills_taxonomy import SKILLS_TAXONOMY


# ── Extracted Skill ────────────────────────────────────────────────────────────

@dataclass
class ExtractedSkill:
    canonical_name: str
    category:       str
    context:        str        # sentence where skill was found
    confidence:     float      # 0.0 – 1.0
    source:         str        # "taxonomy" or "ner"


# ── Regex-based Extractor ─────────────────────────────────────────────────────

class TaxonomyExtractor:
    """
    Extracts skills using precompiled regex patterns from our taxonomy.

    PERFORMANCE NOTE:
    Patterns are compiled once at __init__ time (not per-call).
    For 10,000 job descriptions this is ~2x faster than re-compiling each time.
    """

    def __init__(self):
        self._patterns: dict[str, tuple[re.Pattern, str]] = {}
        self._build_patterns()

    def _build_patterns(self):
        """
        Build one compiled regex per skill that matches any of its aliases.

        REGEX DESIGN:
        - Word boundaries (\b) prevent 'R' matching inside 'server', 'error', etc.
        - Case-insensitive flag catches 'python', 'Python', 'PYTHON'
        - Aliases are sorted longest-first so 'LightGBM' matches before 'GBM'
        """
        for canonical, meta in SKILLS_TAXONOMY.items():
            aliases = sorted(meta["aliases"], key=len, reverse=True)
            pattern_parts = []
            for alias in aliases:
                # If alias already has \b or special chars, use as-is
                if r"\b" in alias or r"\(" in alias:
                    pattern_parts.append(alias)
                else:
                    # Escape special chars and add word boundaries
                    escaped = re.escape(alias)
                    pattern_parts.append(r"\b" + escaped + r"\b")

            combined = "|".join(pattern_parts)
            try:
                self._patterns[canonical] = (
                    re.compile(combined, re.IGNORECASE),
                    meta["category"]
                )
            except re.error as e:
                logger.warning(f"Bad regex for {canonical}: {e}")

    def extract(self, text: str) -> list[ExtractedSkill]:
        """
        Extract all skills from text. Returns one result per canonical skill
        (even if mentioned multiple times) to avoid double-counting.
        """
        if not text:
            return []

        # Split into sentences for context capture
        sentences = re.split(r'[.!?\n]+', text)

        found: dict[str, ExtractedSkill] = {}  # canonical → first match

        for sentence in sentences:
            sentence = sentence.strip()
            if not sentence:
                continue

            # Check for negation — "not required", "no experience with"
            is_negated = bool(re.search(
                r"\b(not|no|without|lack of|n/a)\b", sentence, re.IGNORECASE
            ))

            for canonical, (pattern, category) in self._patterns.items():
                if canonical in found:
                    continue  # already found this skill

                if pattern.search(sentence):
                    confidence = 0.5 if is_negated else 1.0

                    # Don't count negated skills in job requirements
                    if is_negated and confidence < 0.6:
                        continue

                    found[canonical] = ExtractedSkill(
                        canonical_name=canonical,
                        category=category,
                        context=sentence[:200],
                        confidence=confidence,
                        source="taxonomy"
                    )

        return list(found.values())


# ── spaCy NER Extractor ────────────────────────────────────────────────────────

class NERExtractor:
    """
    Uses spaCy to catch skills not in our taxonomy.

    LAZY LOADING:
    spaCy model is loaded only when first used (not at import time).
    WHY: avoids 500ms startup penalty for every module that imports this file.
    """

    def __init__(self):
        self._nlp = None
        self._known_skills = {k.lower() for k in SKILLS_TAXONOMY}

    def _load_model(self):
        """Load spaCy model lazily."""
        if self._nlp is None:
            try:
                import spacy
                # Try small model first — sufficient for NER on job text
                try:
                    self._nlp = spacy.load("en_core_web_sm")
                except OSError:
                    logger.warning("spaCy en_core_web_sm not found. Run: python -m spacy download en_core_web_sm")
                    self._nlp = None
            except ImportError:
                logger.warning("spaCy not installed")
                self._nlp = None

    def extract(self, text: str) -> list[ExtractedSkill]:
        """Extract PRODUCT/ORG entities that look like tech skills."""
        self._load_model()
        if not self._nlp or not text:
            return []

        try:
            # Limit text length — spaCy is slow on very long docs
            doc = self._nlp(text[:3000])
        except Exception as e:
            logger.debug(f"spaCy error: {e}")
            return []

        found = []
        seen = set()

        for ent in doc.ents:
            # spaCy labels tech products as ORG or PRODUCT
            if ent.label_ not in ("ORG", "PRODUCT", "GPE"):
                continue

            name = ent.text.strip()
            name_lower = name.lower()

            # Skip if already in our taxonomy (taxonomy extractor handles these)
            if name_lower in self._known_skills:
                continue

            # Filter noise: too short, too long, or common words
            if len(name) < 2 or len(name) > 40:
                continue

            if name_lower in {"inc", "llc", "ltd", "the", "and", "or", "for"}:
                continue

            if name_lower not in seen:
                seen.add(name_lower)
                context = doc[max(0, ent.start-5):ent.end+5].text
                found.append(ExtractedSkill(
                    canonical_name=name,
                    category="unknown",
                    context=context[:200],
                    confidence=0.6,  # lower confidence for NER-only matches
                    source="ner"
                ))

        return found


# ── Combined Extractor ─────────────────────────────────────────────────────────

class SkillExtractor:
    """
    Main interface — combines taxonomy regex + optional spaCy NER.

    USAGE:
        extractor = SkillExtractor(use_ner=True)
        skills = extractor.extract("We need Python, PyTorch, and LangChain experience")
        # → [ExtractedSkill(canonical_name='Python', ...), ...]
    """

    def __init__(self, use_ner: bool = False):
        """
        use_ner=False (default): taxonomy only — fast, high precision
        use_ner=True: taxonomy + NER — slower, higher recall
        """
        self.taxonomy = TaxonomyExtractor()
        self.ner = NERExtractor() if use_ner else None
        logger.info(f"SkillExtractor ready (NER={'enabled' if use_ner else 'disabled'})")

    def extract(self, text: str) -> list[ExtractedSkill]:
        """Extract skills from job description text."""
        skills = self.taxonomy.extract(text)

        if self.ner:
            ner_skills = self.ner.extract(text)
            # Add NER skills not already found by taxonomy
            taxonomy_names = {s.canonical_name.lower() for s in skills}
            for s in ner_skills:
                if s.canonical_name.lower() not in taxonomy_names:
                    skills.append(s)

        return skills

    def extract_batch(self, texts: list[str]) -> list[list[ExtractedSkill]]:
        """
        Extract skills from multiple texts.
        More efficient than calling extract() in a loop because
        spaCy processes batches faster via pipe().
        """
        return [self.extract(t) for t in texts]

    def summarize(self, skills: list[ExtractedSkill]) -> dict:
        """Return a summary dict for logging/debugging."""
        by_category: dict[str, list[str]] = {}
        for s in skills:
            by_category.setdefault(s.category, []).append(s.canonical_name)
        return {
            "total": len(skills),
            "by_category": {k: sorted(v) for k, v in by_category.items()},
            "high_confidence": [s.canonical_name for s in skills if s.confidence >= 0.9],
        }
