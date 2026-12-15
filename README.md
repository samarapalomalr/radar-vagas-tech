# 🛰️ Radar de Vagas Tech

> O mercado de tecnologia em dados: o que as empresas estão pedindo, quanto pagam e quais vagas combinam com o seu currículo.

![Python](https://img.shields.io/badge/Python-3.11+-3776AB?logo=python&logoColor=white)
![Streamlit](https://img.shields.io/badge/Streamlit-FF4B4B?logo=streamlit&logoColor=white)
![Plotly](https://img.shields.io/badge/Plotly-3F4F75?logo=plotly&logoColor=white)
![scikit-learn](https://img.shields.io/badge/scikit--learn-F7931E?logo=scikitlearn&logoColor=white)
![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)
![CI](https://github.com/samarapalomalr/radar-vagas-tech/actions/workflows/ci.yml/badge.svg)

![Demonstração do Radar de Vagas Tech](docs/demo.gif)

🎬 [Assista ao vídeo de demonstração em alta qualidade (47 s)](docs/radar-demo.mp4)

O Radar coleta vagas de tecnologia de **três fontes públicas** e extrai de cada descrição as **tecnologias**, a **senioridade**, a **modalidade**, o **estado**, o **contrato**, a **faixa salarial** e se a vaga **pede inglês**. Tudo vai para um banco com histórico. Um dashboard mostra as tendências e faz o **match entre o seu currículo e as vagas**.

## 📈 Primeira coleta

**781 vagas** de **383 empresas** em uma única execução: 34% remotas, 8% informam salário e 12% pedem inglês. São Paulo concentra a maior parte das vagas presenciais e híbridas, e 72% das vagas são CLT.

## ✨ O que ele responde

| Aba | Pergunta |
|---|---|
| 📊 **Panorama** | Quantas vagas existem por senioridade, modalidade, estado e contrato? Como o volume muda dia a dia? |
| 🔥 **Tecnologias em alta** | Quais as tecnologias mais pedidas? O que um júnior precisa saber em comparação com um sênior? Quem pede Python também pede o quê? |
| 💰 **Salários** | Qual a faixa salarial por senioridade? Quais tecnologias pagam mais? (vagas em reais e vagas internacionais em dólar) |
| 🎯 **Vagas para mim** | Cole o currículo ou envie o PDF: veja as vagas mais compatíveis, o que você já tem e o que falta, e **o que estudar a seguir** |
| 🔎 **Explorar** | Tabela com todas as vagas filtradas, links e exportação em CSV |

## 🏗️ Arquitetura

```mermaid
flowchart LR
    A[Gupy<br/>portal público] --> C
    B[Remotive<br/>API pública] --> C
    G[GitHub Issues<br/>backend-br, frontendbr...] --> C
    C[Coletores<br/>retry + rate limit] --> N[Normalização<br/>modelo Job]
    N --> E[Enriquecimento NLP<br/>100+ skills, senioridade,<br/>salário, UF, inglês]
    E --> D[(SQLite<br/>histórico + dedup)]
    D --> AN[Analytics<br/>pandas]
    D --> M[Matching<br/>cobertura + TF-IDF]
    AN --> S[Dashboard<br/>Streamlit + Plotly]
    M --> S
    GH[GitHub Actions<br/>cron diário] -.-> C
```

**Destaques técnicos**

- **Coletores plugáveis**: cada fonte implementa `fetch()` e `normalize()`. O cliente HTTP tem retry com backoff, intervalo entre chamadas e guarda o JSON bruto para auditoria. Um registro com erro não derruba a coleta.
- **Leitura do portal da Gupy**: o portal é feito em Next.js e entrega as vagas prontas dentro do HTML da página de busca. O coletor lê esse bloco de dados (`__NEXT_DATA__`), segue a paginação e para sozinho quando as vagas começam a se repetir.
- **Extração de skills por taxonomia** (`radar/resources/skills.yml`): mais de 100 tecnologias em 12 categorias, com regex cuidadosas para nomes ambíguos (`Go`, `R`, `C`, `Java` × `JavaScript`, `React` × `React Native`, `Scala` × "escala 6x1").
- **Heurísticas em PT e EN**: senioridade (inclusive "Dev II", "Tech Lead"), contrato (CLT/PJ/Estágio), UF a partir do título ("[São Paulo/SP]"), salário ("R$ 7 mil a 9 mil", "$120k – $150k" anual → mensal) e exigência de inglês ("inglês avançado" sim, "inglês é diferencial" não).
- **Histórico e deduplicação**: cada vaga tem `first_seen` e `last_seen`. A mesma vaga publicada em duas fontes é detectada por título e empresa normalizados.
- **Match de currículo**: score = 70% × cobertura das tecnologias da vaga + 30% × similaridade TF-IDF do texto. A lista de lacunas mostra as tecnologias que mais aparecem nas vagas compatíveis e faltam no currículo.
- **Qualidade**: 53 testes (pytest) com fixtures no formato real das fontes (incluindo um trecho de uma página real do portal da Gupy), sem acesso à rede. CI no GitHub Actions.
- **Dados vivos**: um workflow agendado roda a coleta todo dia e faz commit do banco atualizado. O deploy no Streamlit Cloud se atualiza sozinho.

## 🚀 Como rodar

```bash
git clone https://github.com/samarapalomalr/radar-vagas-tech.git
cd radar-vagas-tech
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt

python -m radar.pipeline            # coleta completa (~5 min)
# python -m radar.pipeline --gupy-max 30            # coleta rápida
# python -m radar.pipeline --sources remotive github

streamlit run dashboard/app.py
pytest                              # testes
```

Opcional: `export GITHUB_TOKEN=...` aumenta o limite da API do GitHub de 60 para 5.000 requisições por hora.

## 📁 Estrutura

```
radar/
├── collectors/        # gupy.py, remotive.py, github_repos.py (+ base.py)
├── nlp/               # skills.py (taxonomia), enrich.py (heurísticas), text.py
├── resources/skills.yml
├── storage.py         # SQLite: jobs, job_skills, runs
├── pipeline.py        # CLI de coleta
├── analytics.py       # agregações para o dashboard
└── matching.py        # currículo × vagas
dashboard/app.py       # Streamlit
tests/                 # pytest + fixtures das APIs
.github/workflows/     # ci.yml, collect.yml (cron diário)
```

## ⚖️ Fontes e uso responsável

- **Gupy**: páginas públicas de busca do [portal.gupy.io](https://portal.gupy.io). As vagas são lidas do próprio HTML da página, 12 por página e no máximo 100 por termo.
- **[Remotive](https://remotive.com)**: API pública de vagas remotas. Seguindo os termos de uso, as vagas apontam para a página original e a coleta faz poucas chamadas por dia.
- **GitHub**: issues abertas dos repositórios comunitários de vagas (backend-br, frontendbr, react-brasil, androiddevbr, phpdevbr, CocoaHeadsBrasil).

O projeto só lê informações públicas, identifica o próprio User-Agent, espera entre chamadas e sempre leva o usuário à vaga original. **O currículo enviado no dashboard não é salvo.**

## 👩🏽‍💻 Autora

**Samara Paloma**, estudante de Ciência da Computação (UFOP)
[LinkedIn](https://www.linkedin.com/in/samara-paloma-831a2742a/) · [Portfólio](https://data-ai-portfolio-425i.vercel.app) · [GitHub](https://github.com/samarapalomalr)
