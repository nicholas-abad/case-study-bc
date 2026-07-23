# Submission cover note — Frontier Lab Intelligence

BIT Capital AI-Engineer case study. This note maps the deliverables to the grading
pillars, states the honesty caveats, and says how to view/run it. Numbers below are
pulled from the committed dashboard snapshots (`dashboard/public/data/*.json`) — the same
values the CLI eval produces, so the UI can't drift from the truth.

## How to view it

- **Dashboard (no keys, no DB needed):** `cd dashboard && npm install && npm run dev`.
  It reads committed JSON snapshots, so it runs standalone. Start on the **Guided tour**
  (left nav) — an 8-step, plain-language walk of one signal end-to-end.
- **Reports:** `reports/investment.md` and `reports/ai_team.md` (also in the dashboard's
  "The report, as a reader gets it").
- **Reproduce from source:** `uv sync` → see `README.md` Quickstart. Deterministic layers
  replay from the ledger; live ingests are budget-gated and idempotent.

## Deliverables → grading pillars

| Pillar (weight) | Where it lives | Evidence |
|---|---|---|
| **Registry (20%)** | `config/registry.yaml`, `eval/labels/register_gold.yaml`, Register + Curation views | 9 labs, **2,871 people** scored; closed-world by design (finds new people inside tracked labs, not new orgs); pre-registered gold **60/60 human-verified**. |
| **Signal-vs-noise (20%)** | `registry/insight_scoring.py`, quality gate in `delivery/build.py`, Validation view | Recent lane vs the **frozen** gold: **precision 83% · recall 95%**; dated + in-window + score-floor gate; every insight carries its verbatim source quote. |
| **Scoring (20%)** | `registry/scoring.py`, blind panel (`panel/`), Scoring + Validation views | Deterministic, open weight formula; **role-separation AUC 0.60**; ranking stable under a ±50% weight sweep; a blind **cross-vendor jury** (Claude/Gemini/OpenAI) independently agrees at **84%**. |
| **Actionable (15%)** | Persona reports + Recent-developments lead; `delivery/materiality.py`; value-chain read | Reports **lead with the current 90-day window**. Each development carries a **per-persona verdict** (watch→thesis-relevant→actionable / ignore→investigate→adopt), judged **cross-vendor** (Sonnet + OpenAI, blind): 278 (item×persona) judged, **only 7% contested**, both answers always shown. Investment items give the **value chain in words** (named mid-cap beneficiary, not the mega-cap lab); every ticker is clickable for the company. Person-moves watch-list is **materiality-ranked**. |
| **Ingestion (10%)** | `ingestion/*`, Ingest step + Feeds | **~112.9k records across 7 sources** (papers, blogs, X, model cards, model usage, conference, podcasts) + a per-person web-search moves lane; free lanes run on a schedule that structurally can't spend; X is the only paid source (official API, never scraped). |
| **Extraction (10%)** | `llm/` (client, router, budget), grounded claim/insight extraction, `registry/resolution.py` | Quote-grounded, **cite-or-drop** extraction (no verbatim span → dropped); **injection containment** (the LLM never emits a ticker; untrusted text is walled); entity resolution links one person's arXiv/GitHub/X while keeping namesakes apart. |
| **Web (5%)** | `dashboard/` (Next.js) | Theme-aware, standalone dashboard; guided tour; per-section plain-language explainers; exposure lane (8 discovered candidates, citation-checked). Production build clean. |

## Honesty caveats (stated, not hidden)

- **Cross-vendor agreement ≠ ground truth.** The materiality verdicts are validated by
  inter-model agreement (Sonnet + OpenAI), not yet against a human answer key. Two models
  can be confidently wrong together. A frozen human persona-verdict gold is the documented
  follow-up. OpenAI also scores systematically higher than Sonnet (a real vendor bias the
  show-both design surfaces rather than hides).
- **1 of 556 materiality verdicts is single-vendor** (one item repeatedly hit an
  intermittent structured-output quirk on the Anthropic side); it degrades gracefully to
  the one available judge.
- **Spend:** LLM ledger **$18.58 / $20.00** ceiling (every raise user-approved); the X API
  meter (~$4.81) is separate and currently exhausted.
- **Newsroom lane** caps below the lead floor by design (no engagement/corroboration to
  score), so newsroom headlines are withheld as noise until the recipe is enriched.

## Known deferrals (documented, not built)

- PDF export of the two reports (markdown is generated).
- Slack webhook — wired but unfired (X credits exhausted).
- Open-world org discovery beyond the curated labs (closed-world is a deliberate precision
  choice; e.g. Moonshot/Kimi is not tracked yet).
