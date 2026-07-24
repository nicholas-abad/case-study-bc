# `legacy/` — the v1 (idea/technology-first) approach, and the post-mortem

This directory holds the **first architecture** of Frontier Lab Intelligence, kept for
reference — and **this README is its post-mortem**: what was tried, what the numbers
said, and why the project pivoted. The code is **archived, not maintained** — it is
excluded from the test suite and the linter, and its internal imports point at v1 module
layouts the active tree has since replaced (e.g. `frontier_intel.detection` no longer
exists; `frontier_intel.extraction` exists again in v2 but with different contents).
Read it, don't run it.

## What v1 was

An **idea/technology-first** pipeline: detect *what's breaking out* in the research, then
work outward to who and where.

```
arXiv + S2 ingestion → citation-burst detection → co-citation clustering
   → LLM technique extraction (claims → techniques → value-chain) → materiality → deliverables
```

(S2 = [Semantic Scholar](https://www.semanticscholar.org), the citation-graph API.)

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

## The post-mortem: why we pivoted to v2 (register-first)

**What we tried.** Detect breakout research directions from citation bursts, then map
each direction to techniques, tickers, and people.

**What the numbers said.** Citation-burst has a **~2-year latency floor**: a paper needs
years to accumulate the citations a burst detector keys on. Run on the *recent* window,
the detector produced **zero clusters** — late-2025 papers show ~0 citations, so it
structurally cannot fire on anything current. The 2023-24 backtest worked (those results
survive as the reports' methodology appendix, and its tables remain in the live schema
marked `[v1-frozen]`), but a system that can only see two years backward is fatal for a
low-latency intelligence product.

**The pivot.** v2 inverts the flow — **register-first**, which is also what the brief
specified: discover the *people* at frontier labs, rank *who matters*, then enrich the
top of that list and read what the labs ship directly from their own channels (no
citation lag). That is the active system under
`src/frontier_intel/{registry,ingestion,delivery,...}` and `eval/register_harness.py`.

## Where the complete v1 code lives

- **Git tag `v1-idea-first`** — the full v1 system at its last working commit.
- This directory — the same code, kept in-tree for side-by-side reading.
