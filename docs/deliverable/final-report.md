# Frontier Lab Intelligence — Final Report

*BIT Capital · AI-Engineer case study. The four required deliverables — architecture,
evaluation, tokenomics, and the wrap-up — with real numbers from the live system.*

---

## At a glance

A register-first system that tracks the people and models at ~9 frontier AI labs, ranks
who and what matters, detects moves, and delivers two persona reports (investment:
tickers/theses · AI team: adopt/investigate). Free deterministic signal ranks everyone;
LLM budget is spent only on the few things it can't.

| | |
|---|---|
| **Corpus** | 824 X posts · 536 grounded insights all-time (363 inside the current 90-day reporting window) · 425 grounded claims · ~78k model-usage observations (3-yr OpenRouter reconstruction) |
| **Recent lead vs frozen gold** | **precision 83% · recall 95%** (n=29) |
| **Contributor ranking** | role-separation **AUC 0.60**; stable under a ±50% weight sweep (top-50 overlap 47/50) |
| **Scoring validation** | blind 3-vendor jury agrees **84%**; **62%** score↔jury concordance |
| **Total LLM spend** | **$18.58 / $20 ceiling** (2,312 calls; 3.9M in / 0.59M out tokens) |

---

## 1. Architecture — the stack, and why

### Shape: register-first, two tracks, two desks

```
ingestion → register (discover people) → score (who matters)
                    ├── people track → moves (who's leaving)
                    └── models track → signals (what shipped) → adoption
                              ↓ both meet at ↓
                         validate → two persona reports
                              + exposure (open-world extension)
```

The system starts from the **register** — the who's-who of each lab — and works outward.
Everything downstream is only as good as who/what we chose to follow, so the scope is
**closed-world by design**: we discover new *people* inside curated labs, but never
auto-add new *organizations* (open-world org-finding has far more false positives and
nothing to check against). The exposure lane (§4) is the deliberate exception.

### The stack, and why each piece

| Layer | Choice | Why |
|---|---|---|
| Language / deps | Python 3.12 · `uv` | fast, reproducible lockfile; single toolchain |
| Storage | SQLite, one `schema.sql` | natural-key idempotency (re-running an ingest never double-writes); an immutable raw layer; zero-ops, ships in the repo |
| LLM access | LiteLLM (pinned) | one client for Anthropic + OpenAI + Gemini → cross-vendor routing is a config change, not a rewrite |
| Determinism | `[PURE]` module zones | pure layers hold no HTTP/LLM imports (enforced by `tests/test_zones.py`), so scoring/rendering replay exactly for the eval |
| Delivery | one model → two renderers | both persona reports come from one shared core; the dashboard reads the *same* `select_lead`, so UI and report can't disagree |
| Web | Next.js dashboard | reads committed JSON snapshots — runs standalone, no DB/keys |
| CI/schedule | GitHub Actions | free lanes run nightly on a tier that structurally can't spend |

### Model selection per task

The router (`llm/router.py` + `config/models.yaml`) optimizes **quality-per-task with cost
as the tiebreaker** — not cost first. The LLM is a *tool the deterministic core calls*,
never the spine. Real cost is from the ledger.

| Task | Model | Why this model | Ledger cost |
|---|---|---|---|
| **Recent-lane extraction** (span-verbatim insights from posts/blogs/papers; dense cards) | **Haiku 4.5** (posts/blogs/papers) · Opus 4.8 (dense system/model cards) | short posts are a cheap, high-volume extraction Haiku handles under the grounding gate; only the multi-KB cards get the frontier model | $1.47 |
| **Claim extraction** *(backtest clustering flow)* | Sonnet 5 | span-verbatim quoting under a strict schema over the 2023-24 paper corpus; on the structured-outputs list (Sonnet 4.6 isn't). Not the current live lane. | $2.33 |
| **Technique classification** (13-way enum) | Haiku 4.5 | cheap, high-volume, low-stakes choice over already-extracted text | $0.12 |
| **Value-chain classification** (dev → family) | Haiku 4.5 | one-shot label; the grounding gate catches slips | $0.10 |
| **Per-persona materiality verdict** | **Sonnet 5 + gpt-4o-mini** | nuanced judgment (Sonnet), cross-checked by a *different vendor* (blind second opinion) — agreement is the confidence signal | $2.31 |
| **Cluster naming / split** (investor-facing) | Opus 4.8 | few calls, human-read output, or a genuinely hard one-shot partition | $0.59 / $0.03 |
| **Moves agent** (web-search discover + verify) | Opus 4.8 | multi-turn tool-use over untrusted web text; needs the strongest reasoning | $3.48 |
| **Handle resolution** (web-search entity resolution — matching an X handle to the right person) | Opus 4.8 | bounded web-search, one verified handle/person | $2.81 |
| **Exposure discovery** | Opus discover + **Gemini verify** | cross-vendor by design (below) | $3.07 |
| **Scoring-validation jury** | Haiku + gpt-4o-mini + gemini-flash-lite | 3 cheap vendors; the value is *triangulation*, not depth | $0.12 |
| **Deep-dive dossier** *(backtest only)* | Opus 4.8 | agentic multi-turn tool-use over grounded facts — a CLI prototype that ran on the 2023-24 backtest (3 dossiers), **not wired into the delivered flow** (no dashboard view) | $0.59 |

The pattern: **Opus for the agentic surfaces** (few calls, high tokens, hardest
reasoning — the moves and exposure web-search agents), **Sonnet as the recent-materiality
primary judge**, **Haiku for high-volume, low-stakes extraction/classification, plus cheap
cross-vendor models for triangulation**, and Opus only where a task is genuinely hard —
the current live extraction itself is Haiku (short posts) / Opus (dense cards), not Sonnet.

> **Live vs. backtest, stated plainly.** The current delivered lane is *extraction →
> materiality → value-chain → moves → exposure*. The clustering-era tasks (cluster
> naming/split, cluster materiality, and the dossier) belong to the earlier 2023-24
> citation-burst backtest, which the reports themselves demote to a **methodology
> appendix**. Their spend is real (it happened), but they are not the headline flow.

### Fallback strategies

- **Cross-vendor by design, not just failover.** Materiality (Sonnet + OpenAI), the
  scoring jury (3 vendors), and exposure (Anthropic discover / Gemini verify) each use a
  *different model family at the gate*, so a single vendor's idiosyncratic error can't
  pass unchallenged. Disagreement is surfaced (`contested`), never silently resolved.
- **Exposure Plan-B.** The default lane uses Anthropic server-side `web_search` + a submit
  tool in one loop; when that proved unreliable, `--grounded` reroutes discovery to a
  single grounded Gemini turn and falls back to **client-side citation corroboration**
  (fetch each cited page, keep the candidate only if ≥2 load and name the company) — no
  LLM needed to verify. The two committed exposure reports were produced this way.
- **Model A/B is a config change.** `config/models.yaml` `candidates` lists power
  `verifier_compare.py`, which runs two models head-to-head over the *same* queue without
  mutating it — so demoting/swapping a model is evidence-based.
- **Budget kill-switch.** A ledger-backed hard ceiling fires *before* a call is made;
  pending rows count toward spend, so the ceiling can only be over-, never under-enforced.
  A `BudgetExceededError` aborts a batch cleanly with everything so far persisted
  (idempotent — a re-run resumes, never re-pays).
- **Graceful source degradation.** When Reddit's API closed, the per-person move lane
  moved to Brave Search with no change to the detectors. Dead sources return `None`, not
  crashes.

---

## 2. Evaluation — measured, not asserted

Every number here is computed by the **same code** the CLI uses; the dashboard only
displays it. There's no separate "marketing" number.

### Extraction quality + hallucination control

The core guard is **quote-or-drop grounding**: every extracted insight/claim must carry a
verbatim span that string-matches the source. If the model can't point to a real quote,
the item is **dropped, not stored**.

- **425 of 427 claims grounded (99.5%)**; **536 insights stored, all quote-matched**
  (363 of them fall inside the current 90-day reporting window the lead draws from). In
  the recent live extraction, 104 ungrounded candidates were dropped by the quote gate.
- **Injection containment (the strongest guard):** the LLM **never emits a ticker.** It
  classifies a development onto a fixed family enum (strict structured output); the
  family→ticker mapping is a deterministic lookup in pure code. Untrusted paper/post text
  therefore *cannot* inject a stock pick. Materiality judgments consume only structured
  fields, never raw scraped text.
- **Engagement gate before extraction:** X posts must clear 2× the handle's own median
  likes before they ever reach an LLM — noise is rejected cheaply, upstream.

### Scoring validation

The contributor score is a simple, open weighted sum (author-position 0.37 · frequency
0.28 · reports 0.13 · github 0.09 · adoption 0.08 · corroboration 0.05). It is **checked,
not asserted**, three ways:

1. **Role-separation AUC 0.60** — how well the ranking separates known research leads from
   the "layer-below" (the individual contributors who did the work).
2. **Robustness sweep:** 2,000 random re-weightings (every weight nudged ±50%) — the top-50
   barely moves (median overlap **47/50**), AUC stays in **[0.54, 0.65]**, and
   **author-position is load-bearing** (drop it → AUC collapses to 0.40). So the exact
   weights aren't cherry-picked.
3. **Blind cross-vendor jury:** 3 vendors (Haiku/Gemini/GPT-4o-mini) pairwise-judge "who
   matters more?" from **fame-stripped, anonymized** dossiers. Inter-model agreement
   **84%**; score↔jury concordance **62%** (perm-p 0.19 — *honestly not significant at
   this n*; the jury corroborates the coarse ordering, not yet the fine layer-below rank).

### Ground-truth approach

Everything is scored against **pre-registered, frozen gold sets** — written and
human-verified *before* the live run, then locked:

- **Register gold** (`register_gold.yaml`) — 60 entries (9 labs + 4 rosters + 19
  held-out people + 7 entity-resolution pairs + 21 moves), **60/60 human-verified**. Held-out people test rediscovery; ER pairs
  include namesake traps.
- **Recent-materiality gold** (`recent_materiality_gold.yaml`) — the signal-vs-noise
  answer key, tiered (primary: X + blogs; secondary: papers), frozen after human review.

Because the key is locked *before* the run, the precision/recall is a real out-of-sample
result that can't have been fitted to look good. **Honest caveat:** the per-persona
*verdict* layer (materiality) is validated by inter-model agreement, not yet against a
human verdict gold — that's the documented next step, not a claim.

---

## 3. Tokenomics — spend only where cheap signal runs out

**Principle:** free, deterministic signal ranks *everyone*; paid LLM budget enriches only
the *few* things at the top. Measure the free ceiling before you spend.

### Real usage (from the `llm_runs` ledger)

**Total: $18.58 · 2,312 calls · 3.89M input + 0.59M output tokens.** By workflow:

| Workflow | Calls | In tok | Out tok | Cost | Model tier |
|---|--:|--:|--:|--:|---|
| Moves agent (web-search) | 26 | 573k | 38k | **$3.48** | Opus |
| Exposure discovery | 20 | 417k | 56k | **$3.07** | Opus + Gemini |
| Handle resolution (web-search) | 9 | 511k | 10k | **$2.81** | Opus |
| Claim extraction | 139 | 494k | 130k | **$2.33** | Sonnet |
| **Recent materiality (×2 vendors)** | **1,147** | 749k | 168k | **$2.31** | Sonnet + gpt-4o-mini |
| Cluster materiality (backtest) | 112 | 184k | 26k | $1.56 | Opus |
| Recent extraction | 422 | 558k | 112k | $1.47 | Haiku (posts) / Opus (cards) |
| Dossier / naming / other | ~83 | 137k | 21k | $1.19 | Opus |
| **Scoring jury (×3 vendors)** | **276** | 122k | 12k | **$0.12** | 3× cheap |
| Technique + value-chain classify | 92 | 147k | 14k | $0.22 | Haiku |

By model: **Opus $11.67** (228 calls — the agents), **Sonnet $4.57** (730), **Haiku
$1.36** (574), cross-vendor cheap judges (**gpt-4o-mini $0.09**, gemini-flash-lite
$0.003, Gemini-pro $0.89).

**Delivered flow vs. backtest.** The $18.58 total blends two eras. The **delivered live
lane** — recent extraction + materiality, value-chain, moves, exposure, handle-resolution,
the validation jury — is **~$13.35**. The **2023-24 citation-burst backtest** (claim
extraction, cluster materiality/naming, technique classify, the dossier prototype), which
the reports demote to a methodology appendix, is the remaining **~$5.22**. So the money
that produced the *delivered* persona reports is ~$13, and within that the three web-search
agents ($9.36) dominate — the backtest spend is real but not the headline flow.

### How cost shaped the model choices

- **The agents are the cost center, and that's correct.** The three web-search agents
  (moves, exposure, handle-resolution) are 55 calls but **~50% of spend** — they run Opus
  over large untrusted-web contexts, where reasoning quality directly gates correctness.
  Everything else is deliberately cheaper.
- **High volume ≠ high cost, via tiering + cheap cross-vendor judges.** Recent materiality
  is the highest call count (1,147) yet only $2.31, because the second opinion is
  gpt-4o-mini (~$0.04 for its whole half). The scoring jury validates the *entire*
  ranking for **$0.12** across 276 calls — cross-vendor confidence is nearly free.
- **A measured demotion path, not a guess.** The high-volume post extraction already
  runs on Haiku (only dense system/model cards get Opus); the same evidence-first path —
  an A/B against the frozen gold — is how any remaining Opus lane would be demoted. Cost
  decisions are staged as experiments, not asserted.

### The one real cost lesson

An early **invisible retry burn** (a client retrying failed structured-output calls
without capping) quietly inflated spend before it was caught and the ledger was made to
count pending/error rows toward the ceiling. Lesson baked in: **the ledger must count
everything that could bill — over-enforce, never under-enforce.**

---

## 4. Final report — works, next, learned, and the proof

### What works

- **The full pipeline is live end-to-end** — ingestion → register → score → moves/signals
  → validate → two persona reports, all from real data, reproducible from the DB.
- **The scoring is validated** (AUC + robustness + blind cross-vendor panel), not asserted.
- **The reports are actionable and honest** — they lead with the current 90-day window,
  every item is quote-cited, and the investment read names the non-obvious mid-cap
  beneficiary *in words*, with the classification reasoning shown on demand.
- **Hallucination is structurally contained** — quote-or-drop grounding + the LLM-never-
  emits-a-ticker boundary mean untrusted text can't inject a claim or a stock.

### What I'd do next

1. **Freeze a human persona-verdict gold** for the materiality layer — replace inter-model
   agreement with a real answer key (the one validation gap I'm honest about).
2. **Open-world entity surfacing** — a candidate-nomination lane (attention / co-author
   graph / trending GitHub orgs) so brand-new labs (e.g. Moonshot/Kimi, currently missed)
   can be *proposed* for human admission, keeping precision.
3. **Namesake disambiguation on move leads** beyond the LinkedIn guard — the rumor tier is
   labeled "watch, not fact" precisely because a same-name match can still slip through.
4. **Daily volume** would make the Batch API (–50%) and a Haiku extraction demotion pay off.

### What I learned

- **Cheap signal first is the whole game.** Ranking 2,871 people for free and spending LLM
  budget only on the top few kept the entire project under $19 while still doing genuine
  agentic work.
- **Cross-vendor agreement is a cheap, honest stand-in for ground truth** — but *only* a
  stand-in; two models can be confidently wrong together, so it's a confidence signal, not
  proof. Naming that limit is part of the deliverable.
- **Containment beats trust.** The most important design decision was structural (the LLM
  can't emit a ticker), not a better prompt.

### The proof: real insights the system surfaced

1. **Qwen3.8 (2.4T open-weight) → semiconductor capital equipment, not Alibaba.** The
   system read the *scale* of the release as a fab-capacity pull-through and pointed one
   layer down to the mid-cap metrology/test tail — **ONTO, FORM, ACLS** — instead of the
   consensus mega-cap (ASML/AMAT). The tradeable, non-obvious read.
2. **GPT-5.6 / test-time compute → recurring inference demand → neocloud + power/cooling.**
   Mapped to **CRWV, NBIS, IREN, BE, MOD** (GPU clouds + datacenter power/cooling) — the
   structural beneficiaries of "spend more compute per query," not OpenAI's mega-cap proxy.
3. **The moves lane caught real personnel flight** — verified: Baptiste Rozière
   (Meta → Mistral), Choquette-Choo (DeepMind → OpenAI), Jaehoon Lee (DeepMind →
   Anthropic); and materiality-ranked the **Daya Guo** DeepSeek departure to the top of the
   rumor tier **despite zero web attention**, purely on his contributor score — exactly the
   "quiet flight of someone who matters" signal the fund wants early.
4. **Blind exposure discovery diverged from the analyst's guess — usefully.** Given only a
   surging technique's own evidence (and *no* ticker list), the agent surfaced **Astera
   Labs (ALAB), Credo (CRDO), Coherent (COHR), Fabrinet (FN)** (interconnect/optical) plus
   **Monolithic Power (MPWR)** and **HPE** (power/server) — mid-caps on no list of ours,
   diverging from the pre-registered analyst slate (CRWV/NBIS). Each is citation-checked
   (≥2 fetchable sources naming it; see `exposure.json`). An honest, contestable second
   opinion that *grows the map from evidence*.
5. **The system declined a plausible-but-wrong name.** The value-chain map explicitly
   **excludes Supermicro (SMCI)** despite a surface fit, on a stated reason — its flagship
   customer xAI is the register's one negative-tilt lab, so our own signal cuts against it
   (`config/value_chain.yaml`). The discipline that makes the surfaced names credible.

---

*Deeper detail per section lives in `docs/deliverable/`: `architecture.md`,
`tokenomics-and-eval.md`, `scoring-validation.md`, `source-strategy.md`, and the
company-by-company `key-findings.md`. Numbers here are a point-in-time snapshot of the
committed run.*
