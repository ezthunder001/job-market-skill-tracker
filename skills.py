"""Curated skill taxonomy + regex-based extraction from job description text.

Deliberately simple (word-boundary keyword matching, not NER/embeddings) --
auditable, no black-box, and good enough for demand-frequency counting. The
tradeoff is documented explicitly in the README rather than pretending this
is state-of-the-art NLP.
"""
from __future__ import annotations

import re

SKILL_TAXONOMY: dict[str, list[str]] = {
    # "Go" and "R" are deliberately excluded: word-boundary regex can't tell
    # the Go language from the common verb "go", and "R" collided constantly
    # with the German gender-neutral suffix "(r)" (e.g. "Auszubildende(r)")
    # across this corpus's many German-language postings -- verified by
    # inspecting real matches, not assumed. Fixing this properly needs
    # context-aware matching (POS-tagging or a "tech skill list" heuristic),
    # which is out of scope for simple keyword extraction.
    "Languages": ["Python", "SQL", "Java", "JavaScript", "TypeScript", "C++", "Rust", "Scala"],
    "ML/AI": ["Machine Learning", "Deep Learning", "PyTorch", "TensorFlow", "scikit-learn",
              "LLM", "NLP", "Computer Vision", "MLOps", "XGBoost", "Keras", "Hugging Face"],
    "Data": ["Pandas", "NumPy", "Spark", "Airflow", "ETL", "Data Engineering", "Kafka", "dbt"],
    "Cloud/Infra": ["AWS", "Azure", "GCP", "Docker", "Kubernetes", "Terraform", "CI/CD"],
    "Web/App": ["React", "Node.js", "Django", "Flask", "FastAPI", "Vue", "Angular"],
    "Practice": ["Agile", "Git", "REST API", "Microservices"],
}

# Flat lookup: skill name -> compiled word-boundary regex (case-insensitive).
# Multi-word / punctuated skills (C++, Node.js, CI/CD) need escaped patterns.
_PATTERNS: dict[str, re.Pattern] = {
    skill: re.compile(r"(?<!\w)" + re.escape(skill).replace(r"\ ", r"\s+") + r"(?!\w)", re.IGNORECASE)
    for skills in SKILL_TAXONOMY.values() for skill in skills
}


def all_skills() -> list[str]:
    return list(_PATTERNS.keys())


def extract_skills(text: str) -> list[str]:
    """Returns the list of taxonomy skills whose pattern matches `text`
    (title + description concatenated is the typical caller)."""
    if not text:
        return []
    return [skill for skill, pattern in _PATTERNS.items() if pattern.search(text)]


def skill_category(skill: str) -> str:
    for cat, skills in SKILL_TAXONOMY.items():
        if skill in skills:
            return cat
    return "Other"
