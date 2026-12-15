def test_gupy_normalizes_and_filters_non_tech(collectors):
    jobs = {j.title: j for j in collectors["gupy"].collect().jobs}
    assert "Desenvolvedor de Negócios" not in jobs  # filtrada: não é TI
    py = jobs["Pessoa Desenvolvedora Python Pleno"]
    assert (py.state, py.remote_type, py.contract, py.seniority) == ("MG", "Híbrido", "CLT", "Pleno")
    assert (py.salary_min, py.salary_max, py.salary_currency) == (7000, 9000, "BRL")
    assert {"Python", "Django", "PostgreSQL"} <= set(py.skills)
    assert jobs["Engenheiro(a) de Dados Sênior"].contract == "PJ"
    assert jobs["Engenheiro(a) de Dados Sênior"].english_required


def test_gupy_stops_paginating_at_total(collectors, client):
    collectors["gupy"].collect()
    assert len([c for c in client.calls if "gupy" in c[0]]) == 1


def test_remotive_annual_salary_becomes_monthly(collectors):
    jobs = {j.id: j for j in collectors["remotive"].collect().jobs}
    go = jobs["remotive:501"]
    assert go.remote_type == "Remoto" and go.salary_currency == "USD"
    assert round(go.salary_min) == 6667 and "Go" in go.skills


def test_github_skips_pull_requests_and_reads_labels(collectors):
    jobs = {j.id: j for j in collectors["github"].collect().jobs}
    assert "github:backend-br/vagas#12497" not in jobs  # era um PR
    node = jobs["github:backend-br/vagas#12495"]
    assert (node.seniority, node.contract, node.remote_type, node.company) == ("Sênior", "PJ", "Remoto", "Zeta Pay")
    java = jobs["github:backend-br/vagas#12496"]
    assert java.state == "SP" and java.company == "Eta Sistemas"


def test_one_bad_record_does_not_break_collection(client):
    from radar.collectors import GitHubReposCollector

    class Broken(GitHubReposCollector):
        def fetch(self):
            raws, n, errs = super().fetch()
            return raws + [{"title": object()}], n, errs

    result = Broken(repos=["x/y"], client=client).collect()
    assert len(result.jobs) == 3 and result.errors



def test_gupy_reads_real_portal_page():
    from pathlib import Path

    from radar.collectors import GupyCollector

    html = (Path(__file__).parent / "fixtures" / "gupy_portal_real.html").read_text(encoding="utf-8")
    jobs, pag = GupyCollector.parse_page(html)
    assert len(jobs) == 3 and pag["total"] == 100
    job = GupyCollector(client=object()).normalize(jobs[0])
    assert job.id.startswith("gupy:") and job.url.startswith("https://") and job.company
    assert job.remote_type in {"Remoto", "Híbrido", "Presencial"}


def test_gupy_paginates_until_no_new_jobs():
    from radar.collectors import GupyCollector

    def page(ids, total=30):
        data = {"props": {"pageProps": {"initialJobList": {
            "data": [{"id": i, "name": f"Desenvolvedor Python {i}", "jobUrl": "u"} for i in ids],
            "pagination": {"total": total}}}}}
        import json
        return f'<script id="__NEXT_DATA__" type="application/json">{json.dumps(data)}</script>'

    class Paged:
        def __init__(self):
            self.urls = []

        def get_text(self, url, params=None):
            self.urls.append(url)
            n = int(url.split("page=")[1]) if "page=" in url else 1
            return page(range((n - 1) * 12, min(n * 12, 30)))

    client = Paged()
    result = GupyCollector(terms=["python"], client=client).collect()
    assert len(result.jobs) == 30 and len(client.urls) == 3
    assert client.urls[1].endswith("term=python&page=2")


def test_gupy_stops_if_portal_ignores_pagination():
    from radar.collectors.gupy import GupyCollector

    class SamePage:
        calls = 0

        def get_text(self, url, params=None):
            SamePage.calls += 1
            return ('<script id="__NEXT_DATA__" type="application/json">{"props":{"pageProps":{"initialJobList":'
                    '{"data":[{"id":1,"name":"Dev Java","jobUrl":"u"}],"pagination":{"total":100}}}}}</script>')

    result = GupyCollector(terms=["java"], client=SamePage()).collect()
    assert len(result.jobs) == 1 and SamePage.calls == 2 and not result.errors


def test_gupy_reports_layout_change():
    from radar.collectors import GupyCollector

    class Changed:
        def get_text(self, url, params=None):
            return "<html>novo layout</html>"

    result = GupyCollector(terms=["a"], client=Changed()).collect()
    assert not result.jobs and "__NEXT_DATA__" in result.errors[0]
