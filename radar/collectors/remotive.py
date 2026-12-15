"""Remotive: vagas 100% remotas (API pública).
Termos de uso da API: dar crédito e link para a Remotive em cada vaga exibida e
não chamar a API mais do que poucas vezes por dia. Aqui: 1 chamada por categoria."""
from __future__ import annotations

from radar.collectors.base import Collector
from radar.config import REMOTIVE_CATEGORIES
from radar.models import Job
from radar.nlp.text import html_to_text

API = "https://remotive.com/api/remote-jobs"

JOB_TYPE = {"full_time": "Tempo integral", "contract": "PJ", "part_time": "Meio período",
            "freelance": "Freelancer", "internship": "Estágio"}


class RemotiveCollector(Collector):
    name = "remotive"

    def __init__(self, categories: list[str] | None = None, **kw):
        super().__init__(**kw)
        self.categories = categories or REMOTIVE_CATEGORIES

    def fetch(self):
        records, n, errors = [], 0, []
        for cat in self.categories:
            try:
                data = self.client.get_json(API, {"category": cat})
                n += 1
            except Exception as exc:
                errors.append(f"remotive '{cat}': {exc}")
                continue
            records.extend(data.get("jobs") or [])
        return records, n, errors

    def normalize(self, raw: dict) -> Job | None:
        if not raw.get("title"):
            return None
        location = (raw.get("candidate_required_location") or "").strip()
        salary_text = raw.get("salary") or ""
        job = Job(
            id=f"remotive:{raw.get('id')}",
            source=self.name,
            title=raw["title"].strip(),
            company=(raw.get("company_name") or "Não informado").strip(),
            url=raw.get("url") or "",
            description=html_to_text(raw.get("description")),
            published_at=raw.get("publication_date"),
            country=location or "Worldwide",
            remote_type="Remoto",
            contract=JOB_TYPE.get(raw.get("job_type") or ""),
            labels=[raw.get("category") or "", *(raw.get("tags") or [])],
        )
        if salary_text:
            # o campo salary é texto livre ("$80k - $100k"); a descrição é só o fallback
            from radar.nlp.enrich import parse_salary

            job.salary_min, job.salary_max, job.salary_currency = parse_salary(salary_text)
        return job
