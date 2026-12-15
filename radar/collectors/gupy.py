"""Gupy: busca pública do portal (portal.api.gupy.io), a mesma usada em portal.gupy.io.
Paginação por offset (10 vagas por página); a busca exige um termo."""
from __future__ import annotations

import re

from radar.collectors.base import Collector
from radar.config import GUPY_MAX_PER_TERM, GUPY_TERMS
from radar.models import Job
from radar.nlp.enrich import GUPY_CONTRACT, UF_BY_NAME
from radar.nlp.text import html_to_text, normalize_key

API = "https://portal.api.gupy.io/api/v1/jobs"
PAGE = 10

WORKPLACE = {"remote": "Remoto", "hybrid": "Híbrido", "on-site": "Presencial", "onsite": "Presencial"}

# a busca da Gupy é ampla ("desenvolvedor" traz "desenvolvedor de negócios"):
# fica só o que tem cara de vaga de tecnologia
TECH_TITLE = re.compile(
    r"\b(desenvolvedor|developer|programador|engenheir[oa] de (software|dados|machine|ml|ia|computacao|devops|qa|testes|plataforma|confiabilidade)"
    r"|software|dados|data|devops|sre|cloud|front|back|full ?stack|mobile|android|ios|qa|quality assurance|testes?"
    r"|machine learning|inteligencia artificial|ia|ai|cientista|analista de (sistemas|dados|bi|qa|testes|suporte|infraestrutura|seguranca)"
    r"|seguranca da informacao|ciberseguranca|infraestrutura|tecnologia|ti|sistemas|bi|python|java|react|node|\.net|php)\b"
)


NON_TECH = re.compile(
    r"\bdesenvolv\w* (?:de )?(?:negocios|novos negocios|comercial|mercado|parcerias|vendas|pessoas|produtos? alimenticios)\b"
    r"|\b(?:vendas|vendedor|comercial|sdr|bdr|representante|consultor de vendas|atendimento|telemarketing)\b"
)


class GupyCollector(Collector):
    name = "gupy"

    def __init__(self, terms: list[str] | None = None, max_per_term: int = GUPY_MAX_PER_TERM, **kw):
        super().__init__(**kw)
        self.terms = terms or GUPY_TERMS
        self.max_per_term = max_per_term

    def fetch(self):
        records, n, errors = [], 0, []
        for term in self.terms:
            offset = 0
            while offset < self.max_per_term:
                try:
                    data = self.client.get_json(API, {"jobName": term, "offset": offset, "limit": PAGE})
                    n += 1
                except Exception as exc:
                    errors.append(f"gupy '{term}' offset {offset}: {exc}")
                    break
                page = data.get("data") or []
                records.extend(page)
                total = (data.get("pagination") or {}).get("total", 0)
                offset += PAGE
                if not page or offset >= total:
                    break
        return records, n, errors

    def normalize(self, raw: dict) -> Job | None:
        title = (raw.get("name") or "").strip()
        key = normalize_key(title)
        if not title or not TECH_TITLE.search(key) or NON_TECH.search(key):
            return None
        state_name = normalize_key(raw.get("state"))
        workplace = (raw.get("workplaceType") or "").lower()
        remote = WORKPLACE.get(workplace) or ("Remoto" if raw.get("isRemoteWork") else None)
        return Job(
            id=f"gupy:{raw.get('id')}",
            source=self.name,
            title=title,
            company=(raw.get("careerPageName") or raw.get("companyName") or "").strip() or "Não informado",
            url=raw.get("jobUrl") or "",
            description=html_to_text(raw.get("description")),
            published_at=raw.get("publishedDate"),
            city=raw.get("city") or None,
            state=UF_BY_NAME.get(state_name) or (raw.get("state") if raw.get("state") in UF_BY_NAME.values() else None),
            country="Brasil",
            remote_type=remote,
            contract=GUPY_CONTRACT.get(raw.get("type") or ""),
            labels=[],
        )
