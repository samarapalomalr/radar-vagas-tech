"""Repositórios brasileiros de vagas no GitHub (backend-br/vagas, frontendbr/vagas...).
Cada vaga é uma issue aberta; os rótulos trazem senioridade, contrato e modalidade."""
from __future__ import annotations

import re

from radar.collectors.base import Collector
from radar.config import GITHUB_MAX_PAGES, GITHUB_REPOS, GITHUB_TOKEN
from radar.http import HttpClient
from radar.models import Job
from radar.nlp.enrich import infer_contract, infer_remote, infer_seniority
from radar.nlp.text import html_to_text

API = "https://api.github.com/repos/{repo}/issues"


def _company_from_title(title: str) -> str:
    """'[Remoto] Dev Java na Empresa X' / '... @ Empresa X' / '... - Empresa X'."""
    m = re.search(r"(?:\bna\b|\bno\b|\bat\b|@|\bpara a\b|\bpara o\b)\s+([A-Z0-9][\w&.' -]{1,40})\s*$", title)
    if m:
        return m.group(1).strip(" -")
    parts = re.split(r"\s[-|–]\s", title)
    return parts[-1].strip() if len(parts) > 1 else "Não informado"


class GitHubReposCollector(Collector):
    name = "github"

    def __init__(self, repos: list[str] | None = None, max_pages: int = GITHUB_MAX_PAGES, **kw):
        headers = {"Accept": "application/vnd.github+json"}
        if GITHUB_TOKEN:
            headers["Authorization"] = f"Bearer {GITHUB_TOKEN}"
        kw.setdefault("client", HttpClient(delay=0.8, headers=headers))
        super().__init__(**kw)
        self.repos = repos or GITHUB_REPOS
        self.max_pages = max_pages

    def fetch(self):
        records, n, errors = [], 0, []
        for repo in self.repos:
            for page in range(1, self.max_pages + 1):
                try:
                    items = self.client.get_json(API.format(repo=repo),
                                                 {"state": "open", "per_page": 100, "page": page})
                    n += 1
                except Exception as exc:
                    errors.append(f"github {repo} p{page}: {exc}")
                    break
                for it in items:
                    it["_repo"] = repo
                records.extend(items)
                if len(items) < 100:
                    break
        return records, n, errors

    def normalize(self, raw: dict) -> Job | None:
        if "pull_request" in raw:  # a API de issues também devolve PRs
            return None
        title = (raw.get("title") or "").strip()
        if not title:
            return None
        labels = [lb.get("name", "") for lb in raw.get("labels") or [] if isinstance(lb, dict)]
        label_text = " ".join(labels)
        return Job(
            id=f"github:{raw.get('_repo', 'repo')}#{raw.get('number')}",
            source=self.name,
            title=title,
            company=_company_from_title(title),
            url=raw.get("html_url") or "",
            description=html_to_text(raw.get("body")),
            published_at=raw.get("created_at"),
            country="Brasil",
            seniority=infer_seniority(title, labels),
            contract=infer_contract(label_text),
            remote_type=infer_remote(label_text) or infer_remote(title),
            labels=labels + [raw.get("_repo", "")],
        )
