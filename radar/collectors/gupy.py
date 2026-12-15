"""Gupy: vagas do portal público portal.gupy.io.

O portal é feito em Next.js e já entrega a lista de vagas pronta dentro do HTML da
página de busca (no bloco <script id="__NEXT_DATA__">, em props.pageProps.initialJobList).
O coletor lê esse bloco. São 12 vagas por página e no máximo 100 por termo.
"""
from __future__ import annotations

import json
import re
from urllib.parse import quote

from radar.collectors.base import Collector
from radar.config import GUPY_MAX_PER_TERM, GUPY_TERMS
from radar.http import HttpClient
from radar.models import Job
from radar.nlp.enrich import GUPY_CONTRACT, UF_BY_NAME
from radar.nlp.text import html_to_text, normalize_key

PORTAL = "https://portal.gupy.io/job-search/{query}"
NEXT_DATA = re.compile(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', re.S)

PORTAL_HEADERS = {
    "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) "
                  "Chrome/131.0 Safari/537.36 RadarDeVagas/1.0",
    "Accept": "text/html,application/xhtml+xml",
    "Accept-Language": "pt-BR,pt;q=0.9",
}

WORKPLACE = {"remote": "Remoto", "hybrid": "Híbrido", "on-site": "Presencial", "onsite": "Presencial"}

# a busca da Gupy é ampla ("desenvolvedor" traz "desenvolvedor de negócios"):
# fica só o que tem cara de vaga de tecnologia
TECH_TITLE = re.compile(
    r"\b(desenvolvedor\w*|developer|programador\w*|engenheir[oa] de (software|dados|machine|ml|ia|computacao|devops|qa|testes|plataforma|confiabilidade)"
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
        if kw.get("client") is None:
            kw["client"] = HttpClient(headers=PORTAL_HEADERS)
        super().__init__(**kw)
        self.terms = terms or GUPY_TERMS
        self.max_per_term = max_per_term

    @staticmethod
    def parse_page(html: str) -> tuple[list[dict], dict]:
        """Extrai (vagas, paginação) do HTML de uma página de busca do portal."""
        m = NEXT_DATA.search(html or "")
        if not m:
            raise ValueError("página sem __NEXT_DATA__ (o layout do portal mudou?)")
        props = json.loads(m.group(1)).get("props", {}).get("pageProps", {})
        lst = props.get("initialJobList") or {}
        return lst.get("data") or [], lst.get("pagination") or {}

    def _url(self, term: str, page: int) -> str:
        query = f"term={quote(term)}" + (f"&page={page}" if page > 1 else "")
        return PORTAL.format(query=query)

    def fetch(self):
        records, n, errors = [], 0, []
        for term in self.terms:
            seen: set = set()
            page = 1
            while len(seen) < self.max_per_term:
                try:
                    jobs, pag = self.parse_page(self.client.get_text(self._url(term, page)))
                    n += 1
                except Exception as exc:
                    errors.append(f"gupy '{term}' página {page}: {exc}")
                    break
                new = [j for j in jobs if j.get("id") not in seen]
                if not new:  # fim da lista, ou o portal ignorou a paginação
                    break
                seen.update(j.get("id") for j in new)
                records.extend(new)
                total = int(pag.get("total") or 0)
                if not total or len(seen) >= total:
                    break
                page += 1
        return records, n, errors

    def normalize(self, raw: dict) -> Job | None:
        title = (raw.get("name") or raw.get("title") or "").strip()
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
            url=raw.get("jobUrl") or raw.get("url") or "",
            description=html_to_text(raw.get("description")),
            published_at=raw.get("publishedDate") or raw.get("publishedAt"),
            city=raw.get("city") or None,
            state=UF_BY_NAME.get(state_name) or (raw.get("state") if raw.get("state") in UF_BY_NAME.values() else None),
            country="Brasil",
            remote_type=remote,
            contract=GUPY_CONTRACT.get(raw.get("type") or ""),
            labels=[],
        )
