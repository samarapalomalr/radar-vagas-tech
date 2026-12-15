from radar.models import Job
from radar.storage import connect, load_jobs, load_runs, upsert_jobs


def test_pipeline_saves_jobs_skills_and_run(db):
    jobs, skills = load_jobs(db)
    assert len(jobs) == 9  # 3 gupy (1 filtrada) + 3 remotive + 3 github (1 PR ignorado)
    assert set(skills.columns) >= {"job_id", "skill", "category"}
    assert load_runs(db).iloc[0]["stats"]["total_in_db"] == 9


def test_upsert_updates_last_seen_and_dedups(tmp_path):
    path = tmp_path / "x.db"
    a = Job(id="gupy:1", source="gupy", title="Dev Python Pleno", company="Alfa", url="u", skills=["Python"])
    dup = Job(id="github:9", source="github", title="Dev Python  Pleno", company="ALFA", url="v")
    with connect(path) as con:
        assert upsert_jobs(con, [a], seen_at="2026-12-01T00:00:00+00:00")["new"] == 1
        stats = upsert_jobs(con, [a, dup], seen_at="2026-12-10T00:00:00+00:00")
    assert stats == {"new": 0, "updated": 1, "duplicates": 1}
    jobs, skills = load_jobs(path)
    assert len(jobs) == 1 and str(jobs.iloc[0]["first_seen"].date()) == "2026-12-01"
    assert str(jobs.iloc[0]["last_seen"].date()) == "2026-12-10"
    assert skills["skill"].tolist() == ["Python"]
