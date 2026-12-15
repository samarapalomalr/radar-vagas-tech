"""Limpeza de texto: HTML → texto, acentos, espaços."""
from __future__ import annotations

import html
import re
import unicodedata

from bs4 import BeautifulSoup


def html_to_text(raw: str | None) -> str:
    if not raw:
        return ""
    if "<" in raw and ">" in raw:
        soup = BeautifulSoup(raw, "html.parser")
        for br in soup.find_all(["br", "p", "li", "div", "h1", "h2", "h3", "h4"]):
            br.append("\n")
        raw = soup.get_text()
    raw = html.unescape(raw)
    raw = re.sub(r"[ \t\r\f\v]+", " ", raw)
    raw = re.sub(r"\n\s*\n+", "\n\n", raw)
    return raw.strip()


def strip_accents(text: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", text) if not unicodedata.combining(c))


def normalize_key(text: str | None) -> str:
    """Chave para comparar textos: minúsculas, sem acentos e sem pontuação."""
    t = strip_accents((text or "").lower())
    return re.sub(r"[^a-z0-9]+", " ", t).strip()
