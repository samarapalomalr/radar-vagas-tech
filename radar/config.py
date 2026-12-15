"""Configuração do Radar de Vagas (caminhos, termos de busca e fontes)."""
from __future__ import annotations

import os
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = Path(os.getenv("RADAR_DATA_DIR", PROJECT_ROOT / "data"))
DB_PATH = Path(os.getenv("RADAR_DB", DATA_DIR / "radar.db"))
RAW_DIR = DATA_DIR / "raw"

USER_AGENT = "RadarDeVagas/1.0 (projeto de portfolio; github.com/samarapalomalr)"
GITHUB_TOKEN = os.getenv("GITHUB_TOKEN")  # opcional: aumenta o limite da API do GitHub

# Gupy: a busca exige um termo. Cada termo traz até GUPY_MAX_PER_TERM vagas.
GUPY_TERMS = [
    "desenvolvedor", "programador", "engenheiro de software", "software engineer",
    "full stack", "front-end", "back-end", "mobile", "devops", "cloud",
    "dados", "cientista de dados", "engenheiro de dados", "machine learning",
    "inteligência artificial", "qa", "analista de sistemas",
]
GUPY_MAX_PER_TERM = int(os.getenv("RADAR_GUPY_MAX", "200"))

# Remotive: 1 chamada por categoria (a API pede poucas chamadas por dia)
REMOTIVE_CATEGORIES = ["software-dev", "data", "devops", "qa"]

# Repositórios brasileiros que publicam vagas como issues
GITHUB_REPOS = [
    "backend-br/vagas",
    "frontendbr/vagas",
    "react-brasil/vagas",
    "androiddevbr/vagas",
    "phpdevbr/vagas",
    "CocoaHeadsBrasil/vagas",
]
GITHUB_MAX_PAGES = int(os.getenv("RADAR_GITHUB_PAGES", "3"))

# Vagas não vistas há mais de N dias deixam de ser consideradas "ativas"
ACTIVE_DAYS = int(os.getenv("RADAR_ACTIVE_DAYS", "45"))
