import json
from pathlib import Path

import pytest

FIX = Path(__file__).parent / "fixtures"


class FakeClient:
    """Responde como as APIs reais, a partir dos arquivos em tests/fixtures."""

    def __init__(self):
        self.calls = []

    def get_text(self, url, params=None):
        """Página de busca do portal Gupy: as vagas vêm no __NEXT_DATA__ do HTML."""
        self.calls.append((url, params or {}))
        assert "portal.gupy.io/job-search/" in url
        page = json.loads((FIX / "gupy_page.json").read_text(encoding="utf-8"))
        if "page=" in url:  # só existe uma página no fixture
            page = {"data": [], "pagination": page["pagination"]}
        data = {"props": {"pageProps": {"initialJobList": page}}}
        return f'<html><script id="__NEXT_DATA__" type="application/json">{json.dumps(data)}</script></html>'

    def get_json(self, url, params=None):
        params = params or {}
        self.calls.append((url, params))
        if "gupy" in url:
            if params.get("offset", 0) == 0:
                return json.loads((FIX / "gupy_page.json").read_text(encoding="utf-8"))
            return {"data": [], "pagination": {"total": 4}}
        if "remotive" in url:
            return json.loads((FIX / "remotive.json").read_text(encoding="utf-8"))
        if "github" in url:
            return json.loads((FIX / "github_issues.json").read_text(encoding="utf-8")) if params.get("page") == 1 else []
        raise AssertionError(url)


@pytest.fixture
def client():
    return FakeClient()


@pytest.fixture
def collectors(client):
    from radar.collectors import GitHubReposCollector, GupyCollector, RemotiveCollector

    return {
        "gupy": GupyCollector(terms=["desenvolvedor"], client=client),
        "remotive": RemotiveCollector(categories=["software-dev"], client=client),
        "github": GitHubReposCollector(repos=["backend-br/vagas"], client=client),
    }


@pytest.fixture
def db(tmp_path, collectors):
    from radar.pipeline import run

    path = tmp_path / "radar.db"
    run(db_path=path, collectors=collectors, save_raw_json=False, verbose=False)
    return path