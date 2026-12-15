from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field

from radar.http import HttpClient
from radar.models import Job
from radar.nlp.enrich import english_required, infer_contract, infer_remote, infer_seniority, infer_state, parse_salary
from radar.nlp.skills import extract_skills


@dataclass
class CollectResult:
    source: str
    jobs: list[Job] = field(default_factory=list)
    requests: int = 0
    errors: list[str] = field(default_factory=list)


class Collector(ABC):
    name: str = ""

    def __init__(self, client: HttpClient | None = None):
        self.client = client or HttpClient()

    @abstractmethod
    def fetch(self) -> tuple[list[dict], int, list[str]]:
        """Busca os registros brutos na fonte. Retorna (registros, nº de requisições, erros)."""

    @abstractmethod
    def normalize(self, raw: dict) -> Job | None:
        """Converte um registro bruto em Job (ou None se não for uma vaga de tecnologia)."""

    def collect(self) -> CollectResult:
        raws, n_requests, errors = self.fetch()
        jobs: dict[str, Job] = {}
        for raw in raws:
            try:
                job = self.normalize(raw)
            except Exception as exc:  # um registro estranho não derruba a coleta
                errors.append(f"normalize: {type(exc).__name__}: {exc}")
                continue
            if job:
                jobs[job.id] = enrich(job)
        return CollectResult(self.name, list(jobs.values()), n_requests, errors)


def enrich(job: Job) -> Job:
    """Completa campos que a fonte não informa, a partir do texto."""
    full = f"{job.title}\n{' '.join(job.labels)}\n{job.description}"
    job.skills = extract_skills(f"{job.title}\n{job.description}")
    job.seniority = job.seniority or infer_seniority(job.title, job.labels, job.description)
    job.contract = job.contract or infer_contract(f"{job.title} {' '.join(job.labels)}") or infer_contract(job.description)
    job.remote_type = job.remote_type or infer_remote(f"{job.title} {' '.join(job.labels)}") or infer_remote(job.description[:600])
    if not job.state and (job.country in (None, "Brasil", "Brazil", "BR")):
        job.state = infer_state(job.title) or infer_state(job.city or "")
    if job.salary_min is None:
        job.salary_min, job.salary_max, job.salary_currency = parse_salary(full)
    job.english_required = english_required(job.description)
    return job
