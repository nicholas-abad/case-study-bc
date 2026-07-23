# Frontier Lab Intelligence

Tracks frontier AI labs and the people inside them, and delivers persona-tailored
intelligence to two audiences (investment team, AI team).

Built for the BIT Capital AI Engineer case study.

## ▶ See it in 30 seconds (no setup)

The fastest way to see what this produces is the **dashboard** — it reads JSON
snapshots checked into the repo, so it needs **no database, no API keys, and no
Python**:

```bash
cd dashboard
npm install
npm run dev          # open http://localhost:3000
```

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
  disambiguated id for entity resolution.
- **Rank** who matters with a cheap, deterministic, *validated* contributor score.
- **Enrich** only the top of that list (agents; optionally licensed data) — the
  tokenomics discipline: cheap signal ranks everyone, budget is spent only on the few.
- **Deliver** two persona reports plus on-demand agentic deep-dives.

Everything is scored against a **pre-registered gold set** by a replay-deterministic eval
harness (`eval/register_harness.py`).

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
(it lands back in `data/`).

**Visual walkthrough:** the dashboard's **Guided tour** (see "See it in 30 seconds"
above) walks all stages end-to-end — it's the live, always-current version of what an
interactive pipeline map would show.

> **On `legacy/`:** the first architecture was *idea/technology-first* (citation-burst
> detection → LLM technique-extraction). It was archived after we proved citation-burst
> has a ~2-year latency floor — fatal for a low-latency system. That work lives under
> [`legacy/`](legacy/README.md) and at the `v1-idea-first` git tag; the post-mortem
> artifact explains the pivot. It is not part of the active system.

## Quickstart

```bash
uv sync
cp .env.example .env          # no keys needed for the free core
just seed-registry            # seed the register from config
just register-eval            # live discovery + score vs the gold set
just ingest-hn                # attention channel: HN stories citing arXiv
just ingest-hf                # attention channel: HuggingFace daily papers
uv run fi --help              # all commands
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

## Layout

```
src/frontier_intel/
├── storage/          # SQLite schema + typed queries (natural keys = idempotency)
├── ingestion/
│   ├── openalex/     # [HTTP] register-discovery backbone (works → authors + ids)
│   ├── hn/           # Algolia client [HTTP] · extract [PURE] — attention channel
│   ├── huggingface/  # daily-papers client [HTTP] · parse [PURE] — attention channel
│   └── arxiv_ids.py  # [PURE] shared arXiv-id patterns
├── registry/         # discovery, entity resolution, accumulator, export
├── llm/              # LiteLLM client · budget ledger · router · sanitizer
├── delivery/         # two persona reports from one shared core · value-chain map
└── dossier/          # read-only tool-use deep-dive agent (the agentic component)
eval/                 # register_harness.py [PURE] + pre-registered gold set
dashboard/            # Next.js register/gold dashboard (BIT-themed)
legacy/               # archived v1 (idea-first) — not maintained; see legacy/README.md
tests/                # incl. the [PURE] zone contract test
```

`[PURE]` modules contain no HTTP or LLM imports — enforced by `tests/test_zones.py`,
keeping the deterministic layers fully replayable for the eval.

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
