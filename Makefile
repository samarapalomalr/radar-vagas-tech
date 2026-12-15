.PHONY: setup collect collect-fast app test lint

setup:
	python3 -m venv .venv && . .venv/bin/activate && pip install -r requirements-dev.txt

collect:        ## coleta completa das 3 fontes (~5 min)
	python -m radar.pipeline

collect-fast:   ## coleta rápida, útil para testar
	python -m radar.pipeline --gupy-max 30

app:
	streamlit run dashboard/app.py

test:
	pytest

lint:
	ruff check radar dashboard tests
