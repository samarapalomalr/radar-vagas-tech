"""Análises sobre as vagas coletadas (usadas pelo dashboard)."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import timedelta
from typing import Iterable

import numpy as np
import pandas as pd

from radar.config import ACTIVE_DAYS
from radar.nlp.enrich import SENIORITY_ORDER

NA = "Não informado"


@dataclass
class Filters:
    sources: list[str] | None = None
    seniority: list[str] | None = None
    remote: list[str] | None = None
    states: list[str] | None = None
    skills_all: list[str] | None = None   # vaga precisa ter todas
    text: str = ""
    days: int | None = ACTIVE_DAYS        # vistas nos últimos N dias


def prepare(jobs: pd.DataFrame) -> pd.DataFrame:
    out = jobs.copy()
    for col in ("seniority", "remote_type", "contract", "state"):
        out[col] = out[col].fillna(NA)
    out["salary_mid"] = out[["salary_min", "salary_max"]].mean(axis=1)
    out["published_day"] = out["published_at"].dt.tz_convert(None).dt.normalize()
    return out


def apply_filters(jobs: pd.DataFrame, skills: pd.DataFrame, f: Filters) -> pd.DataFrame:
    m = pd.Series(True, index=jobs.index)
    if f.days:
        ref = jobs["last_seen"].max()
        m &= jobs["last_seen"] >= ref - timedelta(days=f.days)
    if f.sources:
        m &= jobs["source"].isin(f.sources)
    if f.seniority:
        m &= jobs["seniority"].isin(f.seniority)
    if f.remote:
        m &= jobs["remote_type"].isin(f.remote)
    if f.states:
        m &= jobs["state"].isin(f.states)
    if f.text:
        t = f.text.lower()
        m &= jobs["title"].str.lower().str.contains(t, regex=False) | jobs["company"].str.lower().str.contains(t, regex=False)
    out = jobs[m]
    for skill in f.skills_all or []:
        ids = skills.loc[skills["skill"] == skill, "job_id"]
        out = out[out["id"].isin(ids)]
    return out


def skills_of(skills: pd.DataFrame, jobs: pd.DataFrame) -> pd.DataFrame:
    return skills[skills["job_id"].isin(jobs["id"])]


def top_skills(skills: pd.DataFrame, jobs: pd.DataFrame, n: int = 25, category: str | None = None) -> pd.DataFrame:
    s = skills_of(skills, jobs)
    if category:
        s = s[s["category"] == category]
    total = max(len(jobs), 1)
    out = s.groupby(["skill", "category"]).size().rename("jobs").reset_index()
    out["share"] = out["jobs"] / total
    return out.sort_values("jobs", ascending=False).head(n).reset_index(drop=True)


def skills_by_seniority(skills: pd.DataFrame, jobs: pd.DataFrame, top: int = 15) -> pd.DataFrame:
    """% das vagas de cada nível que pedem cada skill (matriz para heatmap)."""
    s = skills_of(skills, jobs).merge(jobs[["id", "seniority"]], left_on="job_id", right_on="id")
    levels = [lv for lv in SENIORITY_ORDER if lv in set(jobs["seniority"])]
    totals = jobs["seniority"].value_counts()
    best = top_skills(skills, jobs, top)["skill"].tolist()
    pivot = (s[s["skill"].isin(best)].groupby(["skill", "seniority"]).size().unstack(fill_value=0)
             .reindex(index=best, columns=levels, fill_value=0))
    return pivot.div(totals.reindex(levels).replace(0, np.nan), axis=1).fillna(0)


def co_occurrence(skills: pd.DataFrame, jobs: pd.DataFrame, skill: str, n: int = 10) -> pd.DataFrame:
    """Entre as vagas que pedem `skill`, quais outras aparecem junto (e com que frequência)."""
    s = skills_of(skills, jobs)
    ids = s.loc[s["skill"] == skill, "job_id"].unique()
    if len(ids) == 0:
        return pd.DataFrame(columns=["skill", "jobs", "share"])
    other = s[s["job_id"].isin(ids) & (s["skill"] != skill)]
    out = other.groupby("skill").size().rename("jobs").reset_index()
    out["share"] = out["jobs"] / len(ids)
    return out.sort_values("jobs", ascending=False).head(n).reset_index(drop=True)


def distribution(jobs: pd.DataFrame, col: str, order: Iterable[str] | None = None) -> pd.DataFrame:
    out = jobs[col].value_counts().rename_axis(col).reset_index(name="jobs")
    if order:
        rank = {v: i for i, v in enumerate(list(order) + [NA])}
        out = out.assign(_r=out[col].map(lambda v: rank.get(v, 99))).sort_values("_r").drop(columns="_r")
    out["share"] = out["jobs"] / max(out["jobs"].sum(), 1)
    return out.reset_index(drop=True)


def salary_by_seniority(jobs: pd.DataFrame, currency: str = "BRL") -> pd.DataFrame:
    j = jobs[(jobs["salary_currency"] == currency) & jobs["salary_mid"].notna()]
    return j[["seniority", "salary_mid", "title", "company"]]


def salary_by_skill(skills: pd.DataFrame, jobs: pd.DataFrame, currency: str = "BRL", min_jobs: int = 3) -> pd.DataFrame:
    j = jobs[(jobs["salary_currency"] == currency) & jobs["salary_mid"].notna()][["id", "salary_mid"]]
    s = skills_of(skills, j).merge(j, left_on="job_id", right_on="id")
    out = s.groupby("skill").agg(jobs=("job_id", "nunique"), median=("salary_mid", "median")).reset_index()
    return out[out["jobs"] >= min_jobs].sort_values("median", ascending=False).reset_index(drop=True)


def daily_trend(jobs: pd.DataFrame, skills: pd.DataFrame, top: int = 5) -> pd.DataFrame:
    """Vagas publicadas por dia para as `top` skills mais pedidas (para o gráfico de tendência)."""
    best = top_skills(skills, jobs, top)["skill"].tolist()
    s = skills_of(skills, jobs).merge(jobs[["id", "published_day"]], left_on="job_id", right_on="id")
    s = s[s["skill"].isin(best) & s["published_day"].notna()]
    return s.groupby(["published_day", "skill"]).size().rename("jobs").reset_index()


def kpis(jobs: pd.DataFrame) -> dict:
    n = len(jobs)
    return {
        "jobs": n,
        "companies": int(jobs["company"].nunique()),
        "remote_share": float((jobs["remote_type"] == "Remoto").mean()) if n else 0.0,
        "salary_share": float(jobs["salary_mid"].notna().mean()) if n else 0.0,
        "english_share": float(jobs["english_required"].mean()) if n else 0.0,
        "new_7d": int((jobs["first_seen"] >= jobs["first_seen"].max() - timedelta(days=7)).sum()) if n else 0,
    }
