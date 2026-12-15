import pytest

from radar.nlp.enrich import english_required, infer_contract, infer_remote, infer_seniority, infer_state, parse_salary


@pytest.mark.parametrize("title, level", [
    ("Desenvolvedor Python Pleno", "Pleno"), ("Senior Backend Engineer", "Sênior"), ("Estágio em Dados", "Estágio"),
    ("Tech Lead Java", "Liderança"), ("Analista de Sistemas Jr", "Júnior"), ("Engenheiro de Dados II", "Pleno"),
    ("Arquiteto de Software", "Especialista"), ("Product Engineer", None),
])
def test_seniority_from_title(title, level):
    assert infer_seniority(title) == level


def test_seniority_from_labels_and_description():
    assert infer_seniority("Dev", ["PJ", "Sênior"]) == "Sênior"
    assert infer_seniority("Dev Backend", [], "Buscamos perfil pleno para o time") == "Pleno"


@pytest.mark.parametrize("text, uf", [
    ("[São Paulo/SP] Dev Java", "SP"), ("Belo Horizonte - MG", "MG"), ("Recife/PE (híbrido)", "PE"),
    ("Curitiba, Paraná", "PR"), ("[Remoto] Dev", None), ("MS SQL Server", None),
])
def test_state(text, uf):
    assert infer_state(text) == uf


@pytest.mark.parametrize("text, expected", [
    ("Salário: R$ 5.000 a R$ 8.000", (5000, 8000, "BRL")),
    ("R$4.000 - R$6.000 + benefícios", (4000, 6000, "BRL")),
    ("R$ 12.500,00", (12500, 12500, "BRL")),
    ("R$ 7 mil a 9 mil", (7000, 9000, "BRL")),
    ("USD 5,000 to 8,000 per month", (5000, 8000, "USD")),
    ("$120k - $150k", (10000, 12500, "USD")),  # anual → mensal
    ("R$ 50 de vale-refeição", (None, None, None)),
])
def test_salary(text, expected):
    assert parse_salary(text) == expected


def test_contract_remote_english():
    assert infer_contract("Contratação PJ") == "PJ" and infer_contract("regime CLT") == "CLT"
    assert infer_remote("100% remoto") == "Remoto" and infer_remote("modelo híbrido") == "Híbrido"
    assert english_required("Inglês avançado") and not english_required("Inglês é um diferencial")
