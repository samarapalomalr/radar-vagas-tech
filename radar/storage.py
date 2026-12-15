"""Armazenamento em SQLite com histórico.

Cada execução faz upsert das vagas: uma vaga nova ganha `first_seen`; uma já
conhecida tem `last_seen` atualizado. Assim dá para ver a evolução do mercado
ao longo dos dias e saber quais vagas continuam abertas.
"""
from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from radar.config import DB_PATH
from radar.models import Job
from radar.nlp.skills import skill_categories
from radar.nlp.text import normalize_key

SCHEMA = """
CREATE TABLE IF NOT EXISTS jobs (
    id TEXT PRIMARY KEY,
    source TEXT NOT NULL,
    title TEXT NOT NULL,
    company TEXT,
    url TEXT,
    description TEXT,
    published_at TEXT,
    city TEXT,
    state TEXT,
    country TEXT,
    remote_type TEXT,
    contract TEXT,
    seniority TEXT,
    salary_min REAL,
    salary_max REAL,
    salary_currency TEXT,
    english_required INTEGER,
    labels TEXT,
    dedup_key TEXT,
    first_seen TEXT NOT NULL,
    last_seen TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_jobs_dedup ON jobs(dedup_key);
CREATE INDEX IF NOT EXISTS idx_jobs_last_seen ON jobs(last_seen);

CREATE TABLE IF NOT EXISTS job_skills (
    job_id TEXT NOT NULL REFERENCES jobs(id) ON DELETE CASCADE,
    skill TEXT NOT NULL,
    category TEXT,
    PRIMARY KEY (job_id, skill)
);
CREATE INDEX IF NOT EXISTS idx_job_skills_skill ON job_skills(skill);

CREATE TABLE IF NOT EXISTS runs (
    run_id TEXT PRIMARY KEY,
    started_at TEXT,
    finished_at TEXT,
    stats TEXT
);
"""


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def dedup_key(job: Job) -> str:
    """Mesma vaga publicada em mais de um lugar: título + empresa normalizados."""
    return f"{normalize_key(job.title)}|{normalize_key(job.company)}"


@contextmanager
def connect(db_path: Path | None = None):
    path = Path(db_path or DB_PATH)
    path.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(path)
    con.execute("PRAGMA foreign_keys = ON")
    con.executescript(SCHEMA)
    try:
        yield con
        con.commit()
    finally:
        con.close()


def upsert_jobs(con: sqlite3.Connection, jobs: list[Job], seen_at: str | None = None) -> dict:
    """Insere/atualiza vagas. Retorna quantas eram novas, atualizadas e duplicadas."""
    seen_at = seen_at or now_iso()
    cats = skill_categories()
    new = updated = duplicates = 0
    for job in jobs:
        key = dedup_key(job)
        exists = con.execute("SELECT 1 FROM jobs WHERE id = ?", (job.id,)).fetchone()
        if not exists:
            dup = con.execute("SELECT id FROM jobs WHERE dedup_key = ? AND id != ?", (key, job.id)).fetchone()
            if dup:  # já temos a mesma vaga vinda de outra fonte/ID: só marca como vista
                con.execute("UPDATE jobs SET last_seen = ? WHERE id = ?", (seen_at, dup[0]))
                duplicates += 1
                continue
        row = job.to_dict()
        row.pop("skills")
        row["labels"] = json.dumps([lb for lb in job.labels if lb], ensure_ascii=False)
        row["english_required"] = int(bool(job.english_required))
        row["dedup_key"] = key
        if exists:
            cols = [c for c in row if c != "id"]
            con.execute(f"UPDATE jobs SET {', '.join(f'{c} = ?' for c in cols)}, last_seen = ? WHERE id = ?",
                        [row[c] for c in cols] + [seen_at, job.id])
            updated += 1
        else:
            row["first_seen"] = row["last_seen"] = seen_at
            con.execute(f"INSERT INTO jobs ({', '.join(row)}) VALUES ({', '.join('?' * len(row))})", list(row.values()))
            new += 1
        con.execute("DELETE FROM job_skills WHERE job_id = ?", (job.id,))
        con.executemany("INSERT OR IGNORE INTO job_skills (job_id, skill, category) VALUES (?, ?, ?)",
                        [(job.id, s, cats.get(s)) for s in job.skills])
    return {"new": new, "updated": updated, "duplicates": duplicates}


def save_run(con: sqlite3.Connection, run_id: str, started_at: str, stats: dict) -> None:
    con.execute("INSERT OR REPLACE INTO runs VALUES (?, ?, ?, ?)",
                (run_id, started_at, now_iso(), json.dumps(stats, ensure_ascii=False)))


def load_jobs(db_path: Path | None = None) -> tuple[pd.DataFrame, pd.DataFrame]:
    """(vagas, skills por vaga) como DataFrames."""
    with connect(db_path) as con:
        jobs = pd.read_sql_query("SELECT * FROM jobs", con)
        skills = pd.read_sql_query("SELECT * FROM job_skills", con)
    for col in ("published_at", "first_seen", "last_seen"):
        jobs[col] = pd.to_datetime(jobs[col], errors="coerce", utc=True)
    jobs["english_required"] = jobs["english_required"].fillna(0).astype(bool)
    return jobs, skills


def load_runs(db_path: Path | None = None) -> pd.DataFrame:
    with connect(db_path) as con:
        runs = pd.read_sql_query("SELECT * FROM runs ORDER BY started_at DESC", con)
    runs["stats"] = runs["stats"].map(json.loads)
    return runs
