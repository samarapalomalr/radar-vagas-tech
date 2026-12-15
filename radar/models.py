from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Optional


@dataclass
class Job:
    """Vaga normalizada, igual para todas as fontes."""

    id: str                      # "<fonte>:<id na fonte>"
    source: str                  # gupy | remotive | github
    title: str
    company: str
    url: str
    description: str = ""
    published_at: Optional[str] = None   # ISO 8601
    city: Optional[str] = None
    state: Optional[str] = None          # UF (SP, MG...) quando no Brasil
    country: Optional[str] = None
    remote_type: Optional[str] = None    # Remoto | Híbrido | Presencial
    contract: Optional[str] = None       # CLT | PJ | Estágio | ...
    seniority: Optional[str] = None      # Estágio | Júnior | Pleno | Sênior | Especialista | Liderança
    salary_min: Optional[float] = None   # mensal
    salary_max: Optional[float] = None
    salary_currency: Optional[str] = None
    english_required: Optional[bool] = None
    labels: list[str] = field(default_factory=list)
    skills: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return asdict(self)
