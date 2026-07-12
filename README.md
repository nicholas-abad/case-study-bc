# Frontier Lab Intelligence

Tracks frontier AI labs and the people inside them; detects emerging research
technologies via statistical burst detection on citation, discussion, and
implementation streams; extracts structured, cited insights; and delivers
persona-tailored intelligence to two audiences (investment team, AI team).

Built for the BIT Capital AI Engineer case study.

> **Status:** work in progress. Built so far: the arXiv slice (daily metadata
> + LaTeX e-prints + reference/affiliation parsing into citation edges — the
> substrate for near-real-time citation statistics) and two corroboration
> channels (Hacker News, HuggingFace Papers) writing into a shared signals
> layer.

## Quickstart

```bash
uv sync
cp .env.example .env      # no keys needed for any current source
just ingest               # arXiv: recent papers + e-prints (polite rate: be patient)
just ingest-hn            # HN stories mentioning arXiv papers
just ingest-hf            # HuggingFace daily-papers features
```

## Layout

```
src/frontier_intel/
├── storage/          # SQLite schema + typed queries (natural keys = idempotency;
│                     #   signals table + SOURCE_TIERS costliness registry)
└── ingestion/
    ├── base.py       # SourceAdapter protocol + yield-floor alerting
    ├── throttle.py   # polite rate limiting, backoff + jitter, circuit breaker
    ├── arxiv/        # client [HTTP] · references/resolve/affiliations [PURE]
    ├── hn/           # Algolia client [HTTP] · extract [PURE] — replayable channel
    └── huggingface/  # daily-papers client [HTTP] · parse [PURE] — corroboration-only
eval/                 # pre-registered labels + protocol · backtest harness · committed reports
detection/            # (under src/) cohort curves · burst detectors · corroboration gate [PURE]
scripts/              # spike/backfill · S2 acquisition · cohort sampling · run_backtest · recall_bridge
tests/                # incl. zone contract test, tar-attack fixtures, MockTransport client tests
```

`[PURE]` modules contain no HTTP or LLM imports — enforced by
`tests/test_zones.py`. This keeps the parsing layer deterministic and fully
replayable for backtests.
