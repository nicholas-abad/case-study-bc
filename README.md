# Frontier Lab Intelligence

Tracks frontier AI labs and the people inside them, and delivers persona-tailored
intelligence to two audiences (investment team, AI team).

Built for the BIT Capital AI Engineer case study.

## What it found (proof it works)

Not aspirations — every number below is computed by the same code the dashboard reads,
against a **pre-registered, frozen gold set** (a hand-checked answer key, written and
locked *before* the system ran, so the scores below are honest — they can't have been
tuned to look good):

- **Signal-vs-noise:** of the items the system surfaced as important, **83% really
  were** (precision), and it caught **95% of the truly important ones** (recall) — vs
  that frozen answer key. Extraction is quote-or-drop: an AI-extracted fact must carry
  a verbatim sentence from its source or it's discarded (**425/427 kept, 99.5%**).
- **Scoring:** the "who matters" ranking separates known research leads from the layer
  below them (AUC 0.60, where 1.0 = perfect and 0.5 = random), barely moves when every
  weight is shaken ±50%, and a **blind 3-vendor AI jury** — judging anonymized evidence,
  no names — independently agrees with it **84%** of the time.
- **Real insights surfaced:** Qwen3.8's 2.4-trillion-parameter open-weight launch read
  as a *semiconductor-equipment* story (tickers ONTO/FORM/ACLS — the suppliers one layer
  down), not a buy-the-mega-cap-lab story; the departure of **Daya Guo** (a top DeepSeek
  researcher) caught with *zero* web buzz, purely because his contribution score says he
  matters; and a blind discovery agent surfaced exposed mid-cap stocks on no list of ours
  (ALAB/CRDO/COHR/FN) — while explicitly **passing on SMCI** for a stated reason.
- **Tokenomics:** the whole project ran on **~$18.58** of AI spend (delivered pipeline
  ~$13, early-prototype work ~$5) under a hard budget ceiling.

Full detail + the model-selection, evaluation, and tokenomics write-ups are in the
[final report](docs/deliverable/final-report.pdf).

## ▶ See it in 30 seconds (no setup)

The fastest way to see what this produces is the **dashboard** — it reads JSON
snapshots checked into the repo, so it needs **no database, no API keys, and no
Python**:

```bash
cd dashboard
npm install
npm run dev          # open http://localhost:3000
```

(Or as a production build: `npm run build && npm run start` — same result, optimized.)

Land on the **Guided tour** (left nav) for an 8-step, plain-language walk of one
signal end-to-end, then browse the two persona reports, the ranked register, people
moves, gold-set validation, and the exposure lane. The reports also download as PDF
(the in-app **Download PDF** button). Everything on screen is the pipeline's real
output — the dashboard is a pure read-only view, so it can't drift from the data.

> Want to re-run the pipeline itself (not just view results)? See **Quickstart** below —
> that path needs the SQLite DB, which is regenerable (and gitignored). Viewing does not.

## Deliverables

The four required write-ups are consolidated in **[`docs/deliverable/final-report.md`](docs/deliverable/final-report.md)**
(also as a [rendered PDF](docs/deliverable/final-report.pdf)) — architecture + model
selection, evaluation + ground truth, tokenomics, and the wrap-up with the real insights
the system surfaced. Deeper per-topic detail sits alongside it in
[`docs/deliverable/`](docs/deliverable/); a deliverables → grading-pillars map is in
[`submission.md`](docs/deliverable/submission.md).

**Rendered PDFs** (equity-research-note styled; regenerate any time from the current data):

| PDF | What it is | Regenerate |
|---|---|---|
| [`docs/deliverable/final-report.pdf`](docs/deliverable/final-report.pdf) | the four-deliverable write-up | `just final-report-pdf` |
| [`dashboard/public/reports/investment.pdf`](dashboard/public/reports/investment.pdf) | the Investment Team persona report | `just report-pdf` |
| [`dashboard/public/reports/ai_team.pdf`](dashboard/public/reports/ai_team.pdf) | the AI Team persona report | `just report-pdf` |

The two persona PDFs are the exact reports a reader gets — they render from `fi report`'s
markdown, so they always reflect the current pipeline (each stamps its git-rev and vintage
in the footer). They're also downloadable in-app via the dashboard's **Download PDF** button.

## Architecture: register-first

The system starts from the **register** — the who's-who of each frontier lab — and works
outward, as the brief specified:

```
ingestion → register (discover people) → rank (who matters) → enrich (top-N) → deliver
```

- **Discover** the people at each lab from their research output (OpenAlex works +
  curated landmark reports) and code (GitHub org membership), each carrying a
  disambiguated id for **entity resolution** (ER) — linking one person's arXiv name,
  GitHub login, and X handle into a single identity, without merging two different
  people who share a name.
- **Rank** who matters with a cheap, deterministic, *validated* contributor score.
- **Enrich** only the top of that list (agents; optionally licensed data) — the
  tokenomics discipline: cheap signal ranks everyone, budget is spent only on the few.
- **Deliver** two **persona** reports — the same facts framed for two different readers
  (the investment team: tickers and theses; the internal AI team: adopt or investigate) —
  each leading with the current 90-day window, people moves, and adoption shifts.

Everything is scored against the pre-registered gold set by an eval harness
(`eval/register_harness.py`) that re-runs on stored data and always produces the same
answer — so a score is reproducible, never a one-off.

## Data sources

A deliberately small, curated set — good sources done properly beats a firehose. Every
item keeps its **original URL**, so any downstream claim traces back to source. Free lanes
run nightly on a tier that structurally can't spend; **X is the only paid source** (official
API, never scraped).

| Source | What we extract | Cost · cadence |
|---|---|---|
| **arXiv + OpenAlex** | papers (title, abstract, **authors with position**, categories, date) enriched with citation counts + affiliations; authors link to register people by name-match (match-don't-mint — a new name never invents a person) | free · daily |
| **Lab blogs / newsrooms** | RSS where a lab has one (OpenAI, Mistral), else a static-HTML newsroom scrape (DeepMind, Meta, DeepSeek, Anthropic); title, URL, date (+ a free date-from-page recovery), and the article body for grounded extraction | free · daily |
| **X (Twitter)** | official **paid API only, never scraped**. Org + product/dev handles + resolved individual researchers; text, handle, like-count, timestamp, entity link. **Engagement-gated** — a post must clear **2× the handle's own median likes** before it reaches an LLM | paid · manual |
| **Model / system cards** | capability/eval/safety sections from lab release pages → grounded, quote-cited claims (the highest-authority tier) | free · on release |
| **OpenRouter usage** | public model-usage rankings, pulled daily + back-filled ~3 yrs via the Wayback Machine → an adoption **rank + momentum** (works for closed models with no download count) | free · daily |
| **GitHub** | org membership → non-publishing engineers who ship code (a signal papers miss) | free · on refresh |
| **Conference programs** | NeurIPS/ICML/ICLR talk titles, tracks, dates — who's presenting what | free · on refresh |
| **Podcasts** | AI-podcast RSS (title, show, date, description) scanned for lab/person mentions — a soft themes/moves signal | free · weekly |
| **Web search** (HN · Google News · **Brave**) | per-person move detection (departures, foundings, joins), restricted to register people and staged as *rumor-tier* leads until a citation confirms them | free · daily |

Each source is one of the dashboard's **Ingest** cards — expand it there to see a live
representative row and the exact "what + how." Counts are shown live (e.g. ~24.6k papers,
824 X posts, ~78k usage observations).

### Sources considered — and why they're deferred or rejected

Scoping is a decision, so here's the honest accounting of sources we evaluated but don't
currently pull. (Full reasoning in [`source-strategy.md`](docs/deliverable/source-strategy.md).)

| Source | Status | Why |
|---|---|---|
| **People Data Labs (PDL)** — licensed person/employment data | **Deferred (ROI-documented)** | It's the highest-value paid enrichment: it disambiguates namesakes (the measured ER gap) and sees moves to OpenAlex-invisible employers. Deferred because it's a per-match paid plan and the free path already resolved 6/12 of a test move-queue; documented as *the* enrichment tier rather than built now. It would feed lead-gen + entity resolution, **never the confirmation gate** (a vendor claim isn't a citable public page). |
| **LinkedIn** — direct scrape, or via a 3rd-party proxy | **Rejected** | Scraping LinkedIn violates its ToS, and a 3rd-party proxy just launders the same violation. PDL is the licensed, contractually-clean way to get the same employment signal — which is exactly why LinkedIn hits in the move lane are flagged **"manual review,"** never auto-verified or scraped. |
| **More X / Twitter accounts** — beyond the curated org + researcher set | **Deferred (spend decision)** | X is the one paid, per-pull source (engagement-gated), so widening to more individual researcher handles trades cost for coverage. Deferred until the signal justifies it; the API meter is also currently exhausted. |
| **Reddit** — the r/LocalLLaMA-style move-chatter lane | **Used → dropped** | Was a live lane, but Reddit closed anonymous/`.json` access (datacenter-IP 403s). We do **not** scrape or circumvent it — the lane moved to Brave web-search instead, with no change to the detectors. |

The through-line: **free sources first, paid only where the free ceiling is measured and a
licensed option exists** — never scraping or ToS-circumvention, even via a proxy.

## Viewing the results (no setup)

The **dashboard is standalone** — it reads committed JSON snapshots, so a fresh clone can
view the whole system with no database, no API keys, and no Python:

```bash
cd dashboard && npm install && npm run dev     # http://localhost:3000
```

Start on the **Guided tour**. You get the two persona reports (recent-developments lead
with per-persona, cross-vendor materiality verdicts + the value chain in words), the
ranked register, moves, gold-set validation, and the exposure lane. The two reports are
also exportable to PDF (`just report-pdf`, or the in-app **Download PDF** button).

**The database is NOT in Git** (`data/frontier.sqlite`, gitignored, ~107 MB — regenerable
derived data). You don't need it to view the results (the dashboard reads the snapshots).
To re-run the *pipeline*, either regenerate the DB (Quickstart below) or, if a packaged
copy was shared, unzip it: `just db-package` produces `dist/frontier-sqlite.zip` (~31 MB)
to attach to a GitHub Release; a downloader restores it with `unzip dist/frontier-sqlite.zip`
(it lands back in `data/`). A plain-language guide to every table — grouped by pipeline
stage, with diagrams — is in
[`src/frontier_intel/storage/README.md`](src/frontier_intel/storage/README.md).

**Visual walkthrough:** the dashboard's **Guided tour** (see "See it in 30 seconds"
above) walks all stages end-to-end — it's the live, always-current version of what an
interactive pipeline map would show.

> **On `legacy/`:** the first architecture was *idea/technology-first* (citation-burst
> detection → LLM technique-extraction). It was archived after we proved citation-burst
> has a ~2-year latency floor — fatal for a low-latency system. That work lives under
> [`legacy/`](legacy/README.md) (whose README is the post-mortem: what was tried, what
> the numbers said, why the pivot) and at the `v1-idea-first` git tag. It is not part
> of the active system.

## Quickstart

```bash
uv sync
cp .env.example .env          # no keys needed for the free core
just seed-registry            # seed the register from config
just register-eval            # live discovery + score vs the gold set
uv run fi ingest hn           # attention channel: HN stories citing arXiv
uv run fi ingest hf-papers    # attention channel: HuggingFace daily papers
uv run fi --help              # all commands (fi ingest --help for every source)
```

The day-to-day surface once seeded:

```bash
uv run fi refresh --tier daily     # every free lane on its cadence (cron calls this;
                                   #   weekly: --tier weekly; paid X lanes need --live-x)
uv run fi ingest openrouter        # model adoption: live + ~3yr Wayback reconstruction
uv run fi adoption --credit        # usage rank + momentum; credit the builders
uv run fi report --persona both    # the two persona reports (Markdown, cited)
uv run fi alerts --since <date>    # material new events: moves, rumors, swings, signals
uv run fi leads                    # the move-lead verification queue (rumor tier)
just export-dashboard              # refresh dashboard/public/data/*.json from the DB
just report-pdf                    # render the two reports to PDF (equity-note styled)
```

## Cost of a run

The **$18.58** cumulative figure is *everything ever spent* across development. A fresh run
from the current state is far cheaper — most of the system is free or idempotent, and the
LLM is a tool the deterministic core calls, not the spine.

| A new run… | Cost | What it's spent on |
|---|---|---|
| **Free lanes — every run** | **$0** | all ingestion (except X), register discovery, entity resolution, contributor scoring + the ±50% robustness sweep, the gold-set eval, report rendering, the dashboard export, the PDFs — deterministic or plain HTTP |
| **Refresh the deliverable** (a fresh ~90-day window — ~139 *developments*, i.e. the deduped clusters behind the 363 in-window insights) | **~$2.6** | recent extraction (~$1.5, Haiku) · cross-vendor materiality verdicts (~$1.0 — Sonnet + gpt-4o-mini at ~$0.007/development) · value-chain classification (~$0.10, Haiku) · optional scoring jury (~$0.12, 3 cheap vendors). This regenerates the two persona reports. |
| **On-demand web-search agents** (opt-in) | moves ~$3–4/queue · exposure ~$1.5/family · handles ~$0.3/person | the cost center by design — Opus over untrusted web text; **not** part of the routine refresh, invoked deliberately |
| **X (Twitter)** | ~$0.16/full handle pull | a separate paid meter (official API), not the LLM budget |

Guards: every paid lane is **dry-run by default**, **budget-gated** (a hard ceiling fires
*before* any call), and **idempotent** (skip-already-done) — so a re-run with no new data
costs **~$0**, and nothing spends by surprise. A keep-current refresh is a couple of
dollars; the whole project has used **under 20%** of the €100 (~$108) budget.

## Layout

```
src/frontier_intel/
├── cli.py            # the `fi` command-line entrypoint (typer)
├── storage/          # SQLite schema + typed queries (natural keys = idempotency)
│                     #   → storage/README.md is the plain-language DB guide
├── ingestion/        # 16 source lanes, one folder each — openalex/ (register-
│                     #   discovery backbone), blog/, x/, modelcard/, openrouter/,
│                     #   hn/, huggingface/, conference/, podcast/, github/, brave/,
│                     #   google_news/, wayback/, wikidata/, arxiv/, reddit/ —
│                     #   pattern: client.py [HTTP] fetches, parse.py [PURE] shapes
├── registry/         # discovery, entity resolution, contributor scoring, moves-lead
│                     #   staging, insight scoring, adoption
├── extraction/       # quote-or-drop grounded extraction (the hallucination gate)
├── llm/              # LiteLLM client · budget ledger · model router · sanitizer
├── moves/            # people-move detection + web-search verification agent
├── exposure/         # open-world exposure-discovery agent (beyond-brief lane)
├── panel/            # blind cross-vendor scoring-validation jury
├── delivery/         # two persona reports from one shared core · value-chain map
│                     #   · per-persona materiality judging
└── dossier/          # deep-dive agent prototype (ran on the 2023-24 backtest only)
app/                  # streamlit UI for the human jury votes (validation)
config/               # registry.yaml (the 9 labs) · models.yaml (model-per-task
                      #   routing) · value_chain.yaml (the ONLY source of tickers)
scripts/              # runnable pipeline steps — see scripts/README.md for the index
eval/                 # register_harness.py [PURE] + the pre-registered gold sets
dashboard/            # Next.js dashboard (guided tour, reports, register, moves,
                      #   validation, exposure) — standalone, reads committed JSON
reports/              # the delivered artifacts (persona reports, exposure runs)
legacy/               # archived v1 (idea-first) — not maintained; its README is the
                      #   post-mortem
tests/                # 503 deterministic tests, incl. the [PURE] zone contract test
```

`[PURE]` modules contain no HTTP or LLM imports — enforced by `tests/test_zones.py`,
keeping the deterministic layers fully replayable for the eval.

**Tests & quality:** `just test` (**503 tests**, all deterministic — no network/LLM) ·
`just lint` (ruff). GitHub Actions runs both on every push. The dashboard typechecks with
`npx tsc --noEmit` and builds with `npm run build`.

## Prompts

Every LLM prompt lives **inline in the module that owns the task**, as a `SYSTEM` /
`SYSTEM_PROMPT` constant beside its output schema, and each carries a `PROMPT_VERSION`
string (versioned so a prompt change is a deliberate, traceable event — the same
pre-registration discipline as the gold sets). Nothing is fetched from a hidden config.

| Task | Prompt(s) | File |
|------|-----------|------|
| **Per-persona materiality verdict** (investment: watch/thesis-relevant/actionable · AI-team: ignore/investigate/adopt) | `_INVESTMENT_SYSTEM`, `_AI_TEAM_SYSTEM` | `src/frontier_intel/delivery/materiality.py` |
| **Grounded insight/claim extraction** (quote-or-drop) | `SYSTEM_PROMPT` | `src/frontier_intel/extraction/agent.py` |
| **Value-chain classification** (development → technique family) | `_system()` | `scripts/recent_value_chain.py` |
| **Scoring-validation jury** (blind cross-vendor "who matters more?") | `SYSTEM` | `src/frontier_intel/panel/jury.py` |
| **People-move detection + verification** | `SYSTEM_PROMPT`, `VERIFY_SYSTEM_PROMPT` | `src/frontier_intel/moves/agent.py` |
| **Exposure discovery / refutation / compare** (open-world) | `SYSTEM_PROMPT`, `REFUTE_SYSTEM_PROMPT`, `COMPARE_SYSTEM_PROMPT` | `src/frontier_intel/exposure/agent.py` |
| **X-handle entity resolution** | `SYSTEM_PROMPT` | `src/frontier_intel/registry/handle_agent.py` |
| **Podcast-transcript extraction** | `SYSTEM_PROMPT` | `src/frontier_intel/ingestion/podcast/extract.py` |
| **Agentic deep-dive dossier** | `SYSTEM_PROMPT` | `src/frontier_intel/dossier/agent.py` |

Which model runs each task is a separate, swappable decision in
[`config/models.yaml`](config/models.yaml) (the routing table); prompts never hard-code a
model. The archived v1 (idea-first) architecture kept its prompts as external `.txt`
files under [`legacy/prompts/`](legacy/prompts/) — retained for the post-mortem, not used
by the live system.

## How to improve it

The system is built to be improved **by measurement, not assertion** — every knob has one
authoritative home and a harness that tells you whether a change actually helped. The loop
is always *measure → change → re-measure against the frozen gold*:

| To improve… | Turn this knob | And measure with |
|---|---|---|
| **Which model runs a task** | `config/models.yaml` — swap the `default`, or add a `candidates` list | `scripts/verifier_compare.py` runs two models over the *same* queue without mutating it → agreement + per-model cost from the ledger |
| **The contributor score** | `WEIGHTS` in `src/frontier_intel/registry/scoring.py` (one dict, six signals) | `scripts/scoring_experiment.py` (transform/position sweeps) + `scripts/scoring_sensitivity.py` (the ±50% robustness sweep) → role-separation AUC |
| **A prompt** | edit the inline `SYSTEM_PROMPT` and **bump its `PROMPT_VERSION`** (a change is a traceable event, never silent) | re-score vs the frozen gold; cross-vendor agreement flags regressions |
| **A ticker mapping** | `config/value_chain.yaml` (the *only* source of tickers — the LLM never emits one) | the exposure lane independently discovers + citation-checks candidates to grow the map from evidence |
| **Add a data source** | a new `ingestion/<source>/` following the `client.py` [HTTP] + `parse.py` [PURE] pattern, with a natural key for idempotency | the `[PURE]` zone contract test keeps it replayable; the Ingest dashboard card shows it live |
| **Add a lab** | `config/registry.yaml` (closed-world admission — 9 today) | the pre-registered gold set (`eval/labels/`) scores discovery/ER/moves against it |

The discipline that makes this safe: **gold sets are frozen before a run** (so a score is
out-of-sample), **`[PURE]` layers replay deterministically**, and every LLM change is
checked by **cross-vendor agreement** rather than trusted. Improve a number, then prove it.

## Roadmap / next steps

These are **deliberate deferrals with documented reasons**, not gaps — each is a scoped
call. (The [final report](docs/deliverable/final-report.pdf) has the full "what I'd do next".)

- **PDL for LinkedIn-grade move verification (licensed, ToS-clean).** The move lane keeps
  LinkedIn hits but flags them *manual review* — we can't scrape LinkedIn (ToS), and a bare
  name search hits the wrong person (a FinTech-CEO "Jared Kaplan" ≠ Anthropic's). [People
  Data Labs](https://peopledatalabs.com) is the licensed way to get that employment signal:
  it disambiguates on more than a name and covers OpenAlex-invisible employers. Measured
  ROI — of a 12-lead queue the free path resolved 6; the other 6 (3 namesakes + stale/missed
  moves) are exactly what PDL fixes. It would feed lead-gen + entity resolution, **never the
  confirmation gate** (a vendor claim isn't a citable public page). Documented, not built —
  see [`source-strategy.md`](docs/deliverable/source-strategy.md).

- **Non-frontier labs + their models.** The register is **closed-world by design** (9
  curated labs) — high precision, but it can't surface a brand-new org. Two extensions: an
  **open-world candidate-nomination lane** (attention / co-author graph / trending GitHub
  orgs) that *proposes* new labs for human admission (e.g. Moonshot/Kimi, currently
  missed — a spot-check found Kimi K3 partially detectable via its footprint, but the org
  isn't tracked), and **broader adoption + value-chain coverage** of the wider open-weight
  and non-US model field, so "who's shipping what" isn't frontier-only. Kept closed-world
  deliberately: open-world org discovery has far more false positives and no answer key.

- **A human persona-verdict gold.** The materiality verdicts are validated by cross-vendor
  agreement — honest, but agreement ≠ correctness. Freezing a hand-labeled verdict answer
  key would replace the confidence signal with real ground truth (the one validation gap
  called out honestly in the report).

- **Scale economics.** At daily ingestion volume, the Batch API (−50%) starts to pay
  off, and the remaining Opus lanes (dense-card extraction, the web-search agents) could
  be A/B-tested for demotion against the frozen gold — the same measured path that
  already moved the high-volume post extraction to Haiku. Deferred because at this
  corpus size total spend is already under $19.
