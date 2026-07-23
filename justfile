# Frontier Lab Intelligence — task runner

set dotenv-load

# Pull HN stories mentioning arXiv papers (corroboration / attention channel)
ingest-hn since="":
    uv run fi ingest hn {{ if since != "" { "--since " + since } else { "" } }}

# Pull HuggingFace daily-papers features (corroboration channel)
ingest-hf since="":
    uv run fi ingest hf-papers {{ if since != "" { "--since " + since } else { "" } }}

# Seed the register from config/seed_registry.yaml (idempotent)
seed-registry:
    uv run fi seed-registry

# Export the register (with provenance) to docs/examples/registry_export.md
export-registry:
    uv run fi export-registry

# Live register discovery + score against the pre-registered gold set
register-eval:
    uv run python scripts/register_eval_live.py

# Render persona report(s) from computed data
report persona="both":
    uv run fi report --persona {{persona}}

# Render the persona reports to PDF (the shareable deliverable) — reports/*.pdf
report-pdf:
    uv run python scripts/export_reports_pdf.py

# Render the consolidated final report (4 deliverables) to PDF
final-report-pdf:
    uv run python scripts/export_reports_pdf.py --doc docs/deliverable/final-report.md --title "Frontier Lab Intelligence — Final Report"

# Dossier deep-dives (dry-run plan; add --live via dossier-live)
dossier top="3":
    uv run fi dossier --top {{top}}

# Live dossier agent — spends money; reads ANTHROPIC_API_KEY from .env (dotenv-load)
dossier-live top="3":
    uv run fi dossier --top {{top}} --live

test:
    uv run pytest -q

lint:
    uv run ruff check .

# Refresh the dashboard's JSON snapshots from the live DB (free, no LLM)
export-dashboard:
    uv run python scripts/export_dashboard_data.py

# Package the live SQLite DB (gitignored, ~107MB) into a shareable zip (~31MB) so a
# fresh cloner can drop it back in and re-run the pipeline. The dashboard does NOT
# need this — it reads the committed public/data/*.json snapshots. Attach the zip to
# a GitHub Release rather than committing it (binary bloat + it's derived data).
db-package:
    mkdir -p dist
    zip -9 dist/frontier-sqlite.zip data/frontier.sqlite
    @echo "→ dist/frontier-sqlite.zip  (unzip into data/ to restore: unzip dist/frontier-sqlite.zip)"
