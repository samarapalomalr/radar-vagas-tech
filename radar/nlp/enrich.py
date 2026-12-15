"""Inferência de atributos da vaga a partir de título, rótulos e descrição:
senioridade, contrato, modalidade, UF, faixa salarial e exigência de inglês."""
from __future__ import annotations

import re

from radar.nlp.text import normalize_key, strip_accents

UF_BY_NAME = {
    "acre": "AC", "alagoas": "AL", "amapa": "AP", "amazonas": "AM", "bahia": "BA", "ceara": "CE",
    "distrito federal": "DF", "espirito santo": "ES", "goias": "GO", "maranhao": "MA", "mato grosso": "MT",
    "mato grosso do sul": "MS", "minas gerais": "MG", "para": "PA", "paraiba": "PB", "parana": "PR",
    "pernambuco": "PE", "piaui": "PI", "rio de janeiro": "RJ", "rio grande do norte": "RN",
    "rio grande do sul": "RS", "rondonia": "RO", "roraima": "RR", "santa catarina": "SC", "sao paulo": "SP",
    "sergipe": "SE", "tocantins": "TO",
}
UFS = set(UF_BY_NAME.values())

SENIORITY_ORDER = ["Estágio", "Júnior", "Pleno", "Sênior", "Especialista", "Liderança"]

_SENIORITY_PATTERNS = [
    ("Estágio", r"\b(estagi[oa]rio?a?|estagio|intern(ship)?|trainee|aprendiz)\b"),
    ("Liderança", r"\b(tech lead|lider tecnic[oa]|lideranca|head|gerente|coordenador[a]?|manager|engineering manager|team lead|lead)\b"),
    ("Especialista", r"\b(especialista|staff|principal|arquitet[oa]|architect)\b"),
    ("Sênior", r"\b(senior|sr|iii)\b"),
    ("Pleno", r"\b(pleno|pl|mid[- ]?level|ii)\b"),
    ("Júnior", r"\b(junior|jr|i|entry[- ]level)\b"),
]


def infer_seniority(title: str, labels: list[str] | None = None, description: str = "") -> str | None:
    """Prioridade: título → rótulos → frases do tipo 'nível pleno' na descrição."""
    for text in (title, " ".join(labels or [])):
        key = normalize_key(text)
        for level, pattern in _SENIORITY_PATTERNS:
            if re.search(pattern, key):
                return level
    desc = normalize_key(description)
    m = re.search(r"\b(?:nivel|vaga|perfil|posicao)\s+(estagio|junior|pleno|senior|especialista)\b", desc)
    if m:
        return {"estagio": "Estágio", "junior": "Júnior", "pleno": "Pleno", "senior": "Sênior",
                "especialista": "Especialista"}[m.group(1)]
    return None


GUPY_CONTRACT = {
    "vacancy_type_effective": "CLT",
    "vacancy_legal_entity": "PJ",
    "vacancy_type_internship": "Estágio",
    "vacancy_type_trainee": "Trainee",
    "vacancy_type_apprentice": "Jovem aprendiz",
    "vacancy_type_temporary": "Temporário",
    "vacancy_type_freelancer": "Freelancer",
    "vacancy_type_autonomous": "Autônomo",
    "vacancy_type_talent_pool": "Banco de talentos",
    "vacancy_type_associate": "Associado",
    "vacancy_type_summer": "Temporário",
}


def infer_contract(text: str) -> str | None:
    key = normalize_key(text)
    if re.search(r"\bclt\b", key):
        return "CLT"
    if re.search(r"\b(pj|pessoa juridica|contractor|independent contractor)\b", key):
        return "PJ"
    if re.search(r"\b(estagio|estagiari[oa]|internship)\b", key):
        return "Estágio"
    if re.search(r"\b(freela|freelancer|freelance)\b", key):
        return "Freelancer"
    if re.search(r"\b(full[- ]?time)\b", key):
        return "Tempo integral"
    return None


def infer_remote(text: str) -> str | None:
    key = normalize_key(text)
    if re.search(r"\b(hibrido|hybrid)\b", key):
        return "Híbrido"
    if re.search(r"\b(remoto|remota|remote|home office|100 online|anywhere)\b", key):
        return "Remoto"
    if re.search(r"\b(presencial|on site|onsite|in office)\b", key):
        return "Presencial"
    return None


def infer_state(text: str) -> str | None:
    """UF a partir de trechos como '[São Paulo/SP]', 'Belo Horizonte - MG' ou 'Curitiba, Paraná'."""
    raw = strip_accents(text or "")
    for m in re.finditer(r"(?:[/\-,(|]\s*|\[|\s)([A-Z]{2})(?=\s*[\])/|,.(\-]|\s*$)", raw):
        if m.group(1) in UFS:
            return m.group(1)
    key = normalize_key(text)
    for name in sorted(UF_BY_NAME, key=len, reverse=True):
        if re.search(rf"\b{name}\b", key):
            return UF_BY_NAME[name]
    return None


def english_required(text: str) -> bool:
    key = normalize_key(text)
    return bool(re.search(
        r"\bingles\s+(avancado|fluente|intermediario|tecnico|para conversacao)\b|\b(fluent|advanced|proficient)\s+english\b"
        r"|\benglish\s+(fluency|proficiency)\b|\bfluencia em ingles\b", key))


# ------------------------------------------------------------------ salário
_CUR = r"(?:R\$|BRL|US\$|USD|U\$|\$|€|EUR)"
_NUM = r"(\d{1,3}(?:[.,]\d{3})+(?:[.,]\d{1,2})?|\d+(?:[.,]\d+)?)\s*(k|mil)?\b"
_SALARY = re.compile(
    rf"(?P<cur>{_CUR})\s*{_NUM}(?:\s*(?:-|–|a|até|to|e)\s*(?:{_CUR}\s*)?{_NUM})?",
    re.IGNORECASE,
)


def _to_number(num: str, suffix: str | None) -> float:
    num = num.strip()
    if re.fullmatch(r"\d{1,3}(?:[.,]\d{3})+", num):          # 5.000 ou 5,000
        value = float(re.sub(r"[.,]", "", num))
    elif re.fullmatch(r"\d{1,3}(?:[.,]\d{3})+[.,]\d{1,2}", num):  # 5.000,00 / 5,000.00
        value = float(re.sub(r"[.,]", "", num[:-3])) + float("0." + num[-2:])
    else:
        value = float(num.replace(",", "."))
    if suffix and suffix.lower() in ("k", "mil"):
        value *= 1000
    return value


def parse_salary(text: str) -> tuple[float | None, float | None, str | None]:
    """Primeira faixa salarial do texto, normalizada para valor mensal.
    Valores anuais (ex.: USD 90k-120k) são divididos por 12."""
    if not text:
        return None, None, None
    for m in _SALARY.finditer(text):
        cur = (m.group("cur") or "").upper()
        currency = "BRL" if cur in ("R$", "BRL") else "EUR" if cur in ("€", "EUR") else "USD"
        # grupos: moeda, valor1, sufixo1, valor2, sufixo2
        _, n1, s1, n2, s2 = m.groups()
        try:
            low = _to_number(n1, s1)
            high = _to_number(n2, s2) if n2 else low
        except ValueError:
            continue
        if high < low:
            low, high = high, low
        if low < 500:  # "R$ 50" de vale, "$5" etc. não são salários
            continue
        annual_threshold = 60000 if currency == "BRL" else 25000
        if low >= annual_threshold:
            low, high = low / 12, high / 12
        if high > 200000:
            continue
        return round(low, 2), round(high, 2), currency
    return None, None, None
