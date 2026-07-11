# Frontier Lab Intelligence

Tracks frontier AI labs and the people inside them; detects emerging research
technologies via statistical burst detection on citation, discussion, and
implementation streams; extracts structured, cited insights; and delivers
persona-tailored intelligence to two audiences (investment team, AI team).

Built for the BIT Capital AI Engineer case study.

> **Status:** work in progress. Current branch delivers the arXiv ingestion
> slice: daily metadata + LaTeX e-prints + reference/affiliation parsing into
> citation edges (the substrate for near-real-time citation statistics).

## Quickstart

```bash
uv sync
cp .env.example .env      # no keys needed for arXiv ingestion
just ingest               # pull recent arXiv data (polite rate: be patient)
```

## Layout (this slice)

```
src/frontier_intel/
├── storage/          # SQLite schema + typed queries (natural keys = idempotency)
└── ingestion/
    ├── base.py       # SourceAdapter protocol + yield-floor alerting
    ├── throttle.py   # polite rate limiting, backoff + jitter
    └── arxiv/        # client [HTTP] · references/resolve/affiliations [PURE]
eval/labels/          # pre-registered backtest labels (committed before any detector code)
scripts/              # spike_arxiv.py · backfill.py
tests/                # incl. zone contract test + tar-attack fixtures
```

`[PURE]` modules contain no HTTP or LLM imports — enforced by
`tests/test_zones.py`. This keeps the parsing layer deterministic and fully
replayable for backtests.
