# Deep dive — the pipeline, stage by stage

For each stage: what it does · how (with file paths) · the numbers · the design decision
you'll be asked to defend · where it's weak.

---

## 1 · Ingestion — 16 lanes

**What it does.** Pulls public material about the labs and their people from 16 sources on a
schedule, storing each item once, with provenance.

**How.** Every lane has the same three-file shape, which is the "good primitives" the brief
asked for:

```
ingestion/<source>/
  client.py    [HTTP]   fetch only — talks to the network, no parsing
  parse.py     [PURE]   shape only — no network, unit-testable against fixtures
  pipeline.py           orchestrate: fetch → parse → upsert, returns a tally
```

`[PURE]` is enforced by a test (`tests/test_zones.py`), so a parser can never quietly acquire
an HTTP or LLM import. That's what makes the deterministic half replayable.

| Lane | What it yields |
|---|---|
| `openalex` | the register-discovery backbone: works → authors + disambiguated ids |
| `arxiv` | papers: title, abstract, **ordered** authors, categories, dates |
| `blog` | lab research blogs / newsrooms (RSS where it exists, static HTML where it doesn't) + article bodies |
| `x` | org, product, dev + individual posts — **official paid API, never scraped** |
| `modelcard` | model & system cards — the highest-authority tier |
| `openrouter` | public model-usage rankings → adoption rank + momentum |
| `github` | org membership → engineers who ship code but don't publish papers |
| `conference` | NeurIPS/ICML/ICLR programs: who's presenting what |
| `podcast` | AI-podcast RSS + transcript extraction |
| `hn`, `google_news`, `brave` | web-search lanes feeding move detection |
| `huggingface` | daily-papers attention signal |
| `wayback` | archived team pages (recovered the xAI roster when x.ai/news 403'd) |
| `wikidata`, `reddit` | supplementary / retired |

**Robustness mechanics (the four things they said they care about):**

| Concern | Mechanism |
|---|---|
| **Scheduling** | GitHub Actions nightly + weekly, `fi refresh --tier daily`. The scheduled tier **structurally cannot spend** — paid lanes require an explicit `--live-x`. |
| **Deduplication** | Every table's UNIQUE constraint is a real-world natural key (arXiv id, post id, URL+version). Re-ingesting is `INSERT OR IGNORE` — a no-op, never a duplicate, no dedup pass needed. |
| **Rate limits** | `ingestion/throttle.py`; paid lanes are dry-run-first with a printed cost estimate. |
| **Freshness** | `observed_at` = first-seen and immutable (the no-lookahead record); `last_observed_at` tracks re-polls. A free "date-from-page" pass recovers dates the markup omits — that took dated blog coverage from **14 → 37** posts. |

**The source-selection argument (they asked you to justify coverage).** I measured the *free
ceiling* before spending: on a 12-lead move queue the free path resolved **6**; the other 6
failed for reasons a licensed people-data vendor fixes (3 namesakes, stale/missed moves). That
measurement is the evidence for the paid tier — see `docs/deliverable/source-strategy.md`.

**Weak spots to own.** Anthropic's blog is a Next.js site with no standard date markup — 23
posts captured but undated, so they can't enter the dated 90-day window (mitigated because
Anthropic's X coverage is complete). OpenAI's blog blocked the body fetch (bot defence).

---

## 2 · Register + entity resolution

**What it does.** Maintains *who exists*: 9 labs as first-class entities and 2,871 people,
with one identity per human across sources.

**How.** Three tables:

| Table | Role |
|---|---|
| `entities` | one row per lab or person: `kind`, `canonical_name`, `origin` (which discovery lane found them) |
| `identities` | a person's linked accounts: `(namespace, value)` unique — arXiv author string, GitHub login, X handle, domain — each with `tier` (confirmed/strong/weak) and an `evidence_url` |
| `entity_promotions` | the audit trail: *why* this entity is in the register |

**The ER rules** (`registry/resolution.py`):

1. **Match-don't-mint.** A name appearing in a paper only links to a person **already** in the
   register. It never invents one. This is the guard against a firehose of author names
   inflating the register with noise.
2. **Accent folding at write time.** `normalize_person` folds accents, so "Baptiste Rozière"
   and "baptiste roziere" are one key. (I hit this for real — the pre-fold DB had split
   entities halving people's scores; there's a recorded one-time migration in
   `scripts/migrations/`.)
3. **No fuzzy merging.** Two same-name people share an entity rather than being merged on a
   guess — a documented limitation, deliberately conservative.
4. **Personal ≠ official, structurally.** `x_posts.entity_id` is NULL for an org post and set
   for a person's post — so the two "different kinds of source" the brief mentions are
   distinguished in the schema, and `source_tier` carries it downstream (`x_org` vs `x_person`).

**Why labs are first-class (defend this).** Most of the highest-value signal — releases, system
cards, official announcements — is published by the *org*. A people-only tracker misses it
entirely. Concretely: the recent-developments lead is dominated by org-published items. The
brief called this out and it's load-bearing, not decorative.

**Keeping it current** — three mechanisms:
- **Moves lane** → departures/foundings/joins, with `departed` + `current_org` on the person.
- **`latest_year`** (activity vintage) → feeds **cohorts**: a 2×2 of contribution × recency
  (`established` 1,411 · `dormant` 1,412 · `rising` 43 · `active_core` 5), so veterans and
  active-now ICs coexist in one register and are filterable apart. *"A roster nobody leaves."*
- **Continuous discovery** from five lanes (`origin`: seed, openalex, lab_report, github, blog
  byline, wayback team page).

**Proof, not assertion.** The frozen gold contains **7 ER pairs including deliberate namesake
traps** (two different "Wei Wang"; a transliteration variant) — ER is *scored*: F1 100% on the
3 scoreable pairs, 4 unscoreable (the documented licensed-data case).

---

## 3 · Contributor scoring — "who matters"

**What it does.** Ranks all 2,871 people deterministically and for free, so LLM budget can be
aimed at only the top.

**The model** (`registry/scoring.py`) — a simple weighted sum of six normalized signals:

| Weight | Signal | Why it's in there |
|---|---|---|
| **0.37** | author **position** | ownership lives at the ends of an author list — the load-bearing signal |
| 0.28 | frequency | recent works under the lab |
| 0.13 | landmark reports | authorship on the lab's flagship papers |
| 0.09 | GitHub ownership | catches engineers who ship code but don't publish |
| 0.08 | adoption credit | built a model the world actually uses (size-weighted; 380 people credited) |
| 0.05 | corroboration | found by ≥2 independent channels |

Two shaping decisions inside it:
- **Position is U-shaped, not binary** — first *and* last (senior) author earn credit, graded,
  with the middle earning less. And **alphabetical author lists earn no position credit at
  all**, because position carries no information there.
- **Signals are log-transformed** — they're heavy-tailed; log beat linear and percentile on the
  sweep.

**Every score decomposes.** The `breakdown` dict gives each signal's weighted contribution and
sums to the score — surfaced in the UI as bars. No black box.

**Validation — four independent angles** (this is the 20% pillar and their "red flag" warning):

| Method | Result | What it proves |
|---|---|---|
| Role-separation **AUC** vs held-out gold roles | **0.60** (5 leads vs 13 layer-below) | it does separate leads from the layer below — modestly |
| **Robustness sweep**: 2,000 random re-weightings, each weight ±50% | top-50 overlap median **47/50**; AUC stays in **[0.54, 0.65]** | the ranking is *not* an artifact of my chosen weights |
| **Ablation**: drop author-position | AUC → **0.40** | I know which signal carries it |
| **Blind cross-vendor jury** on fame-stripped dossiers | **84%** inter-model agreement; 62% score↔jury concordance (perm-p **0.19**) | an independent check that doesn't share my assumptions |

**The jury deserves its own note** (`panel/`) — three cheap models from three vendors
(Haiku / Gemini flash-lite / GPT-4o-mini) each judge "who matters more?" from **anonymized,
fame-stripped** dossiers (no names, no follower counts, no scores). Two honesty guards:
position bias is randomized per (pair, juror) with a seeded SHA-256 coin so the stored choice
is always canonical; and majority vote across *different model families* cancels one vendor's
idiosyncratic noise. I also cast blind **human** votes (66% human↔jury). Total cost: **$0.12**.

**Own the limit unprompted:** AUC 0.60 is honest-but-modest separation, and concordance p=0.19
is not significant at n=21. The defensible claim is *"coarse tiering validated; fine ordering
within the layer-below not yet"* — say exactly that.

---

## 4 · Signals — what the labs shipped (+ adoption)

### 4a · Extraction (the 10% pillar)

**What it does.** Turns raw lab output into structured, attributed, cited insights.

**How** (`extraction/agent.py`): an LLM reads one item and emits a structured insight —
`lab_key`, `kind` (capability / release / benchmark / efficiency / architecture / safety /
corporate_event / other), a one-line `summary`, a **verbatim `quote`**, `source_url`,
`source_tier`, `event_date`.

**The hallucination gate is the design** — quote-or-drop:

> The model must return a span that **string-matches the source text**. If it can't, the
> insight is **dropped, not stored**.

Numbers: **425 of 427 claims grounded (99.5%)**; in the live recent-lane run **104 ungrounded
candidates were dropped**. Rejected rows are *kept* with a `reject_reason`
(hallucinated / near_miss / no_span) so the rejection metric can be decomposed — that's how you
tell a hallucination from a matcher miss.

**Model routing here:** Haiku for short posts/blogs/papers (cheap, high-volume, and the
grounding gate catches slips either way); Opus only for dense multi-KB system/model cards.

### 4b · Insight scoring — "what matters"

`registry/insight_scoring.py`, four signals:

| Weight | Signal | Note |
|---|---|---|
| **0.35** | engagement | the post's likes **vs its own handle's median** — a relative measure, so a small account's breakout still scores |
| 0.30 | recency | decay over the window |
| 0.20 | authority | source tier (system card > model card > org post > personal post > newsroom) |
| 0.15 | corroboration | how many independent lanes carry it (saturates ~3) |

Plus a `confidence_mult` penalty, and **clustering** first: near-duplicate summaries from the
same lab are merged (greedy token-Jaccard ≥ 0.5) so one event reported five ways is one item.

A deliberate consequence worth knowing: the **newsroom lane uses a partial recipe** (recency +
authority only — headlines have no engagement or corroboration), which caps it at **0.46**,
*below* the 0.5 lead floor. So newsroom headlines are excluded **by design**, and re-entry
requires enriching the recipe rather than lowering the bar. That's a stated contract, not an
accident.

### 4c · Adoption — is it actually being used?

`registry/adoption.py` over ~78k `model_usage` rows (daily + ~3-year Wayback backfill):
per-model usage **rank percentile** and **momentum** (Δ percentile over a trailing window),
labelled rising/falling/flat. This works for **closed** models (GPT/Claude/Gemini) that have
no download count to measure — that's why rank-aggregation rather than absolute volume.

One cross-language contract: the "did it actually move?" floor is **0.15**, defined once in
`dashboard/lib/constants.ts` and mirrored in `delivery/render.py`, so the report and the UI
state the same fact ("28 of 370 moved"). *(This was a real bug I found and fixed: the two
sides disagreed 145 vs 28.)*

---

## 5 · Moves — who's leaving

**What it does.** Detects departures, foundings and joins among **register people only**, and
stages them as clearly-labelled rumors until a citation confirms them.

**How.** Free detectors (`google_news/parse.py`, `hn/chatter.py`) run over web-search lanes
(HN chatter, Google News, Brave per-person search) plus `x_person` self-announcements. Each
hit becomes a `move_leads` row: person, from_org, to_org, `when_hint`, `evidence_quote`,
`evidence_url`, `status`, `attention`.

**The epistemic design — this is the part to be proud of:**

| Concept | Implementation |
|---|---|
| **Rumor vs verified** | `status` is epistemic, not cosmetic. `unverified` renders only under a labelled rumor heading — never interleaved with facts. |
| **The citation gate** | A lead becomes `confirmed` only when a primary source is fetched that *actually names the person*. An agent (`moves/agent.py`, Opus, cited web search) works the queue. |
| **Refuted stays dead** | A `rejected` lead can never re-enter the rumor feed — enforced in both the report and the alert query. |
| **One card per person** | A person has one move *story*; competing destinations collapse into `alt_destinations` rather than three duplicate cards. |
| **Materiality ranking** | `0.6 × contributor_score + 0.3 × normalized_attention + 0.1 × self-announcement bonus`. |

**Why that ranking matters — your best single anecdote.** It surfaced **Daya Guo** (DeepSeek)
as the #1 rumored departure with **zero** crowd attention, purely because his contributor
score is the highest in the set. That's precisely the brief's *"key researcher quietly moving"*
case: a loud junior departure would out-rank him on attention alone, and doesn't here.

**The LinkedIn story (a good "how do you handle bad data" answer).** A Brave search for
"Jared Kaplan" returned a *different* Jared Kaplan — a FinTech CEO's LinkedIn profile — and
staged a bogus "departed Anthropic" rumor dated 2020, before Anthropic existed. My handling:
- Scraping LinkedIn violates ToS, and a third-party proxy just launders that — **rejected**.
- But silently dropping a real signal is also wrong. So LinkedIn-sourced leads are **kept and
  flagged "⚠ needs manual review"** with the reason stated (unverifiable + namesake-prone),
  shown in the report, the moves view, and the ranked register.
- **Say:** *"Human-in-the-loop where the machine honestly can't decide — I'd rather show a
  reviewer why to check something than either trust it or hide it."*

**Numbers:** 34 leads, **8 verified**. Verified examples: Baptiste Rozière (Meta→Mistral),
Christopher Choquette-Choo (DeepMind→OpenAI), Jaehoon Lee (DeepMind→Anthropic).

---

## 6 · Judgment — the "what to do" layer

**What it does.** Gives every recent development a **per-persona verdict** with reasoning, so
the report says what to *do*, not just what happened. (The brief: *"'Actionable' means a
reader knows what it means and what to do."*)

### 6a · Cross-vendor materiality verdicts

`delivery/materiality.py` + `scripts/score_recent_materiality.py`:

- Two personas × two **vendors** per development. **Sonnet 5** is the primary judge;
  **gpt-4o-mini** is an independent second opinion, **blind** (it never sees Sonnet's answer).
- Rubric: 1–5 with an anchored example per band, mapping to a verdict ladder
  (investment: watch → thesis-relevant → actionable; AI team: ignore → investigate → adopt).
- **Agreement is the confidence signal.** Same verdict band → high confidence. A gap of ≥2 →
  **"contested"**, shown with *both* verbatim answers and resolved to the **conservative
  (lower)** call, never silently picked.
- The reader sees **the exact question asked and both judges' rationales** — auditable, not a
  black box.

**Two engineering details worth mentioning:**
1. **The verdict label is derived from the score**, not read from the model's free-text field —
   because models sometimes returned a label contradicting their own number (score 3 tagged
   "watch" when the rubric says 3 = thesis-relevant). Deriving makes a contradictory card
   impossible.
2. **Prompt v1 → v2 was a measured improvement**, not a vibe: I added a concrete anchor example
   per score band, put the rationale *before* the score (reason-first), and added
   anti-inflation calibration. Result: cross-vendor score gap **0.68 → 0.45** and the
   contested rate **25% → 7%**. *"I changed the prompt and measured the effect"* is a strong
   line.

**Numbers:** 556 verdicts across 278 (item × persona) pairs; **7% contested**; 1 single-vendor
(one item repeatedly hit a structured-output quirk — it degrades gracefully to one judge).

### 6b · The value-chain read — and the containment boundary

**The problem it solves:** every frontier lab is either a mega-cap (META/GOOGL) or private with
a mega-cap proxy (OpenAI→MSFT). "Buy the lab" is the consensus trade — already priced. The
brief itself flags this: *"most labs are private, so part of the judgment is connecting lab
developments to where they actually land for a public-equity investor."*

**How it works, and why it's safe:**

```
   development  ──LLM──▶  one family from a FIXED ENUM  ──pure code──▶  tickers
   (untrusted            (15 families, strict                          (config/
    scraped text)         structured output)                       value_chain.yaml)
```

**The LLM never emits a ticker.** It picks `semicap_equipment`; a deterministic lookup in pure
code turns that into ONTO/FORM/ACLS. So untrusted paper or post text **cannot inject a stock
pick** — containment is architectural, not prompt-dependent. `value_chain.yaml` is the *only*
source of tickers in the entire system.

The read then names, in words: where value accrues, the direction (demand tailwind /
deflationary / reallocation), the **non-obvious mid-cap** beneficiary, the large-cap consensus
names, and **why this specific development maps to that family** (the LLM's classification
rationale, surfaced on demand). If a development is pure product/pricing, the family is
`other` and the report says *"no distinct edge — watch, don't trade"* rather than inventing one.

### 6c · Re-ranking

`render.select_lead()` sorts by **consensus materiality first**, then persona kind-priority,
then the raw signal score — so a buried-but-material item rises over engagement buzz — then
applies diversity caps (≤3 per kind, ≤2 per lab) and shows 8. The *same function* feeds the
dashboard, so UI and PDF can't diverge.

---

## 7 · Delivery — two personas, reports, alerts

**Architecture** (`delivery/`, deliberately three files):

| File | Role | Purity |
|---|---|---|
| `model.py` | frozen dataclasses — the neutral report data model | **[PURE]** |
| `build.py` | DB → `ReportBundle` (impure: reads SQLite + git rev) | impure |
| `render.py` | `ReportBundle` → Markdown, per persona | **[PURE]** |

Because `render` is a pure function of data, it's golden-file testable and the DB shape can
change without touching rendering.

**Five honesty rules encoded as code** (from `render.py`'s docstring — quote these):

| | Rule |
|---|---|
| **F1** | **Two-version pin** — a report mixes facts computed under different prompt versions; which version each came from is a deliberate choice, pinned in one place. |
| **F2** | **Filter, don't dump** — only items above the materiality floor are shown; the rest are *counted*, not printed ("8 of 363"). |
| **F3** | **Tickers always carry a direction** — never a bare symbol; every ticker line states the demand-side effect and a one-line thesis. |
| **F4** | **Cite the verbatim span** — every claim shows the quote that was string-matched against source. |
| **F5** | **Stamp the vintage** — a backtest banner and a provenance footer (git rev + data date) make it impossible to mistake a 2023-24 replay for a live feed. |

**The persona split** is only three things: ordering priority, the verdict ladder, and whether
the value-chain read is attached. Everything else is shared.

**PDF export** (`export_reports_pdf.py`): Markdown → styled print HTML → headless Chrome. Styled
as an equity-research note (serif masthead, cards per development). `just report-pdf`, or the
in-app **Download PDF** button.

**Alerts** (`fi alerts --since`): four classes — confirmed moves · high-signal rumors
(self-announced or attention ≥50) · adoption swings \|Δ\|≥0.2 · top-decile fresh insights.
Cited, deduped, and epistemically gated. **The transport (Slack/email) is not wired** — see
[01](01-brief-coverage.md) §7 for the script.

---

## 8 · Validation — measured, not asserted

**Two frozen gold sets** (`eval/labels/`), both written and human-verified **before** the run,
then locked with `frozen_at`:

| Gold set | Contents | Scores |
|---|---|---|
| `register_gold.yaml` | **60 entries**: 9 labs + 4 rosters + 19 held-out people + 7 ER pairs + 21 moves. **60/60 human-verified.** | discovery recall, ER F1, move recall |
| `recent_materiality_gold.yaml` | 37 rows, **tiered**: `primary_lanes` (x_post, blog) vs `secondary_lanes` (paper_abstract); boolean material-per-persona | **83% precision / 95% recall** (primary, n=29); papers 100% / 50% |

**Why frozen matters (say this).** *"Because the key was locked before the run, precision and
recall are real out-of-sample numbers — they can't have been fitted after the fact."* There's
even a **freeze-discipline test**: if `frozen_at` is set, no unresolved `verify` flags may
remain and every item must carry a verification date. The honesty rule is enforced by CI.

**Held-out people** test *rediscovery*: can the system re-find someone hidden from its seed,
from their work alone? Includes layer-below ICs, not just famous leads.

**One shared confusion function** (`registry/materiality_gold.confusion`) is the single source
of truth for the headline numbers — used by both the CLI scorer and the dashboard export, and
pinned by a table-driven test so a refactor can't silently change the published number.

---

## 9 · Exposure — the beyond-brief extension

**What it does.** Closes the loop the value-chain map can't: the map *routes* a development to
tickers **I** chose; Exposure **discovers** names I didn't know to look for (open-world).

**How.** Given only a heating-up technique's own pipeline evidence — and **no ticker list** — an
agent searches the web for mid/large public companies ($2–100bn, BIT's mandate band) exposed to
that mechanism, then every candidate is citation-checked: re-fetch its cited pages and keep it
only if a **quorum (≥2)** load and actually name the company. Otherwise it's flagged "weak,
verify before promoting". A human promotes survivors into the map — so the map grows **from
evidence**, not from my initial guesses.

**Cross-vendor by design** (not just failover): Anthropic runs discovery (it can mix
server-side web search with a function submit tool in one loop); **Gemini** runs the grounded
refutation — a different model family *and* a different search index at the gate.
**Plan-B (`--grounded`)**: when Anthropic's server-side search proved unreliable, discovery
reroutes to a single grounded Gemini turn and verification falls back to **client-side citation
corroboration with no LLM at all**. Both committed exposure reports were produced this way —
that's a fallback that actually got exercised.

**The result that matters.** Run on *test-time compute* and *MoE sparsity*, the blind agent
surfaced **ALAB (Astera Labs), CRDO (Credo), COHR (Coherent), FN (Fabrinet), MPWR (Monolithic
Power), HPE** — interconnect, optical and power mid-caps — and **diverged from my own
pre-registered analyst baseline** (CRWV/NBIS, committed before any agent ran).

**Say:** *"The divergence is the point. If it had just confirmed my guesses it would be
worthless as a second opinion. And it declines names too — the map explicitly excludes
Supermicro with a stated reason: its flagship customer is the one lab in my register with a
negative signal tilt."*

---

## 10 · Cross-cutting: the LLM layer

**Everything goes through one client** (`llm/client.py::LLMCaller.call`) — no side channels:

1. **Budget check happens FIRST.** Estimate cost → `budget.check()` → raise *before* the call.
2. **Two-phase ledger.** A `pending` row is committed *before* the call, then updated to
   `ok`/`error` with real usage, cost, and the parsed output. So a crash can never lose the
   record of a call that already billed.
3. **Client-side re-validation.** The wire response is re-validated against the original
   Pydantic model, so `ge/le` bounds hold even if the provider's schema handling is loose.
   Plus a rescue path for the occasional double-encoded JSON.
4. **Ledger rows carry raw usage**, so cost is recomputable if a price was wrong
   (`PRICE_TABLE_VERSION`).

**The budget kill-switch** (`llm/budget.py`): `CEILING_USD` is checked against
`SUM(cost_usd)` over **all** rows — *including* `pending` and `error` rows, because failed calls
can still bill. *"The ceiling can only be over-enforced, never under-enforced."* A
`BudgetExceededError` aborts a batch cleanly with everything so far persisted, and every
scorer is idempotent so a re-run resumes rather than re-paying.

**Model routing** lives in `config/models.yaml` (task → model), so swapping or A/B-ing a model
is a config change, not a code change. `candidates` lists power `verifier_compare.py`, which
runs two models over the *same* queue without mutating it.

**The cost post-mortem to volunteer** (they'll like this): an early **invisible retry burn** —
a client retrying failed structured-output calls without a cap — quietly inflated spend before
I caught it. Two fixes: retries capped, and the ledger made to count pending/error rows toward
the ceiling. *"The lesson: the ledger must count everything that could bill."*

---

## 11 · Storage & engineering hygiene

- **One SQLite file, 40 tables, one `schema.sql`** — plus `storage/README.md`, a
  plain-language guide with diagrams, grouping tables into five layers (raw → register →
  scores → judgments → validation) with the two spines: `entities.id` (every person-shaped
  fact) and `llm_runs.id` (every AI-produced row points at the call that paid for it).
- **Natural keys = idempotency**; `observed_at` = no-lookahead; the raw layer is immutable.
- **Additive migrations only** (`db.py::_migrate`), with an identifier assertion so a future
  non-literal can't become an injection vector.
- **The archived-pipeline tables are marked `[v1-frozen]`** (10 marked blocks) — populated by the
  first architecture, still read for the backtest appendix, nothing live writes them. Labelled
  rather than hidden, so nobody hunts for a writer that doesn't exist.
- **503 tests**, all deterministic — no network, no LLM, no DB fixtures that need keys. CI runs
  `ruff check .` + `pytest` on every push.
