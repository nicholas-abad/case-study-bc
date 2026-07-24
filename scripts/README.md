# Scripts index

Runnable pipeline steps. **Every script that can spend money is dry-run by default** —
it prints what it *would* do and the cost estimate, and only spends with an explicit
`--live` flag, gated by the hard budget ceiling (`llm/budget.py`). Run any of them as
`uv run python scripts/<name>.py` (add `--help` for flags).

## The recent-lane pipeline (produces the persona reports)

| Script | What it does |
|---|---|
| `recent_extract.py` | Extract quote-grounded insights from the last ~90 days of posts/blogs/papers (engagement-gated; Haiku). |
| `extract_cards.py` | Same extraction for dense model/system cards (the richest text; Opus). |
| `recent_value_chain.py` | Classify each fresh development onto a value-chain technique family → which suppliers benefit. |
| `score_recent_materiality.py` | The cross-vendor judgment layer: two AI judges (Sonnet + gpt-4o-mini) each give a per-persona 1–5 verdict per development; disagreement is flagged "contested". |
| `score_recent_gold.py` | Score the surfaced lead against the frozen answer key (precision/recall) — free, deterministic. |

## Agents (web-search; the deliberate cost center)

| Script | What it does |
|---|---|
| `run_moves_agent.py` | Work the personnel-move queue: verify staged leads with cited web search, or discover moves for a named person. |
| `exposure_discovery.py` | Blind open-world discovery: from a technique's own evidence, find exposed mid-cap stocks (no ticker list given), then citation-check them. Producer of `reports/exposure/*`. |
| `resolve_handles.py` | Find + verify X handles for top-ranked people (entity resolution via bounded web search). |
| `x_metrics.py` | Pull follower/authority metrics for register handles (official paid X API). |
| `podcast_extract_live.py` | Extract lab/person mentions from fetched podcast transcripts. |

## Scoring & validation

| Script | What it does |
|---|---|
| `register_eval_live.py` | Live register discovery + score against the pre-registered gold set (`just register-eval`). |
| `register_currency.py` | Populate each person's latest-activity year (drives the contribution × recency cohorts). |
| `scoring_experiment.py` | Which value transform ranks contributors best? Measured sweep (role-separation AUC). |
| `position_sweep.py` | Same question for the author-position credit model. |
| `scoring_sensitivity.py` | The robustness sweep: 2,000 random ±50% re-weightings of the score. |
| `panel_run.py` | The blind cross-vendor jury pipeline: sample pairs → judge → analyze agreement. |
| `verifier_compare.py` | A/B two models over the same verification queue without mutating it (agreement + cost per model). |
| `build_landmark_titles.py` | Fetch real titles for the landmark-report gold entries (grounding for jury dossiers). |
| `talent_map.py` | The contribution × visibility quadrant map (flags "unmeasured", never fakes a gap). |

## Exports & maintenance

| Script | What it does |
|---|---|
| `export_dashboard_data.py` | Write every dashboard JSON snapshot from the DB (`just export-dashboard`). |
| `export_reports_pdf.py` | Render the persona reports + final report to styled PDFs (`just report-pdf`, `just final-report-pdf`). |
| `migrations/` | Completed one-time DB migrations, kept as a record — see `migrations/README.md`. |
