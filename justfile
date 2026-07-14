# Frontier Lab Intelligence — task runner

set dotenv-load

# Pull recent arXiv data (metadata + e-prints + parse)
ingest since="":
    uv run fi ingest arxiv {{ if since != "" { "--since " + since } else { "" } }}

# Pull HN stories mentioning arXiv papers (corroboration + backtest channel)
ingest-hn since="":
    uv run fi ingest hn {{ if since != "" { "--since " + since } else { "" } }}

# Pull HuggingFace daily-papers features (corroboration-only channel)
ingest-hf since="":
    uv run fi ingest hf-papers {{ if since != "" { "--since " + since } else { "" } }}

# One-time: Kaggle metadata backfill + 14 days of e-prints
backfill:
    uv run python scripts/backfill.py

# Run the exploratory spike (throwaway; measures parse rates)
spike:
    uv run python scripts/spike_arxiv.py

test:
    uv run pytest -q

lint:
    uv run ruff check src tests scripts eval

# Full backtest pipeline (prerequisites in scripts/run_backtest.py docstring)
backtest:
    uv run python scripts/run_backtest.py

# LLM extraction pipeline (dry-run plan; add --live via extract-live)
extract:
    uv run fi extract

# Live extraction — spends money; reads ANTHROPIC_API_KEY from .env (dotenv-load)
extract-live:
    uv run fi extract --live

# Dossier deep-dives (dry-run plan; add --live via dossier-live)
dossier top="3":
    uv run fi dossier --top {{top}}

# Live dossier agent — spends money; reads ANTHROPIC_API_KEY from .env (dotenv-load)
dossier-live top="3":
    uv run fi dossier --top {{top}} --live
