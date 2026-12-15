import pytest

from radar.nlp.skills import extract_skills, load_taxonomy


@pytest.mark.parametrize("text, expected", [
    ("Python, Django e PostgreSQL; Docker e AWS", {"Python", "Django", "PostgreSQL", "Docker", "AWS"}),
    ("JavaScript e TypeScript com React; Java é diferencial", {"JavaScript", "TypeScript", "React", "Java"}),
    ("C, C++ e C# em sistemas embarcados", {"C", "C++", "C#"}),
    ("Flutter e React Native para iOS e Android", {"Flutter", "React Native", "iOS", "Android"}),
    (".NET Core, ASP.NET e Azure", {".NET", "Azure"}),
    ("Conhecimento em R, Python ou SAS", {"R", "Python"}),
    ("LLMs, RAG com LangChain e MLflow", {"LLMs / IA Generativa", "RAG", "LangChain", "MLOps"}),
])
def test_extracts_expected(text, expected):
    assert expected <= set(extract_skills(text))


@pytest.mark.parametrize("text, forbidden", [
    ("Go above and beyond for our customers", "Go"),
    ("the rest of the team", "APIs REST"),
    ("solid experience and swift delivery", "Clean Code/SOLID"),
    ("experiência com JavaScript", "Java"),
    ("React Native", "React"),
    ("Escala de trabalho 6x1", "Scala"),
])
def test_avoids_false_positives(text, forbidden):
    assert forbidden not in extract_skills(text)


def test_golang_detected():
    assert "Go" in extract_skills("Backend em Golang") and "Go" in extract_skills("Experience with Go, gRPC")


def test_taxonomy_has_unique_names():
    names = [s.name for s in load_taxonomy()]
    assert len(names) == len(set(names)) and len(names) > 100
