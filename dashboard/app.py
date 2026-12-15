"""Radar de Vagas Tech: dashboard (Streamlit + Plotly).

    streamlit run dashboard/app.py
"""
from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from radar import analytics as A  # noqa: E402
from radar import matching as M  # noqa: E402
from radar.config import ACTIVE_DAYS, DB_PATH  # noqa: E402
from radar.nlp.enrich import SENIORITY_ORDER  # noqa: E402
from radar.storage import load_jobs, load_runs  # noqa: E402

st.set_page_config(page_title="Radar de Vagas Tech", page_icon="🛰️", layout="wide")

ACCENT = "#22D3EE"
CATEGORY_COLORS = {
    "Linguagens": "#22D3EE", "Front-end": "#A78BFA", "Back-end": "#60A5FA", "Mobile": "#F472B6",
    "Bancos de dados": "#FBBF24", "Dados & BI": "#34D399", "IA & ML": "#F87171", "Cloud": "#38BDF8",
    "DevOps & Infra": "#FB923C", "Qualidade & Testes": "#A3E635", "Práticas": "#94A3B8", "Ferramentas": "#CBD5E1",
}
SOURCE_LABEL = {"gupy": "Gupy", "remotive": "Remotive", "github": "GitHub (vagas BR)"}

st.markdown("""
<style>
.block-container {padding-top: 1.5rem; max-width: 1350px;}
[data-testid="stMetric"] {background: #111A2E; border: 1px solid #1E2A44; border-radius: 16px; padding: 14px 16px;}
[data-testid="stMetricLabel"] p {color: #8EA0BF; font-weight: 600;}
[data-testid="stMetricValue"] {font-size: 1.7rem;}
.hero h1 {margin: 0; font-size: 2.1rem;}
.hero p {color: #8EA0BF; margin: .25rem 0 0;}
.pill {display: inline-block; background: rgba(34,211,238,.12); color: #67E8F9; border: 1px solid rgba(34,211,238,.35);
       border-radius: 999px; padding: 3px 11px; font-size: .8rem; font-weight: 600; margin: .6rem .4rem 0 0;}
.job {background: #111A2E; border: 1px solid #1E2A44; border-radius: 16px; padding: 14px 18px; margin-bottom: 10px;}
.job:hover {border-color: #22D3EE;}
.job h4 {margin: 0 0 2px; font-size: 1.02rem;}
.job .meta {color: #8EA0BF; font-size: .85rem;}
.score {float: right; font-weight: 800; font-size: 1.25rem; color: #22D3EE;}
.chip {display: inline-block; font-size: .72rem; padding: 2px 8px; border-radius: 999px; margin: 6px 4px 0 0;}
.ok {background: rgba(52,211,153,.14); color: #6EE7B7;}
.miss {background: rgba(248,113,113,.12); color: #FCA5A5;}
.neutral {background: #1E2A44; color: #CBD5E1;}
.bar {height: 6px; background: #1E2A44; border-radius: 99px; margin-top: 8px; overflow: hidden;}
.bar div {height: 100%; background: linear-gradient(90deg, #22D3EE, #A78BFA);}
a.joblink {color: #67E8F9; text-decoration: none; font-weight: 600;}
</style>
""", unsafe_allow_html=True)


def num(v: float, dec: int = 0) -> str:
    return f"{v:,.{dec}f}".replace(",", "X").replace(".", ",").replace("X", ".")


def pct(v: float, dec: int = 0) -> str:
    return f"{num(100 * v, dec)}%"


def money(v: float, cur: str = "BRL") -> str:
    if v is None or pd.isna(v):
        return "–"
    prefix = {"BRL": "R$", "USD": "US$", "EUR": "€"}.get(cur, cur)
    return f"{prefix} {num(v)}"


def chart(fig, height: int = 380) -> None:
    fig.update_layout(height=height, template="plotly_dark", paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                      margin=dict(l=10, r=10, t=44, b=10), font=dict(size=13), title_font=dict(size=15),
                      legend=dict(orientation="h", y=-0.18))
    try:
        st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})
    except Exception:
        st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})


def esc(text: str) -> str:
    return (str(text) if text is not None else "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


# ------------------------------------------------------------------ dados
@st.cache_data(ttl=600, show_spinner="Carregando vagas...")
def load():
    jobs, skills = load_jobs()
    runs = load_runs()
    return A.prepare(jobs), skills, runs


if not Path(DB_PATH).exists():
    st.error("Ainda não há vagas coletadas.")
    st.code("python -m radar.pipeline              # coleta das 3 fontes (~5 min)\n"
            "python -m radar.pipeline --gupy-max 30   # coleta rápida", language="bash")
    st.stop()

jobs_all, skills_all, runs = load()
if jobs_all.empty:
    st.warning("O banco existe, mas está vazio. Rode a coleta: python -m radar.pipeline")
    st.stop()

# ------------------------------------------------------------------ filtros
with st.sidebar:
    st.markdown("## 🛰️ Filtros")
    days = st.slider("Vagas vistas nos últimos (dias)", 3, 120, ACTIVE_DAYS)
    sources = st.multiselect("Fontes", sorted(jobs_all["source"].unique()), format_func=lambda s: SOURCE_LABEL.get(s, s),
                             placeholder="Todas")
    seniority = st.multiselect("Senioridade", [s for s in SENIORITY_ORDER + [A.NA] if s in set(jobs_all["seniority"])],
                               placeholder="Todas")
    remote = st.multiselect("Modalidade", sorted(jobs_all["remote_type"].unique()), placeholder="Todas")
    states = st.multiselect("Estado (UF)", sorted(s for s in jobs_all["state"].unique() if s != A.NA), placeholder="Todos")
    must = st.multiselect("Precisa ter as tecnologias", sorted(skills_all["skill"].unique()), placeholder="Nenhuma")
    text = st.text_input("Buscar no título ou empresa", placeholder="ex.: python, nubank")
    st.divider()
    if not runs.empty:
        last = pd.to_datetime(runs.iloc[0]["finished_at"])
        st.caption(f"**Última coleta:** {last:%d/%m/%Y %H:%M} UTC")
    st.caption("Fontes: Gupy (busca pública), [Remotive](https://remotive.com) e repositórios de vagas no GitHub.")

f = A.Filters(sources=sources, seniority=seniority, remote=remote, states=states, skills_all=must, text=text, days=days)
jobs = A.apply_filters(jobs_all, skills_all, f)

# ------------------------------------------------------------------ cabeçalho
k = A.kpis(jobs)
st.markdown(
    f"""<div class="hero"><h1>🛰️ Radar de Vagas Tech</h1>
    <p>O mercado de tecnologia em dados: o que as empresas estão pedindo, quanto pagam e quais vagas combinam com você.</p>
    <span class="pill">{num(len(jobs_all))} vagas no histórico</span>
    <span class="pill">{len(jobs_all['source'].unique())} fontes</span>
    <span class="pill">atualizado a cada coleta</span></div>""",
    unsafe_allow_html=True,
)
st.write("")

if jobs.empty:
    st.warning("Nenhuma vaga com esses filtros.")
    st.stop()

c = st.columns(5)
c[0].metric("Vagas", num(k["jobs"]))
c[1].metric("Empresas", num(k["companies"]))
c[2].metric("Remotas", pct(k["remote_share"]))
c[3].metric("Informam salário", pct(k["salary_share"]))
c[4].metric("Pedem inglês", pct(k["english_share"]))

tab_panorama, tab_skills, tab_salary, tab_me, tab_jobs = st.tabs(
    ["📊 Panorama", "🔥 Tecnologias em alta", "💰 Salários", "🎯 Vagas para mim", "🔎 Explorar vagas"])

# ================================================================== PANORAMA
with tab_panorama:
    left, right = st.columns(2)
    with left:
        d = A.distribution(jobs, "seniority", SENIORITY_ORDER)
        fig = px.bar(d, x="seniority", y="jobs", text=d["share"].map(pct), title="Vagas por senioridade",
                     labels={"seniority": "", "jobs": "vagas"}, color_discrete_sequence=[ACCENT])
        fig.update_traces(textposition="outside", cliponaxis=False)
        chart(fig)
    with right:
        d = A.distribution(jobs, "remote_type")
        fig = px.pie(d, names="remote_type", values="jobs", hole=0.6, title="Modalidade de trabalho",
                     color_discrete_sequence=["#22D3EE", "#A78BFA", "#FBBF24", "#64748B"])
        chart(fig)

    left, right = st.columns(2)
    with left:
        d = A.distribution(jobs[jobs["state"] != A.NA], "state").head(12).sort_values("jobs")
        fig = px.bar(d, x="jobs", y="state", orientation="h", title="Estados com mais vagas (não remotas)",
                     labels={"state": "", "jobs": "vagas"}, color_discrete_sequence=["#A78BFA"])
        chart(fig)
    with right:
        d = A.distribution(jobs, "contract")
        fig = px.bar(d, x="contract", y="jobs", title="Tipo de contrato", text=d["share"].map(pct),
                     labels={"contract": "", "jobs": "vagas"}, color_discrete_sequence=["#34D399"])
        fig.update_traces(textposition="outside", cliponaxis=False)
        chart(fig)

    daily = jobs.dropna(subset=["published_day"]).groupby(["published_day", "source"]).size().rename("jobs").reset_index()
    daily = daily[daily["published_day"] >= daily["published_day"].max() - pd.Timedelta(days=60)]
    daily["source"] = daily["source"].map(SOURCE_LABEL)
    fig = px.bar(daily, x="published_day", y="jobs", color="source", title="Vagas publicadas por dia (últimos 60 dias)",
                 labels={"published_day": "", "jobs": "vagas", "source": "Fonte"},
                 color_discrete_sequence=["#22D3EE", "#A78BFA", "#FBBF24"])
    chart(fig, 340)

# ================================================================== SKILLS
with tab_skills:
    cats = ["Todas"] + list(CATEGORY_COLORS)
    cat = st.radio("Categoria", cats, horizontal=True, label_visibility="collapsed")
    top = A.top_skills(skills_all, jobs, 25, None if cat == "Todas" else cat).sort_values("jobs")
    fig = px.bar(top, x="share", y="skill", color="category", orientation="h", color_discrete_map=CATEGORY_COLORS,
                 text=top["share"].map(pct), title="Tecnologias mais pedidas (% das vagas)",
                 labels={"share": "% das vagas", "skill": "", "category": "Categoria"})
    fig.update_traces(textposition="outside", cliponaxis=False)
    fig.update_xaxes(tickformat=".0%")
    chart(fig, 640)

    left, right = st.columns([1.2, 1])
    with left:
        heat = A.skills_by_seniority(skills_all, jobs, 15)
        if not heat.empty and heat.shape[1] > 0:
            fig = px.imshow(heat, color_continuous_scale=["#0B1220", "#155E75", "#22D3EE"], aspect="auto",
                            text_auto=".0%", title="O que cada nível precisa saber",
                            labels={"x": "", "y": "", "color": "% das vagas"})
            fig.update_layout(coloraxis_showscale=False)
            chart(fig, 520)
    with right:
        options = A.top_skills(skills_all, jobs, 40)["skill"].tolist()
        if options:
            chosen = st.selectbox("Quem pede…", options, index=0)
            co = A.co_occurrence(skills_all, jobs, chosen, 12).sort_values("share")
            fig = px.bar(co, x="share", y="skill", orientation="h", text=co["share"].map(pct),
                         title=f"…{chosen} também costuma pedir", labels={"share": "", "skill": ""},
                         color_discrete_sequence=["#A78BFA"])
            fig.update_traces(textposition="outside", cliponaxis=False)
            fig.update_xaxes(tickformat=".0%")
            chart(fig, 470)

# ================================================================== SALÁRIOS
with tab_salary:
    st.caption(f"Só {pct(k['salary_share'])} das vagas filtradas informam salário. Os valores são mensais; "
               "faixas anuais foram divididas por 12.")
    brl = A.salary_by_seniority(jobs, "BRL")
    if len(brl) >= 3:
        left, right = st.columns(2)
        with left:
            order = [s for s in SENIORITY_ORDER + [A.NA] if s in set(brl["seniority"])]
            fig = px.box(brl, x="seniority", y="salary_mid", points="all", category_orders={"seniority": order},
                         hover_data=["title", "company"], title="Salário mensal por senioridade (R$)",
                         labels={"seniority": "", "salary_mid": "R$/mês"}, color_discrete_sequence=[ACCENT])
            chart(fig, 430)
        with right:
            sk = A.salary_by_skill(skills_all, jobs, "BRL", min_jobs=3).head(15).sort_values("median")
            if not sk.empty:
                fig = px.bar(sk, x="median", y="skill", orientation="h", title="Mediana salarial por tecnologia (R$)",
                             text=sk["median"].map(lambda v: money(v)), labels={"median": "R$/mês", "skill": ""},
                             color_discrete_sequence=["#34D399"])
                fig.update_traces(textposition="outside", cliponaxis=False)
                chart(fig, 430)
            else:
                st.info("Poucas vagas com salário por tecnologia (mínimo de 3 por tecnologia).")
    else:
        st.info("Poucas vagas em reais informam salário com esses filtros.")

    usd = A.salary_by_seniority(jobs, "USD")
    if len(usd) >= 3:
        fig = px.box(usd, x="seniority", y="salary_mid", points="all", hover_data=["title", "company"],
                     title="Vagas internacionais remotas: salário mensal (US$)",
                     labels={"seniority": "", "salary_mid": "US$/mês"}, color_discrete_sequence=["#A78BFA"])
        chart(fig, 380)

# ================================================================== PARA MIM
with tab_me:
    st.markdown("Cole o seu currículo (ou envie o PDF). O radar identifica as suas tecnologias, "
                "calcula a compatibilidade com cada vaga e mostra o que vale estudar a seguir. "
                "**Nada é salvo:** o texto fica só nesta sessão.")
    left, right = st.columns([1.4, 1])
    with left:
        resume = st.text_area("Currículo / resumo das suas habilidades", height=180,
                              placeholder="Ex.: Desenvolvedora Python com Django, PostgreSQL, Docker e Git...")
    with right:
        up = st.file_uploader("…ou envie o currículo (PDF ou TXT)", type=["pdf", "txt"])
        extra = st.multiselect("Tecnologias que você também conhece", sorted(skills_all["skill"].unique()))
        level = st.multiselect("Níveis de interesse", SENIORITY_ORDER, placeholder="Todos")
    if up is not None:
        resume = (resume or "") + "\n" + M.read_resume(up.getvalue(), up.name)

    if resume.strip() or extra:
        pool = jobs[jobs["seniority"].isin(level)] if level else jobs
        matches = M.match_jobs(resume, pool, skills_all, extra)
        mine = sorted(set(M.extract_skills(resume)) | set(extra))
        st.markdown("**Suas tecnologias detectadas:** " + " ".join(f'<span class="chip ok">{esc(s)}</span>' for s in mine),
                    unsafe_allow_html=True)
        st.write("")
        col_jobs, col_gap = st.columns([1.6, 1])
        with col_jobs:
            st.markdown(f"#### 🎯 As {min(12, len(matches))} vagas mais compatíveis")
            for _, r in matches.head(12).iterrows():
                where = " · ".join(x for x in [r["remote_type"], r["state"] if r["state"] != A.NA else None,
                                                r["seniority"] if r["seniority"] != A.NA else None] if x)
                chips = "".join(f'<span class="chip ok">✓ {esc(s)}</span>' for s in r["matched"][:8])
                chips += "".join(f'<span class="chip miss">✗ {esc(s)}</span>' for s in r["missing"][:6])
                via = " · via Remotive" if r["source"] == "remotive" else ""
                st.markdown(
                    f'<div class="job"><span class="score">{num(r["score"])}%</span>'
                    f'<h4>{esc(r["title"])}</h4><div class="meta">{esc(r["company"])} · {esc(where)}{via}</div>'
                    f'{chips}<div class="bar"><div style="width:{max(2, r["score"])}%"></div></div>'
                    f'<div style="margin-top:8px"><a class="joblink" href="{esc(r["url"])}" target="_blank">Ver vaga ↗</a></div></div>',
                    unsafe_allow_html=True)
        with col_gap:
            st.markdown("#### 📚 O que estudar a seguir")
            gaps = M.skill_gaps(matches, 50)
            if gaps.empty:
                st.success("As vagas mais compatíveis já batem com as suas tecnologias!")
            else:
                g = gaps.sort_values("share")
                fig = px.bar(g, x="share", y="skill", orientation="h", text=g["share"].map(pct),
                             title="Aparecem nas vagas compatíveis e faltam no currículo",
                             labels={"share": "", "skill": ""}, color_discrete_sequence=["#F87171"])
                fig.update_traces(textposition="outside", cliponaxis=False)
                fig.update_xaxes(tickformat=".0%")
                chart(fig, 420)
    else:
        st.info("Escreva ou envie o currículo para ver as vagas que mais combinam com você.")

# ================================================================== EXPLORAR
with tab_jobs:
    view = jobs.sort_values("first_seen", ascending=False)
    sk = skills_all.groupby("job_id")["skill"].apply(lambda s: ", ".join(s))
    table = pd.DataFrame({
        "Vaga": view["title"],
        "Empresa": view["company"],
        "Senioridade": view["seniority"],
        "Modalidade": view["remote_type"],
        "UF": view["state"],
        "Contrato": view["contract"],
        "Salário/mês": [money(a, c) if pd.notna(a) else "" for a, c in zip(view["salary_mid"], view["salary_currency"])],
        "Tecnologias": view["id"].map(sk).fillna(""),
        "Fonte": view["source"].map(SOURCE_LABEL),
        "Link": view["url"],
    })
    kwargs = dict(hide_index=True, height=620,
                  column_config={"Link": st.column_config.LinkColumn("Link", display_text="abrir ↗")})
    try:
        st.dataframe(table, width="stretch", **kwargs)
    except Exception:
        st.dataframe(table, use_container_width=True, **kwargs)
    st.download_button("⬇️ Baixar CSV", table.to_csv(index=False).encode("utf-8"), "vagas_radar.csv", "text/csv")
