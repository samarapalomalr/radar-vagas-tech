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

# identidade "radar": verde fósforo + âmbar sobre preto, com tons de apoio frios
ACCENT = "#A3E635"      # verde fósforo
AMBER = "#F59E0B"
TEAL = "#2DD4BF"
CORAL = "#FB7185"
MUTED = "#4B5563"
CATEGORY_COLORS = {
    "Linguagens": "#A3E635", "Front-end": "#2DD4BF", "Back-end": "#84CC16", "Mobile": "#FB7185",
    "Bancos de dados": "#F59E0B", "Dados & BI": "#FACC15", "IA & ML": "#F97316", "Cloud": "#5EEAD4",
    "DevOps & Infra": "#FDBA74", "Qualidade & Testes": "#BEF264", "Práticas": "#9CA3AF", "Ferramentas": "#6B7280",
}
SOURCE_LABEL = {"gupy": "Gupy", "remotive": "Remotive", "github": "GitHub (vagas BR)"}

def html(markup: str) -> None:
    """Renderiza HTML/CSS. O markdown do Streamlit transforma linhas em branco ou recuadas
    em texto comum, então tudo vai numa sequência de linhas sem recuo e sem linhas vazias."""
    st.markdown("\n".join(line.strip() for line in markup.splitlines() if line.strip()), unsafe_allow_html=True)


html("""
<style>
@import url('https://fonts.googleapis.com/css2?family=JetBrains+Mono:wght@400;600;800&family=Space+Grotesk:wght@400;500;700&display=swap');
:root {--bg:#06080A; --panel:#0C1110; --line:#1A2420; --lime:#A3E635; --amber:#F59E0B; --dim:#7C8A83; --text:#E5F2E9;}
html, body, [data-testid="stAppViewContainer"] {
  background:
    radial-gradient(1200px 500px at 15% -10%, rgba(163,230,53,.07), transparent 60%),
    linear-gradient(rgba(163,230,53,.035) 1px, transparent 1px) 0 0/34px 34px,
    linear-gradient(90deg, rgba(163,230,53,.035) 1px, transparent 1px) 0 0/34px 34px,
    var(--bg) !important;
  font-family: 'Space Grotesk', sans-serif;
}
[data-testid="stHeader"] {background: transparent;}
.block-container {padding-top: 1.2rem; max-width: 1380px;}
h1, h2, h3, h4 {font-family: 'Space Grotesk', sans-serif; letter-spacing: -.01em;}

/* sidebar */
[data-testid="stSidebar"] {background: #080C0B; border-right: 1px solid var(--line);}
[data-testid="stSidebar"] h2 {font-family: 'JetBrains Mono', monospace; font-size: .95rem; letter-spacing: .14em;
  text-transform: uppercase; color: var(--lime);}

/* hero com radar */
.hero {display: flex; align-items: center; gap: 28px; padding: 22px 26px; margin-bottom: 18px;
  border: 1px solid var(--line); border-radius: 4px; background: linear-gradient(120deg, rgba(12,17,16,.95), rgba(8,12,11,.85));
  position: relative; overflow: hidden;}
.hero::after {content: ""; position: absolute; inset: 0; pointer-events: none;
  background: repeating-linear-gradient(0deg, rgba(255,255,255,.018) 0 1px, transparent 1px 3px);}
.radar {width: 118px; height: 118px; flex: 0 0 118px; border-radius: 50%; position: relative;
  background: radial-gradient(circle, transparent 0 22%, rgba(163,230,53,.25) 22.5% 23%, transparent 23.5% 47%,
              rgba(163,230,53,.25) 47.5% 48%, transparent 48.5% 72%, rgba(163,230,53,.25) 72.5% 73%, transparent 73.5%),
              #07100A;
  border: 1px solid rgba(163,230,53,.45); box-shadow: 0 0 30px rgba(163,230,53,.15) inset, 0 0 22px rgba(163,230,53,.08);}
.radar::before {content: ""; position: absolute; inset: 0; border-radius: 50%;
  background: conic-gradient(from 0deg, rgba(163,230,53,.55), rgba(163,230,53,0) 70deg, transparent 360deg);
  animation: sweep 3.2s linear infinite;}
.radar::after {content: ""; position: absolute; left: 50%; top: 0; bottom: 0; width: 1px; background: rgba(163,230,53,.25);
  box-shadow: 0 0 0 0 transparent;}
.blip {position: absolute; width: 6px; height: 6px; border-radius: 50%; background: var(--amber);
  box-shadow: 0 0 10px var(--amber); animation: blink 3.2s ease-in-out infinite;}
@keyframes sweep {to {transform: rotate(360deg);}}
@keyframes blink {0%, 100% {opacity: .15;} 45% {opacity: 1;}}
.eyebrow {font-family: 'JetBrains Mono', monospace; font-size: .74rem; letter-spacing: .22em; text-transform: uppercase;
  color: var(--lime); margin-bottom: 6px;}
.eyebrow .live {display: inline-block; width: 7px; height: 7px; border-radius: 50%; background: var(--lime);
  box-shadow: 0 0 8px var(--lime); margin-right: 8px; animation: blink 1.6s infinite;}
.hero h1 {margin: 0; font-size: 2.35rem; font-weight: 700; color: var(--text);}
.hero h1 span {color: var(--lime);}
.hero p {color: var(--dim); margin: .3rem 0 0; max-width: 760px;}
.tag {display: inline-block; font-family: 'JetBrains Mono', monospace; font-size: .74rem; color: var(--amber);
  border: 1px solid rgba(245,158,11,.4); padding: 3px 9px; margin: 12px 8px 0 0; border-radius: 2px;}

/* KPIs em estilo instrumento */
.kpis {display: grid; grid-template-columns: repeat(5, 1fr); gap: 12px; margin-bottom: 8px;}
.kpi {position: relative; background: var(--panel); border: 1px solid var(--line); padding: 14px 16px 12px; border-radius: 3px;}
.kpi::before, .kpi::after {content: ""; position: absolute; width: 10px; height: 10px; border-color: var(--lime); border-style: solid;}
.kpi::before {top: -1px; left: -1px; border-width: 2px 0 0 2px;}
.kpi::after {bottom: -1px; right: -1px; border-width: 0 2px 2px 0;}
.kpi .k {font-family: 'JetBrains Mono', monospace; font-size: .7rem; letter-spacing: .16em; text-transform: uppercase; color: var(--dim);}
.kpi .v {font-family: 'JetBrains Mono', monospace; font-size: 1.85rem; font-weight: 800; color: var(--text); margin-top: 4px;}
.kpi .meter {height: 3px; background: #18211D; margin-top: 8px;}
.kpi .meter div {height: 100%; background: var(--lime); box-shadow: 0 0 8px rgba(163,230,53,.6);}
@media (max-width: 900px) {.kpis {grid-template-columns: repeat(2, 1fr);} .radar {display: none;}}

/* abas */
.stTabs [data-baseweb="tab-list"] {gap: 4px; border-bottom: 1px solid var(--line);}
.stTabs [data-baseweb="tab"] {font-family: 'JetBrains Mono', monospace; font-size: .8rem; letter-spacing: .06em;
  text-transform: uppercase; padding: 8px 14px; color: var(--dim);}
.stTabs [aria-selected="true"] {color: var(--lime) !important; background: rgba(163,230,53,.07);}
.stTabs [data-baseweb="tab-highlight"] {background: var(--lime);}

/* painéis dos gráficos */
[data-testid="stPlotlyChart"] {background: var(--panel); border: 1px solid var(--line); border-radius: 3px; padding: 6px 4px;}

/* cartões de vaga */
.job {background: var(--panel); border: 1px solid var(--line); border-left: 3px solid var(--lime); border-radius: 3px;
  padding: 14px 18px; margin-bottom: 10px; transition: border-color .15s, transform .15s;}
.job:hover {border-color: rgba(163,230,53,.6); transform: translateX(2px);}
.job h4 {margin: 0 0 2px; font-size: 1.02rem; color: var(--text);}
.job .meta {color: var(--dim); font-size: .85rem;}
.score {float: right; font-family: 'JetBrains Mono', monospace; font-weight: 800; font-size: 1.3rem; color: var(--lime);
  text-shadow: 0 0 12px rgba(163,230,53,.45);}
.chip {display: inline-block; font-family: 'JetBrains Mono', monospace; font-size: .7rem; padding: 2px 8px;
  border-radius: 2px; margin: 6px 4px 0 0;}
.ok {background: rgba(163,230,53,.1); color: #BEF264; border: 1px solid rgba(163,230,53,.3);}
.miss {background: rgba(251,113,133,.08); color: #FDA4AF; border: 1px solid rgba(251,113,133,.28);}
.neutral {background: #18211D; color: #CBD5E1;}
.bar {height: 4px; background: #18211D; margin-top: 10px; overflow: hidden;}
.bar div {height: 100%; background: linear-gradient(90deg, var(--lime), var(--amber));}
a.joblink {font-family: 'JetBrains Mono', monospace; font-size: .8rem; color: var(--amber); text-decoration: none; letter-spacing: .05em;}
a.joblink:hover {text-decoration: underline;}
</style>
""")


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
                      margin=dict(l=12, r=16, t=48, b=10), font=dict(family="JetBrains Mono, monospace", size=12, color="#C9D6CF"),
                      title_font=dict(family="Space Grotesk, sans-serif", size=15, color="#E5F2E9"),
                      legend=dict(orientation="h", y=-0.18), bargap=0.32,
                      hoverlabel=dict(bgcolor="#0C1110", bordercolor="#A3E635", font_family="JetBrains Mono"))
    fig.update_xaxes(gridcolor="#16201C", zerolinecolor="#1F2B26", linecolor="#1F2B26")
    fig.update_yaxes(gridcolor="#16201C", zerolinecolor="#1F2B26", linecolor="#1F2B26")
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
last_run = f"{pd.to_datetime(runs.iloc[0]['finished_at']):%d/%m %H:%M} UTC" if not runs.empty else "–"
html(
    f"""<div class="hero">
      <div class="radar"><span class="blip" style="left:68%;top:30%"></span>
        <span class="blip" style="left:28%;top:62%;animation-delay:1.1s"></span>
        <span class="blip" style="left:58%;top:74%;animation-delay:2.2s"></span></div>
      <div><div class="eyebrow"><span class="live"></span>varredura ativa · última coleta {last_run}</div>
        <h1>Radar de Vagas <span>Tech</span></h1>
        <p>O mercado de tecnologia em dados: o que as empresas estão pedindo, quanto pagam e quais vagas combinam com você.</p>
        <span class="tag">{num(len(jobs_all))} vagas no histórico</span><span class="tag">{len(jobs_all['source'].unique())} fontes</span>
        <span class="tag">gupy · remotive · github</span></div>
    </div>"""
)

if jobs.empty:
    st.warning("Nenhuma vaga com esses filtros.")
    st.stop()


def kpi(label: str, value: str, share: float | None = None) -> str:
    meter = f'<div class="meter"><div style="width:{max(2, 100 * share):.0f}%"></div></div>' if share is not None else ""
    return f'<div class="kpi"><div class="k">{label}</div><div class="v">{value}</div>{meter}</div>'


st.markdown(
    '<div class="kpis">'
    + kpi("Vagas", num(k["jobs"]), k["jobs"] / max(1, len(jobs_all)))
    + kpi("Empresas", num(k["companies"]))
    + kpi("Remotas", pct(k["remote_share"]), k["remote_share"])
    + kpi("Informam salário", pct(k["salary_share"]), k["salary_share"])
    + kpi("Pedem inglês", pct(k["english_share"]), k["english_share"])
    + "</div>",
    unsafe_allow_html=True,
)

tab_panorama, tab_skills, tab_salary, tab_me, tab_jobs = st.tabs(
    ["Panorama", "Tecnologias em alta", "Salários", "Vagas para mim", "Explorar vagas"])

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
                     color_discrete_sequence=[ACCENT, TEAL, AMBER, MUTED])
        chart(fig)

    left, right = st.columns(2)
    with left:
        d = A.distribution(jobs[jobs["state"] != A.NA], "state").head(12).sort_values("jobs")
        fig = px.bar(d, x="jobs", y="state", orientation="h", title="Estados com mais vagas (não remotas)",
                     labels={"state": "", "jobs": "vagas"}, color_discrete_sequence=[AMBER])
        chart(fig)
    with right:
        d = A.distribution(jobs, "contract")
        fig = px.bar(d, x="contract", y="jobs", title="Tipo de contrato", text=d["share"].map(pct),
                     labels={"contract": "", "jobs": "vagas"}, color_discrete_sequence=[TEAL])
        fig.update_traces(textposition="outside", cliponaxis=False)
        chart(fig)

    daily = jobs.dropna(subset=["published_day"]).groupby(["published_day", "source"]).size().rename("jobs").reset_index()
    daily = daily[daily["published_day"] >= daily["published_day"].max() - pd.Timedelta(days=60)]
    daily["source"] = daily["source"].map(SOURCE_LABEL)
    fig = px.bar(daily, x="published_day", y="jobs", color="source", title="Vagas publicadas por dia (últimos 60 dias)",
                 labels={"published_day": "", "jobs": "vagas", "source": "Fonte"},
                 color_discrete_sequence=[ACCENT, AMBER, TEAL])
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
            fig = px.imshow(heat, color_continuous_scale=["#0A0F0D", "#3F6212", "#A3E635"], aspect="auto",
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
                         color_discrete_sequence=[AMBER])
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
                             color_discrete_sequence=[TEAL])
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
                     labels={"seniority": "", "salary_mid": "US$/mês"}, color_discrete_sequence=[AMBER])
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
                             labels={"share": "", "skill": ""}, color_discrete_sequence=[CORAL])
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