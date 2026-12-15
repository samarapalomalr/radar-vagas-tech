from radar import analytics as A
from radar import matching as M
from radar.storage import load_jobs


def data(db):
    jobs, skills = load_jobs(db)
    return A.prepare(jobs), skills


def test_top_skills_and_share(db):
    jobs, skills = data(db)
    top = A.top_skills(skills, jobs, 5)
    assert top.iloc[0]["jobs"] >= top.iloc[-1]["jobs"]
    assert (top["share"] <= 1).all()


def test_filters(db):
    jobs, skills = data(db)
    remote_py = A.apply_filters(jobs, skills, A.Filters(remote=["Remoto"], skills_all=["Python"], days=None))
    assert len(remote_py) >= 1
    assert set(remote_py["remote_type"]) == {"Remoto"}


def test_co_occurrence(db):
    jobs, skills = data(db)
    co = A.co_occurrence(skills, jobs, "Python")
    assert "Django" in co["skill"].tolist() and "Python" not in co["skill"].tolist()


def test_matching_ranks_python_jobs_first_and_finds_gaps(db):
    jobs, skills = data(db)
    m = M.match_jobs("Desenvolvedora Python com Django e PostgreSQL", jobs, skills)
    assert "Python" in m.iloc[0]["title"]
    assert m["score"].is_monotonic_decreasing and m["score"].between(0, 100).all()
    gaps = M.skill_gaps(m, 5)
    assert "Python" not in gaps["skill"].tolist()
