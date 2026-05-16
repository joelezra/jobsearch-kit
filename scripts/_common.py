"""Shared helpers: kit root resolution + config loading.

ROOT is the kit directory (the parent of scripts/). All state files
(criteria.yaml, master_cv.yaml, shortlist/, applications/) live under ROOT.
"""
from __future__ import annotations

from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent

# Default stack keywords if criteria.yaml does not define `stack_keywords`.
# Keep this generic-ish; the real signal should come from criteria.yaml.
DEFAULT_STACK = [
    "python", "typescript", "javascript", "java", "go", "rust",
    "react", "next.js", "node", "fastapi", "django", "spring",
    "sql", "postgres", "mongodb", "docker", "kubernetes", "ci/cd",
    "aws", "gcp", "azure", "terraform", "kafka", "spark",
]


def load_criteria() -> dict:
    path = ROOT / "criteria.yaml"
    if not path.exists():
        raise SystemExit(
            f"criteria.yaml not found at {path}\n"
            "Copy criteria.example.yaml -> criteria.yaml and edit it "
            "(or run the interview flow in interview/interview-guide.md)."
        )
    return yaml.safe_load(open(path))


def load_master_cv() -> dict:
    path = ROOT / "master_cv.yaml"
    if not path.exists():
        raise SystemExit(
            f"master_cv.yaml not found at {path}\n"
            "Copy master_cv.example.yaml -> master_cv.yaml and fill it in."
        )
    return yaml.safe_load(open(path))


def stack_keywords(criteria: dict) -> list[str]:
    """Stack terms used for stack-overlap scoring. Driven by criteria.yaml."""
    sk = criteria.get("stack_keywords")
    if sk:
        return [s.lower() for s in sk]
    return [s.lower() for s in DEFAULT_STACK]
