# AGENTS.md

Instructions for AI coding agents working on this repository.

## Rules
- Never commit `.env` files, raw data (`data/raw/`), trained models (`data/models/`) or any other sensitive data.
- Never log raw IPs. Use the existing SHA-256 hashing in `api/logger.py`.

## Project

Inmovaloria: real-estate valuation for Valencia (Spain). An XGBoost model predicts price/m², SHAP explains it, an Isolation Forest flags anomalous listings, and an LLM turns SHAP factors into natural-language advice. Enriched with Valencia Open Data (transport, schools, green zones, vulnerability by barrio). README and docs are in Spanish. The project was previously called HogarIA, so container names, docstrings and the old repo name still use that.

## Commands

Run everything from the repo root (imports rely on `PYTHONPATH` being the root).

Python 3.12 is the project version (Dockerfile and CI use it). Environments and dependencies are managed with `uv`.

```bash
# Environment (once)
uv venv --python 3.12 && source .venv/bin/activate
uv pip install -r requirements_api.txt

# Generate model artifacts (ETL -> features -> XGBoost -> Isolation Forest)
python setup.py
python setup.py --skip-etl         # only retrain; reuses data/processed/*

# Tests (CI runs them from inside api/ with PYTHONPATH=repo root)
cd api && PYTHONPATH=.. pytest tests/ -v
cd api && PYTHONPATH=.. pytest tests/test_valuation.py::<test_name> -v   # single test
# Without an activated venv:
cd api && PYTHONPATH=.. uv run --no-project --python 3.12 --with-requirements ../requirements_api.txt pytest tests/ -v

# API locally (needs data/models/*.pkl and Redis for scraping cache)
uvicorn api.main:app --reload --port 8000

# Full stack (api, frontend, redis, elasticsearch, kibana, filebeat)
docker compose up -d --build

# Frontend
cd frontend && npm install && npm run dev      # also: npm run build, npm run lint
```

## Before finishing a task
- Run `uvx ruff check .` and the API tests (see Commands). Show the output. Don't claim success without it.

## Architecture

**Training pipeline (offline, `setup.py`)**: generates all artifacts (scaler, clusters, XGBoost, Isolation Forests) into `data/models/`. The API loads them at startup. Any change to features or preprocessing requires re-running `setup.py` and updating `NUM_COLS` in `api/tests/conftest.py`.

**Serving (`api/`)**: models/explainability.py calls etl.enricher at request time, so the API Docker image must include etl/ and models/. Don't move or rename them without updating the Dockerfile.

**Scrape cache (`api/cache.py`)**: Redis failures degrade silently to "no cache". The single-flight state is per process, so it does not coordinate across the 2 uvicorn workers.

**Observability**: API events are written as JSON to `logs/api_events.log` and shipped to Elasticsearch/Kibana by Filebeat. New endpoints must call the `logger.log_*` helpers explicitly.

**Frontend (`frontend/`)**: The API base URL comes from `VITE_API_URL`/`VITE_SCRAPE_URL` build args.

## Gotchas

- Tests mock `api.dependencies.ModelArtifacts` and the isolation forest in `api/tests/conftest.py` (autouse), so they don't need trained models. If you change the scaler's numeric columns, update `NUM_COLS` there.
- `data/models/`, `data/processed/` and `*.csv` are gitignored, although some processed CSVs are tracked. Trained artifacts must be generated or copied in manually.
- `setup.py` imports `models.anomaly_detection` before it adds the repo root to `sys.path`, so run it from the repo root.
