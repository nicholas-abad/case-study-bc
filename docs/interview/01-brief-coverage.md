# The brief, line by line → what you built

Every ask in the case-study PDF, what answers it, and the sentence to say. Use this to be
certain you can field *any* "did you do X?" question.

## The graded weights (their table, in their order)

| Weight | Area | Your headline evidence | Where to point |
|---|---|---|---|
| **20%** | Registry of labs and individuals — right entities incl. the layer below, comprehensive, entity-resolved, kept current | 9 labs as first-class entities + **2,871 people**; ER with namesake traps in the frozen gold; **60/60** gold entries human-verified; currency via the moves lane + activity-year cohorts | Register view · `config/registry.yaml` · `eval/labels/register_gold.yaml` |
| **20%** | Signal-vs-noise filtering & quality | **83% precision / 95% recall** vs a gold set frozen *before* the run; four stacked gates | Validation view · `docs/deliverable/final-report.md` §2 |
| **20%** | Scoring / rating — data-science rigor + validation | 6-signal contributor score + 4-signal insight score; **AUC 0.60**, 2,000-run ±50% robustness sweep, ablation (position → 0.40), **blind 3-vendor jury 84%** | Scoring view · `scoring-validation.md` |
| **15%** | Actionable intelligence — reports + alerts, two personas, cited | Two persona reports leading with the 90-day window, every item quote-cited, per-persona **cross-vendor verdict** + value chain in words; PDF export; alert feed with 4 classes | Reports view · `reports/*.md` · `fi alerts` |
| **10%** | Ingestion pipeline — scheduled, multi-source, robust | **16 lanes**, nightly GitHub Actions on a tier that structurally can't spend; natural-key idempotency; throttling; freshness recovery | Ingestion view · `.github/workflows/scheduled-ingest.yml` |
| **10%** | Extraction — structured, attributed, cited insights | **536** insights, **quote-or-drop** (425/427 claims kept; 104 dropped live) | `extraction/agent.py` |
| **5%** | Web interface | 12 views; browse register, see scores *and why*, read reports, configure tracked | `dashboard/` |

**The framing to use:** *"I built to that weighting deliberately — the top three pillars
(60% of the grade) are the three I can put measured numbers behind, and the 5% UI is
intentionally light, as you asked."*

## The system, part by part (their 8 sections)

### 1 · Frame the problem — who & what to track
**They asked:** which labs and individuals matter and why; how do you define "key"; the real
signal is often one layer down; how do you keep the register current as people move and new
names emerge?

**You built:** a deliberately **closed-world** register of 9 labs (OpenAI, Anthropic, Google
DeepMind, Meta AI/FAIR, Meta MSL, xAI, Mistral, DeepSeek, Qwen). "Key" is *defined by a
measured score*, not by fame — and the scoring is explicitly tuned so the **layer below**
surfaces: author-position credit is U-shaped (first + last author), and the whole ranking is
validated on its ability to separate known leads from the layer-below. Currency comes from
three mechanisms: the moves lane (departures/foundings/joins), `latest_year` activity
tracking feeding contribution×recency **cohorts** (so a veteran and an active-now IC can
coexist and be filtered apart), and discovery lanes that add new people continuously.

**Say:** *"'Key' had to be measurable, or it's just my taste. So the register admits people
from five discovery lanes, and a validated score decides who matters — with author position
weighted U-shaped precisely because the brief said the real signal is one layer down."*

**Honest edge:** new *orgs* emerging → I detect the **event** (founder exits, e.g. SSI caught
from free HN chatter; `current_org` records where a departed person went) but I don't
auto-promote a new org to a tracked lab. Deliberate: open-world org admission has far more
false positives and no answer key. Extension is scoped ([06](06-extend-and-next.md)).

### 2 · Ingestion pipeline
**They asked:** heterogeneous sources on a schedule; source selection, rate limits,
deduplication, freshness; reason about which sources are worth the effort; *"a thoughtfully-scoped
set of sources done well beats a broad set done badly."*

**You built:**
- **16 lanes**, each the same shape: `client.py` (HTTP) + `parse.py` (pure) + `pipeline.py`.
- **Scheduled:** GitHub Actions nightly/weekly (`fi refresh --tier daily`), on a tier that
  *structurally cannot spend* — paid lanes need an explicit `--live-x`.
- **Dedup:** every table's UNIQUE constraint is a real-world natural key (arXiv id, post id,
  URL+version) → re-ingesting a day is `INSERT OR IGNORE`, a no-op, never a duplicate.
- **Rate limits:** `ingestion/throttle.py`; the paid X lane is metered and dry-run-first.
- **Freshness:** `observed_at` (first-seen, immutable) vs `last_observed_at`; a free
  date-from-page pass recovers dates the markup omits (took blog coverage 14 → 37 dated).
- **Selection justified by measurement:** `docs/deliverable/source-strategy.md` — I measured
  the *free ceiling* (a 12-lead move queue: free path resolved 6) before arguing for paid.

**Say:** *"I only paid for one source — X, official API, never scraped — and I can show you
the measurement that justified it rather than an assertion."*

### 3 · The register of labs and individuals
**They asked:** labs as **first-class entities** (blog, org X, publications index, GitHub org,
model/system cards, newsroom) because *"a lot of the highest-value signal is published by the
lab, not a named person"*; key individuals incl. the layer below; entity resolution (X handle
= arXiv name = GitHub account); *"a personal post and an official lab post are different kinds
of source"*; part automated, part judgment.

**You built:** labs are rows in `entities` with their own channels — and this is load-bearing:
the recent-developments lead is dominated by **org-published** signal (system cards, release
posts), which a people-only tracker would miss entirely. ER lives in `registry/resolution.py`
+ the `identities` table (namespace/value/tier/evidence), with **match-don't-mint** as the
rule: a name that isn't already in the register never invents a person. Personal vs official
is encoded structurally — `x_posts.entity_id` NULL means an org post, set means a person's.

**Say:** *"The lab-as-entity decision paid for itself immediately — most of what leads the
report is published by the org, not a person."*

**Proof it's tested:** the frozen gold contains 7 ER pairs *including deliberate namesake
traps* (two different "Wei Wang", a transliteration variant) — so the ER claim is scored, not
asserted. Measured F1 100% on the 3 scoreable pairs (4 unscoreable → the documented PDL case).

### 4 · Extraction & intelligence
**They asked:** per tracked entity, extract key contributions/developments over a recent
window (~3 months suggested); structured, **attributed** insights; LLM does the heavy lifting;
*"every insight must be traceable to its primary source: cite cleanly."*

**You built:** a 90-day window; `extraction/agent.py` turns raw content into structured
insights carrying `lab_key`, `kind`, `summary`, **verbatim `quote`**, `source_url`,
`source_tier`, `event_date`. The citation requirement is enforced as a **gate, not a
convention**: if the model can't produce a span that string-matches the source, the insight
is **dropped** (104 dropped in the live run; 425/427 claims kept).

**Say:** *"Attribution isn't a field I hope gets filled — it's a hard gate. No verbatim span,
no insight."*

### 5 · Scoring & rating — the data-science part
**They asked:** score both contributors *and* insights; *"a score is only as good as its
justification: what are the inputs, why those weights, how do you know it's measuring what
you claim? Validate it against ground truth, human judgment, or a defensible proxy. **An
arbitrary weighted sum dressed up as a 'score' is a red flag; a simple model you can defend
and have tested is exactly what we want.**"*

**You built** — two scores, both simple and both tested:
- **Contributor score** (who matters): position .37 · frequency .28 · reports .13 · github
  .09 · adoption .08 · corroboration .05. Every score decomposes into per-signal
  contributions in the UI (no black box).
- **Insight score** (what matters): engagement .35 · recency .30 · authority .20 ·
  corroboration .15.

**Validated four ways** — this is the answer to their red-flag warning:
1. **Ground truth:** role-separation **AUC 0.60** against held-out gold roles.
2. **Robustness:** 2,000 random re-weightings, every weight ±50% → top-50 overlap median
   **47/50**, AUC never leaves [0.54, 0.65]. *The weights aren't cherry-picked.*
3. **Ablation:** drop author-position → AUC collapses to **0.40**. I know which signal carries it.
4. **Human + independent judgment:** a **blind 3-vendor jury** (Claude/Gemini/GPT-4o-mini)
   judging **anonymized, fame-stripped** dossiers — 84% inter-model agreement, plus my own
   blind human votes (66% human↔jury).

**Say (memorize this one):** *"You warned that an arbitrary weighted sum is a red flag. So:
the weights are hand-set but I ran 2,000 perturbations to prove the ranking doesn't depend on
them, an ablation to show which signal actually carries it, and a blind cross-vendor jury on
fame-stripped evidence as an independent check. And I'll volunteer the limit: AUC 0.60 means
the coarse tiering is validated and the fine ordering inside the layer-below is not."*

### 6 · Signal vs. noise — the most important part
**They asked:** *"Most of the firehose is noise. The system must surface the genuinely
important, novel, and actionable, and suppress everything else. This is where taste shows."*

**You built four stacked gates**, cheapest first:
1. **Engagement gate (pre-LLM):** an X post must clear **2× its own handle's median likes**.
   Noise is rejected *before it costs a token*.
2. **Grounding gate:** quote-or-drop.
3. **Lead gate:** dated **and** inside 90 days **and** score ≥ 0.5 → 363 of 536 pass.
4. **Selection + judgment:** per-persona materiality re-rank, then per-kind (≤3) and per-lab
   (≤2) diversity caps so one chatty account can't own the report → 8 shown.

**Measured** against the frozen gold: **83% precision / 95% recall**.

**Say:** *"The gate order is deliberate: the cheapest filter runs first and rejects on the
account's own baseline, so noise never reaches an LLM. And I report the number against an
answer key I locked before the run, so it's out-of-sample."*

**Honest edge to volunteer:** per-lane, the **blog lane has 100% recall but 0%
noise-rejection** — meaning blog noise is being caught by the *score floor*, not by
extraction. That's a known, located weakness.

### 7 · Actionable intelligence — reports + alerts
**They asked:** **Reports** — periodic digest, readable in the app, **exportable as PDF**.
**Alerts** — *"when something material appears, push it (e.g. Slack/email) to the right
audience."* Both cited and per-persona. *"'Actionable' means a reader knows what it means and
what to do, not just a summary of what happened."*

**You built:**
- **Reports:** two personas from **one shared core** (`delivery/`), leading with the 90-day
  window, every item quote-cited, readable in the app **and** exported as equity-research-styled
  PDFs (`just report-pdf`, in-app Download button).
- **"What to do" is a real judgment, not a restatement:** each development gets a per-persona
  verdict (investment: watch → thesis-relevant → actionable; AI team: ignore → investigate →
  adopt), scored **cross-vendor** by two models from different companies, blind. Agreement =
  confidence; a wide gap is shown as **"contested"** with *both* answers rather than one being
  quietly picked. For the investment persona it also names the **non-obvious mid-cap
  beneficiary in words**, with the reasoning for why *this* development maps there.
- **Alerts:** `fi alerts --since` — four classes: confirmed moves · high-signal rumor leads
  (self-announcements or crowd attention ≥50) · adoption swings \|Δ\|≥0.2 · top-decile fresh
  insights. Cited, deduped, epistemically gated (a refuted lead can never re-enter the feed).

**⚠ THE GAP — rehearse this:** the alert **transport** (Slack/email push) is not wired. The
docstring says so explicitly: *"Slack/email delivery is a webhook away (out of scope); this
command IS the alert feed."*

**Say:** *"I'll flag this before you find it: alerts compute but don't push. I built the
feed — the classification, the epistemic gate, the citations — and left the transport as a
documented webhook call. Given the last few hours, I chose to spend them making the alert
*worth pushing* — that's the cross-vendor judgment layer — over wiring a Slack call I was
confident about. If that was the wrong trade, it's a 30-minute fix and I'd take the note."*

### 8 · Web interface
**They asked:** browse the register · see scored insights **and why they were flagged** · read
past reports · configure what's tracked. *"Keep it light and quick. Don't spend too much time
polishing the UI."*

**You built** all four, plus a guided tour:
| Their ask | The view |
|---|---|
| browse the register | **Register** (+ Scoring: ranked list with per-signal breakdown bars) |
| scored insights **and why flagged** | **Signals** + the Reports lead — click any item for the cited quote, a *why-this-score* breakdown, and the two judges' verdicts |
| read past reports | **Reports** (+ PDF download) |
| configure what's tracked | **Tracked config** |
| — | **Guided tour**: an 8-step plain-language walk for a first-time reader |

The nav is literally *your* 8 parts in order. It's **standalone** — reads committed JSON, so
`npm install && npm run dev` works with no DB and no keys.

**Say:** *"I kept the UI light as you asked — but I did spend time on one thing: making every
number clickable back to its evidence, because 'why was this flagged' was an explicit ask."*

## The 8 deliverables (their list)

| # | Their deliverable | Where it is | Talking point |
|---|---|---|---|
| 1 | **Source code** — clear, modular, good primitives (ingestion, extraction, scoring, storage, orchestration, delivery) + README + locally-runnable demo | `src/frontier_intel/*` one package per concern; `[PURE]` zone contract enforced by `tests/test_zones.py`; 503 tests; README; standalone dashboard | *"The `[PURE]` boundary is enforced by a test: deterministic modules can't import HTTP or LLM code, which is why scoring and rendering replay exactly."* |
| 2 | **The database** — schema and real data | `storage/schema.sql` (40 tables, commented) + **`storage/README.md`** (plain-language guide + diagrams) + real data (107 MB, gitignored; `just db-package` zips it to 31 MB) | *"One SQLite file, natural keys everywhere for idempotency, and a README that explains it in five layers with a diagram."* |
| 3 | **Architecture write-up** — stack + why + **model selection per task** + **fallback strategies** | `final-report.md` §1 (12-row task→model→why→cost table + a fallbacks section) | see [04](04-design-decisions.md) |
| 4 | **Prompts** with design rationale | README **Prompts** section (task → constant → file, 9 prompts); inline beside their schemas; every one carries a `PROMPT_VERSION` | *"Prompts live next to the schema they produce and are versioned, so a prompt change is a traceable event — same discipline as the gold sets."* |
| 5 | **Evaluation** — extraction quality, hallucination control, scoring validation, **ground-truth approach** | `final-report.md` §2 + `scoring-validation.md` + `eval/labels/*.yaml` | *"Two frozen gold sets, both written and locked before the run."* |
| 6 | **Tokenomics** — token usage + $ per workflow + how cost shaped model choices | `final-report.md` §3 (per-workflow table from the live ledger) | *"Every number comes from the `llm_runs` ledger, not an estimate."* |
| 7 | **Final report** — works / next / learned / **3–5 real insights** | `final-report.md` §4 + PDF | the five insights are your proof |
| 8 | *Optional:* Loom / video demo | **not done** | *"I put that effort into the in-app Guided Tour instead — same walkthrough, but always current and clickable rather than a recording that goes stale."* |

## Full honest-gap list (so nothing surprises you)

| Gap | Severity | Your line |
|---|---|---|
| Alert **push** transport (Slack/email) not wired | real, on a 15% pillar | see §7 above |
| No video demo | optional in the brief | replaced by the Guided Tour |
| New **orgs** not auto-admitted (Moonshot/Kimi untracked) | partial on the 20% registry pillar | *"I detect the founder-exit event; I don't auto-promote the new org. Closed-world was a precision choice with no answer key for the alternative."* |
| Materiality verdicts validated by inter-model agreement, not human gold | honest limit | *"Agreement isn't correctness. It's a confidence signal and I label it as one."* |
| Small n (29 gold items; 21 concordance pairs, p=0.19) | honest limit | *"Directional. I report the p-value rather than hide it."* |
| Blog lane: 0% noise-rejection | located weakness | *"The score floor is doing that work, not extraction. I know where the fix goes."* |
| X API meter exhausted | operational | *"Budget discipline — the meter is separate from the €100 LLM ceiling and I stopped rather than overrun."* |
| Dossier agent is backtest-only | scoping | *"A prototype from the v1 era. I left it labelled rather than pretend it's live."* |
