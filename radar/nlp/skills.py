"""Extração de tecnologias de um texto com base na taxonomia resources/skills.yml."""
from __future__ import annotations

import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import yaml

TAXONOMY_FILE = Path(__file__).resolve().parents[1] / "resources" / "skills.yml"


@dataclass(frozen=True)
class Skill:
    name: str
    category: str
    patterns: tuple[re.Pattern, ...]


@lru_cache(maxsize=1)
def load_taxonomy(path: Path = TAXONOMY_FILE) -> tuple[Skill, ...]:
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    skills = []
    for category, items in data.items():
        for name, patterns in items.items():
            compiled = []
            for p in patterns:
                if p.startswith("cs:"):
                    compiled.append(re.compile(p[3:]))
                else:
                    compiled.append(re.compile(p, re.IGNORECASE))
            skills.append(Skill(str(name), str(category), tuple(compiled)))
    return tuple(skills)


def skill_categories() -> dict[str, str]:
    return {s.name: s.category for s in load_taxonomy()}


def extract_skills(text: str | None) -> list[str]:
    """Lista de tecnologias citadas no texto (sem repetição, na ordem da taxonomia)."""
    if not text:
        return []
    return [s.name for s in load_taxonomy() if any(p.search(text) for p in s.patterns)]
