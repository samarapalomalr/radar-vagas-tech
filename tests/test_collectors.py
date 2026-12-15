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
