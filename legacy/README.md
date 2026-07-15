# `legacy/` — the v1 (idea/technology-first) approach

This directory holds the **first architecture** of Frontier Lab Intelligence, kept for
reference. It is **archived, not maintained** — it is excluded from the test suite and the
linter, and its internal imports (e.g. `frontier_intel.detection`, `frontier_intel.extraction`)
point at paths that no longer exist in the active tree. Read it, don't run it.

## What v1 was

An **idea/technology-first** pipeline: detect *what's breaking out* in the research, then
work outward to who and where.

```
arXiv + S2 ingestion → citation-burst detection → co-citation clustering
   → LLM technique extraction (claims → techniques → value-chain) → materiality → deliverables
```

- `src/frontier_intel/detection/` — citation-burst detectors, cohorts, gates, clustering
- `src/frontier_intel/extraction/` — LLM extraction of claims/techniques + materiality
  (the `value_chain.py` ticker map was the one reusable piece — it now lives in
  `src/frontier_intel/delivery/value_chain.py`)
- `src/frontier_intel/ingestion/arxiv/` + `semanticscholar/` — the citation-stream substrate
- `eval/harness.py`, `eval/report.py`, `eval/labels/{breakouts,non_winners,...}` — the
  backtest harness + pre-registered breakout labels
- `scripts/` — backtest / S2-acquisition / spike scripts
- `prompts/` — the extraction/clustering prompt templates
- `reports/` — v1 deliverable outputs (dossiers, persona reports)

## Why we pivoted to v2 (register-first)

Citation-burst has a **~2-year latency floor**: a paper needs years to accumulate the
citations a burst detector keys on, so late-2025 papers show ~0 citations and the detector
cannot fire on anything *recent* (proven empirically — see the post-mortem). That is fatal
for a low-latency intelligence system, and the brief itself specified starting from the
**register** (the who's-who of the labs) and proceeding outward.

v2 inverts the flow — **register-first**: discover the *people* at frontier labs, rank
*who matters*, then enrich the top of that list. That is the active system under
`src/frontier_intel/{registry,ingestion/openalex,...}` and `eval/register_harness.py`.

## Where the full v1 story lives

- **Git tag `v1-idea-first`** — the complete v1 system at its last working commit.
- **The post-mortem artifact** — what we tried, what the numbers said, and the pivot
  rationale, written up for presentation.
