# Design decisions — every choice, the trade-off, the rejected alternative

The brief says the discussion goes deep on **design choices and trade-offs**. This is the drill
sheet. Format for each: **the decision → why → what I rejected → what it costs me.**

Practise saying the *trade-off* out loud. A decision without a named cost sounds unexamined.

---

## A · Architecture

### A1 · Register-first, not idea-first — **the decision to lead with**
- **Chose:** start from the register of labs+people and work outward.
- **Why:** I built the idea-first version first (detect breakout *ideas* via citation bursts →
  cluster → extract techniques → map to tickers) and **measured it dead**. Citation bursts have
  a **~2-year latency floor**; on a recent window the detector produced **zero clusters**. For an
  early-warning system that's fatal. The brief also specified register-first.
- **Rejected:** the whole v1 architecture — archived under `legacy/` with the post-mortem, and
  at git tag `v1-idea-first`. Its 2023-24 backtest survives as the reports' methodology appendix.
- **Cost:** ~a third of my total spend ($5.22) went to a branch I retired. I'd rather show a
  measured kill than a sunk-cost defence.
- **The line:** *"I'd rather show you a thing I measured and killed than a thing I hoped worked."*

### A2 · Closed-world register (9 curated labs)
- **Chose:** a fixed, curated lab list; discover new **people** inside them continuously, don't
  auto-admit new **orgs**.
- **Why:** precision. Open-world org discovery has far more false positives, and — the deciding
  argument — **there's no answer key for it**, so I couldn't have validated it. Everything I claim
  is scored against a frozen gold; an unscoreable lane would have broken that discipline.
- **Rejected:** open-world nomination from attention/co-author graphs/trending GitHub orgs.
- **Cost:** real. A brand-new lab (Moonshot/Kimi) is invisible. I *do* catch the founder-exit
  **event** (SSI was caught from free HN chatter; `current_org` records the destination), so the
  emergence shows up as a person-signal — I just don't promote the org.
- **Extension is scoped:** a nomination lane that *proposes* orgs for human admission, keeping
  the precision guarantee. See [06](06-extend-and-next.md).

### A3 · Labs as first-class entities, not just their people
- **Chose:** a lab is an entity with its own channels (blog, org X, GitHub org, model/system
  cards, newsroom), tracked in its own right.
- **Why:** most of the highest-value signal — releases, system cards, official announcements —
  is published by the **org**, not a named person. The brief says a people-only tracker "will
  miss releases, system cards, and official announcements entirely," and it's right: the recent
  lead is dominated by org-published items.
- **Rejected:** people-only tracking (simpler ER, one entity kind).
- **Cost:** two entity kinds in one table, and `lab_key` is a **config-file** foreign key
  (into `registry.yaml`) rather than a DB one — a real if minor impurity I can point at.

### A4 · SQLite, one file, one `schema.sql`
- **Chose:** SQLite with natural-key idempotency and an immutable raw layer.
- **Why:** zero-ops, ships in the repo, and the brief asks for "the database: schema and real
  data" — a single file *is* the deliverable. Natural keys mean re-running any ingest is a no-op,
  which is what makes the nightly schedule safe.
- **Rejected:** Postgres (ops overhead for a single-writer workload), or a dataframe/parquet
  layer (loses constraints, which is where idempotency lives).
- **Cost:** single-writer only; no concurrent ingestion. Fine at this scale, wrong at 100× volume
  — and I'd say so.

### A5 · LiteLLM + my own loops, not an agent framework
- **Chose:** one thin client (`llm/client.py`) over LiteLLM; the loops are mine.
- **Why:** the budget ledger has to be **unbypassable**. Every call routes through one place that
  checks the ceiling before spending and writes a two-phase ledger row. A framework with its own
  retry/agent loop would have spent money outside my accounting — which is exactly the bug I hit
  early (the invisible retry burn).
- **Rejected:** LangChain / an agent SDK.
- **Cost:** I wrote the tool-use loop myself (more code, more of my tests).

### A6 · Dashboard reads committed JSON, not a live API
- **Chose:** the Python pipeline exports snapshots; the dashboard is a pure read-only view.
- **Why:** the brief says a demo they can **run locally**, and "keep it light." Standalone means
  `npm install && npm run dev` works with no DB, no keys, no Python. It also makes the UI
  incapable of disagreeing with the reports.
- **Rejected:** an API server (another moving part to run, and keys to hand over).
- **Cost:** the dashboard is as fresh as the last export — it's a snapshot, not live. Deliberate:
  the committed set is coherent with every number quoted in the docs.

---

## B · Trust, hallucination, and epistemics

### B1 · The LLM never emits a ticker — **your best technical answer**
- **Chose:** the LLM classifies a development onto one of 15 families from a **fixed enum**
  (strict structured output); the family→ticker mapping is a **deterministic lookup in pure
  code**. `config/value_chain.yaml` is the *only* source of tickers in the system.
- **Why:** the input is untrusted scraped text. If the model could emit ticker strings, a
  prompt-injection in a blog post could put a stock pick in a PM's report. This makes that
  **structurally impossible** rather than prompt-dependent.
- **Rejected:** letting the model name companies (with a "be careful" instruction).
- **Cost:** the map is my analyst judgment, so it can be wrong or incomplete — which is exactly
  why the Exposure lane exists as an independent, citation-checked second opinion that can
  *grow* the map.

### B2 · Quote-or-drop, not quote-or-flag
- **Chose:** an extracted insight without a verbatim span that string-matches the source is
  **dropped**.
- **Why:** a flagged-but-stored hallucination still ends up in a report someone skims.
- **Rejected:** storing with a confidence score.
- **Cost:** recall. 104 candidates were dropped in the live run; some were surely real but badly
  quoted. I chose precision because the reader's trust is the product. Rejected rows *are* kept
  with a `reject_reason` so I can decompose hallucination vs matcher-miss.

### B3 · Rumor-tier is an epistemic status, not a UI label
- **Chose:** unverified move leads render only under a labelled rumor heading, never interleaved
  with confirmed facts; a **refuted** lead can never re-enter the feed; confirmation requires a
  fetched primary source that *names the person*.
- **Why:** the highest-value people signal is inherently unconfirmed early. Suppressing it loses
  the alpha; presenting it as fact is worse. So: show it, label it, gate it.
- **Rejected:** show-only-confirmed (misses the early signal) or show-everything (launders rumor).
- **Cost:** a reader has to read the label. I mitigate with wording — *"watch, not fact."*

### B4 · LinkedIn: keep the lead, flag it for review
- **Chose:** don't scrape LinkedIn (ToS), don't use a third-party proxy (launders the same
  violation), **but** keep a LinkedIn-sourced lead and mark it **"⚠ needs manual review"** with
  the reason.
- **Why:** I hit a real failure — a Brave search returned a *different* Jared Kaplan (a FinTech
  CEO), producing a bogus "departed Anthropic" rumor dated before Anthropic existed. Both silent
  trust and silent deletion are wrong.
- **Rejected:** scraping; proxy scraping; dropping LinkedIn entirely (my first fix — reverted).
- **Cost:** a human has to adjudicate. That's the honest state of the art without a licensed
  data vendor, which is exactly the PDL case in `source-strategy.md`.

### B5 · Frozen, pre-registered gold sets
- **Chose:** write and human-verify the answer keys **before** the live run, then lock them
  (`frozen_at`), with a **CI test** enforcing the freeze discipline.
- **Why:** it's the only way precision/recall means anything. Locked-before means out-of-sample.
- **Rejected:** labelling after seeing output (would have produced flattering, worthless numbers).
- **Cost:** the gold is small (n=29 on the primary lane) because hand-verification is slow — so I
  report the n and the p-value rather than implying significance.

---

## C · Data science

### C1 · A simple defensible model, not a learned one
- **Chose:** a hand-weighted sum of six normalized signals, log-transformed.
- **Why:** the brief is explicit — *"an arbitrary weighted sum dressed up as a 'score' is a red
  flag; a simple model you can defend and have tested is exactly what we want."* With 18 labelled
  roles, a learned model would overfit instantly and be unexplainable to a PM. So: simple model,
  heavy validation.
- **Rejected:** learning weights (n far too small); an LLM-as-scorer (unexplainable, unstable,
  expensive per person).
- **Cost:** the weights are my priors. I answer that with the **2,000-run ±50% sweep** (top-50
  overlap 47/50) — the ranking doesn't depend on them — plus an **ablation** showing position is
  load-bearing (drop it → AUC 0.40).

### C2 · Engagement measured against the handle's own median
- **Chose:** a post must clear **2× its own account's median likes**, not an absolute threshold.
- **Why:** absolute thresholds encode account size, so OpenAI's routine tweet beats a
  DeepSeek researcher's breakout. Relative-to-self measures *surprise*, which is the signal.
- **Rejected:** absolute like counts; follower-normalized reach.
- **Cost:** a genuinely important but quiet post from a chatty account can be gated out. The
  median is shared as one definition across the gate, the scorer, and the preview so they can't
  drift apart.

### C3 · Adoption by rank, not absolute volume
- **Chose:** usage **rank percentile + momentum** from ~3 years of reconstructed rankings.
- **Why:** it works for **closed** models (GPT/Claude/Gemini) that have no download count.
  Absolute token volume also isn't comparable across providers.
- **Rejected:** HuggingFace downloads (open-weights only — would systematically blind the system
  to the closed frontier).
- **Cost:** rank is relative — a whole-market rise is invisible. And ~3 years came from a
  Wayback backfill, so early points are sparser.

### C4 · The 90-day window
- **Chose:** ~90 days (the brief suggested ~3 months), with recency decay inside it.
- **Why:** long enough to have material, short enough that "recent" is honest.
- **Cost:** a genuinely material item from 100 days ago is invisible. Undated items are excluded
  entirely rather than guessed at — which is why the date-recovery pass mattered.

### C5 · The blind, fame-stripped jury
- **Chose:** validate the score with three cheap models from **three vendors** judging
  **anonymized** dossiers — no names, no follower counts, no scores.
- **Why:** if judges see names they're scoring fame, which is what I'm trying *not* to measure.
  Three vendors so one family's idiosyncratic bias can't carry the vote. Position bias is
  randomized per (pair, juror) with a seeded hash so the stored answer is canonical.
- **Rejected:** one strong judge (single-vendor bias); non-blind judging (measures fame).
- **Cost:** cheap models are weaker judges. But it cost **$0.12** to validate the entire ranking,
  and I also cast blind human votes as a third reference point.

---

## D · The LLM layer

### D1 · Model-per-task routing — quality first, cost as tiebreaker
- **Chose:** Opus only for multi-turn web-search agents (moves, exposure, handle-resolution);
  Sonnet for the structured materiality judgment; Haiku for high-volume extraction and
  classification; cheap cross-vendor models for triangulation.
- **Why:** the agents reason over large untrusted web contexts where quality *gates correctness* —
  that's where the money should go (55 calls ≈ half the spend, and I'd defend that). Short-post
  extraction is a cheap job the grounding gate double-checks anyway.
- **Rejected:** one model everywhere (either overpaying ~5× or under-serving the agents).
- **Cost:** more moving parts. Mitigated by keeping routing in `config/models.yaml` — swapping a
  model is a config change, and `verifier_compare.py` A/Bs two models over the *same* queue
  without mutating it, so a demotion is evidence-based.

### D2 · Two vendors judge every verdict, blind
- **Chose:** Sonnet (primary) + gpt-4o-mini (independent second opinion), neither seeing the other.
- **Why:** I had no human answer key for verdicts, so I needed *some* honest confidence signal.
  Agreement between models from **different companies** is meaningful — a shared wrong answer is
  unlikely because they don't share training or failure modes. Same pattern as the scoring jury.
- **Rejected:** one judge (no confidence signal); self-consistency sampling (same model = same
  blind spots); a second Anthropic model (correlated errors).
- **Cost:** ~2× the calls (still only $2.31), and — say this — **agreement is not correctness.**
  It's a confidence signal, not ground truth. A human verdict gold is the top of next steps.

### D3 · Derive the verdict label from the score
- **Chose:** compute the label (watch/thesis-relevant/actionable) from the 1–5 score via the
  rubric, rather than trusting the model's free-text label field.
- **Why:** models returned labels contradicting their own numbers (a "3" tagged "watch" when the
  rubric says 3 = thesis-relevant). Deriving makes a self-contradictory card impossible.
- **Cost:** I discard information the model volunteered. Acceptable — the rubric *defines* the
  mapping, so the model's label is redundant when consistent and wrong when not.

### D4 · Contested → show both, resolve conservatively
- **Chose:** when the judges differ by ≥2, mark it **contested**, show *both* verbatim answers,
  and present the **lower** call.
- **Why:** the alternative — averaging or picking — hides real uncertainty from a decision-maker.
  Conservative resolution means one model's enthusiasm can't inflate an item up the report.
- **Cost:** more text on the card, and 7% of items carry a visible "we're not sure." I think
  visible uncertainty is a feature for this reader.

### D5 · Prompt v2 was a measured change
- **Chose:** rewrite the materiality prompt with an anchored example per score band,
  **reason-before-score** field ordering, and explicit anti-inflation calibration.
- **Why:** v1 showed a systematic vendor gap (OpenAI averaged 2.6 vs Sonnet 1.92) and a 25%
  contested rate — the rubric was too terse to calibrate against.
- **Result:** gap **0.68 → 0.45**, contested **25% → 7%**. Cost ~$0.80 to re-score.
- **The line:** *"I treated the prompt as a parameter with a measurable effect, not as prose."*

---

## E · Engineering discipline

### E1 · `[PURE]` zones enforced by a test
- **Chose:** deterministic modules (parsers, scoring, rendering) may not import HTTP or LLM
  code — asserted by `tests/test_zones.py`.
- **Why:** it's what makes the eval replayable and the 503 tests fast and offline. A pure
  renderer is golden-file testable.
- **Cost:** occasional awkwardness (a lazy import, a callable passed in) to keep the boundary.

### E2 · One `select_lead()` for the report *and* the dashboard
- **Chose:** selection logic exists once; both surfaces call it.
- **Why:** I'd otherwise be maintaining two definitions of "what matters this week" — and they
  *would* diverge. (Proof it's a real risk: the mover noise floor genuinely *did* diverge, 0.05
  in the report vs 0.15 in the UI, until I found it and hoisted a shared constant.)

### E3 · Budget ceiling fires *before* the call; counts pending and error rows
- **Chose:** check `spent + estimate` against the ceiling pre-call, and sum **all** ledger rows
  including `pending` and `error`.
- **Why:** failed calls still bill. The ceiling can only be **over**-enforced, never under.
- **Cost:** I sometimes stop slightly early. Correct direction for someone else's money.

### E4 · Dry-run by default on every paid script
- **Chose:** no script spends without `--live`; the default prints the plan, per-item cost, total,
  and remaining headroom. All are idempotent (skip-already-done).
- **Why:** €100 of someone else's money, and it makes every cost claim in the write-up
  reproducible before spending.
- **Cost:** two commands instead of one. Worth it.

### E5 · Cross-vendor fallback that was actually exercised
- **Chose:** Exposure discovery = Anthropic (web search + submit tool in one loop), refutation =
  Gemini grounded. **Plan-B `--grounded`:** discovery reroutes to a single grounded Gemini turn and
  verification degrades to **client-side citation corroboration with no LLM** (fetch each cited
  page; keep only if ≥2 load and name the company).
- **Why:** Anthropic's server-side web search proved unreliable mid-run. Both committed exposure
  reports were produced on Plan-B.
- **The line:** *"That's a fallback that got used, not one I wrote in a design doc."*

---

## The three sentences to have ready if asked "what would you change?"

1. *"I'd freeze a human verdict gold — right now the materiality layer is validated by
   inter-model agreement, and agreement isn't correctness."*
2. *"I'd wire the alert transport. I built the feed and left the webhook; given the time I chose
   to make alerts worth pushing over pushing them."*
3. *"I'd add an open-world nomination lane so a brand-new lab can be *proposed* for admission —
   keeping the precision guarantee, because unscoreable discovery is what I was avoiding."*
