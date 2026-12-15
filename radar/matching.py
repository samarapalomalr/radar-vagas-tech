"""Compatibilidade entre um currículo e as vagas.

Score (0–100) = 70% cobertura de skills + 30% similaridade de texto (TF-IDF).
- cobertura: das tecnologias que a vaga pede, quantas aparecem no currículo;
- similaridade: o quanto o vocabulário do currículo lembra o da vaga.
Também aponta as lacunas: tecnologias que mais aparecem nas vagas compatíveis
e que ainda não estão no currículo.
"""
from __future__ import annotations

import io

import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from radar.nlp.skills import extract_skills
from radar.nlp.text import strip_accents

W_SKILLS, W_TEXT = 0.7, 0.3


def read_resume(file_bytes: bytes, filename: str) -> str:
    """Texto de um currículo em PDF ou TXT."""
    if filename.lower().endswith(".pdf"):
        from pypdf import PdfReader

        reader = PdfReader(io.BytesIO(file_bytes))
        return "\n".join(page.extract_text() or "" for page in reader.pages)
    return file_bytes.decode("utf-8", errors="ignore")


def _prep(text: str) -> str:
    return strip_accents((text or "").lower())


def match_jobs(resume: str, jobs: pd.DataFrame, skills: pd.DataFrame, extra_skills: list[str] | None = None) -> pd.DataFrame:
    """Vagas ordenadas por compatibilidade, com skills em comum e que faltam."""
    mine = set(extract_skills(resume)) | set(extra_skills or [])
    if jobs.empty:
        return jobs.assign(score=[], matched=[], missing=[])

    by_job = skills[skills["job_id"].isin(jobs["id"])].groupby("job_id")["skill"].apply(list)
    job_skills = jobs["id"].map(by_job).apply(lambda v: v if isinstance(v, list) else [])

    coverage = job_skills.apply(lambda req: len(mine & set(req)) / len(req) if req else 0.0)

    docs = (jobs["title"].fillna("") + " " + jobs["description"].fillna("")).map(_prep).tolist()
    vec = TfidfVectorizer(max_features=20000, ngram_range=(1, 2), min_df=1, sublinear_tf=True)
    matrix = vec.fit_transform(docs + [_prep(resume)])
    sim = cosine_similarity(matrix[-1], matrix[:-1]).ravel()
    sim_scaled = sim / sim.max() if sim.max() > 0 else sim

    score = 100 * (W_SKILLS * coverage.to_numpy() + W_TEXT * sim_scaled)
    out = jobs.assign(
        score=np.round(score, 1),
        coverage=coverage.to_numpy(),
        matched=job_skills.apply(lambda req: [s for s in req if s in mine]).to_numpy(),
        missing=job_skills.apply(lambda req: [s for s in req if s not in mine]).to_numpy(),
    )
    return out.sort_values("score", ascending=False).reset_index(drop=True)


def skill_gaps(matches: pd.DataFrame, top_n_jobs: int = 50, n: int = 8) -> pd.DataFrame:
    """Skills que mais faltam entre as vagas mais compatíveis: o que estudar a seguir."""
    best = matches.head(top_n_jobs)
    if best.empty:
        return pd.DataFrame(columns=["skill", "jobs", "share"])
    counts = best["missing"].explode().dropna().value_counts()
    out = counts.rename_axis("skill").reset_index(name="jobs")
    out["share"] = out["jobs"] / len(best)
    return out.head(n)
