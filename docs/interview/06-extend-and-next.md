# "What would you build next" — and extending on your feet

The brief: *"We'll go deep on your design choices, trade-offs, and **what you'd build next**, so
come ready to **discuss and extend** your work."*

So expect two modes: (a) *your* roadmap, defended; (b) *their* extension thrown at you live.
Part 1 is what you say. Part 2 is how to answer something you haven't prepped.

---

## Part 1 · Your roadmap, ranked and defended

Lead with **why this order** — it's a prioritisation argument, not a wish list:

> "I'd order it by *what most limits trust in the output*, not by what's most fun to build. The
> top item is a validation gap, because everything downstream inherits it."

### 1 · Freeze a human verdict gold *(the honest gap — say this first)*
- **Problem:** the per-persona materiality verdicts are validated by **inter-model agreement**
  (two vendors, 7% contested). Agreement ≠ correctness — two models can be wrong together.
- **Design:** label ~60 developments per persona with the verdict *I'd* defend (with a second
  human where possible), freeze it exactly like the existing gold — `pre_registered_at`,
  `frozen_at`, per-item `date_verified`, the CI freeze-discipline test — then score the machine
  verdicts as a confusion matrix per persona, and report cross-vendor agreement *versus* accuracy.
- **Why it's first:** it converts my weakest claim into a measured one. It also tells me whether
  the "contested" flag is doing real work — do contested items have a higher error rate? That's
  the question I actually want answered.
- **Cost:** a day of labelling; ~$1 to re-score. No new infrastructure.

### 2 · Wire the alert transport
- **Problem:** the feed exists, the push doesn't.
- **Design:** a `notify` module with one interface and two adapters (Slack webhook, SMTP), fed by
  the existing four alert classes. Three things I'd get right beyond the webhook call:
  **per-persona routing** (investment alerts to one channel, AI-team to another — the personas
  already exist), **idempotent delivery** (an `alerts_sent` table keyed on the same natural keys
  as everything else, so a re-run can't double-notify — the alert feed is currently gated on
  `first_seen`, which means a lead confirmed *after* the cutoff never fires; I'd add a
  `confirmed_at` column to fix that properly), and **a severity threshold** so a push is rarer
  than a report line.
- **Cost:** genuinely ~30 minutes for the naive version, half a day for the idempotent, routed,
  thresholded one. I'd build the second.

### 3 · Open-world nomination — so a new lab can't stay invisible
- **Problem:** closed-world is a precision choice with a real cost: Moonshot/Kimi is invisible.
- **Design:** a **nomination lane**, not auto-admission. Three cheap signals propose candidates:
  a co-author-graph edge from a tracked person to an untracked org; a founder-exit destination
  from the moves lane (I already capture `current_org`); and trending GitHub orgs / model releases
  climbing the adoption rankings with no `lab_key`. Each nomination carries its evidence and lands
  in a review queue in the dashboard — **a human admits**, which preserves the precision guarantee
  and keeps the register scoreable against gold.
- **Why not auto-admit:** it's unscoreable, which breaks the discipline that everything I claim is
  measured. A queue is honest; auto-admission is a quiet accuracy regression.
- **Cost:** ~2 days. The adoption lane already surfaces unmapped models — that's most of signal three.

### 4 · Detect a lab's **strategic drift** *(a signal type the brief names that I only partly cover)*
- **Problem:** the brief lists *"a shift in a lab's strategic direction"* as a target signal. I
  detect discrete events well and *drift* not at all.
- **Design:** the data's already there — insights carry `lab_key`, `kind` and a date; papers carry
  categories. So: per lab, a rolling topic-mix distribution over `kind` + technique family, and
  flag a statistically meaningful shift versus the lab's own trailing baseline (the same
  relative-to-itself idiom as the engagement gate). "DeepSeek's output mix moved from efficiency
  to agents over two quarters" is exactly the kind of thing a PM wants and no single item shows.
- **Why I didn't:** it needs a longer window than 90 days to be honest, and I'd want the
  technique classification running over the full corpus rather than the recent lead.
- **Cost:** ~3 days, mostly backfilling classification over the archive.

### 5 · A licensed people-data tier (PDL) for namesake resolution
- Already **ROI-documented, deliberately not built** — see `docs/deliverable/source-strategy.md`.
- **Evidence:** on a 12-lead queue the free path resolved 6; the other 6 were 3 namesakes plus
  stale/missed moves — exactly what identity-resolved employment data fixes.
- **Design constraint I'd hold:** it feeds **lead-generation and entity resolution only, never the
  confirmation gate.** A vendor record is a structured *claim*, not a citable public page. A
  PDL-sourced lead still needs a public citation, or it's labelled "vendor-attested, uncitable" —
  an explicit, visible trust tier.
- **Why licensed and not scraping:** LinkedIn scraping violates ToS and a third-party proxy just
  launders that. This is the clean version of the same signal.

### 6 · Scale economics
- At daily volume: the Batch API's 50% discount becomes real money; the remaining Opus lanes get
  A/B'd down against the frozen gold (the same measured path that already moved high-volume
  extraction to Haiku); SQLite → Postgres for concurrent writers; the O(n²) insight clustering →
  minhash/LSH.
- **Deferred because** total spend is under $19 and a fresh run is ~$2.60 — optimising that now
  would be premature.

### The ladder if they ask "what would you do with more time?"

| Horizon | What |
|---|---|
| **another week** | verdict gold (1) + alert transport (2) |
| **another month** | nomination lane (3) + strategic drift (4) + more labelled gold roles to lift the AUC denominator |
| **another quarter** | PDL tier, Postgres + Batch API, and the thing I'd most want: a **feedback loop** — see below |

### The one I'd raise unprompted: measuring whether it was *useful*
> "Everything I measure is internal — precision against my key, agreement between judges. What I
> can't measure is the thing you actually care about: **did a PM act on it, and was that right?**
> I'd instrument the report — a thumbs-up/down and 'acted on this' per item — and after a quarter
> you can score materiality verdicts against *realised* usefulness rather than my labels. That's
> the only ground truth that really counts, and it needs users, not code."

---

## Part 2 · Extending on your feet

When they throw an extension at you, resist designing immediately. Run this in ~15 seconds:

> **1. What would it change about the *reader's* decision?** (if nothing, say so — that's taste)
> **2. Where does it attach?** (name the stage: a new lane / a register axis / a scorer input / a
>    delivery framing)
> **3. What's the cheapest honest version?** (deterministic before LLM; existing table before new one)
> **4. How would I know it worked?** (what's the gold, or the proxy — *always answer this*)
> **5. What would it break?** (cost, precision, the noise budget)

Then answer in that shape: *"It attaches at X, the cheap version is Y, I'd validate it with Z, and
the risk is W."* Point 4 is what separates you from someone winging it — the brief's whole
scoring section is about validation.

**Two reflexes to keep:**
- **Reach for the existing invariant.** Most extensions fit an idiom that already exists:
  natural-key idempotency, relative-to-own-baseline thresholds, a `[PURE]` scorer, a cross-vendor
  check, a frozen gold, evidence-carrying rows. Saying *"this fits the same relative-to-itself
  pattern as the engagement gate"* shows the system has a grain.
- **Say the honest no.** If an extension can't be validated, say that's the problem with it, and
  propose the reviewable-queue version instead. That's the closed-world argument, reused.

### Pre-scoped answers for likely curveballs

**"Add a source: patents / job postings / earnings calls."**
> "Job postings are the strongest of those three for you — hiring is a leading indicator of
> strategic direction, and it's public. It attaches as a new ingestion lane with the standard
> client/parse/pipeline shape and a natural key on the posting URL. The cheap honest version is
> counting and classifying roles per lab over time — no LLM needed for the first cut. Validation
> is the interesting part: I'd check it *retrospectively* against moves I already know about, i.e.
> did a hiring spike precede a team's formation. Patents I'd deprioritise: 18-month publication
> lag reintroduces exactly the latency problem that killed v1."

**"Make it real-time."**
> "I'd push back gently and ask what decision needs sub-daily latency. For a fund holding
> positions over quarters, a nightly cycle plus an interrupt channel for material events is
> probably right, and 'real-time' mostly buys noise — the engagement gate literally needs time to
> accumulate signal to measure surprise against. If you *do* want it: the ingestion lanes are
> already independent and idempotent, so they can run on separate cadences; I'd make the X and
> web-search lanes 15-minute polls for the register's top decile only, and leave the rest nightly.
> Cost scales with the paid lane, so I'd gate it on contributor score."

**"Cover non-AI sectors — biotech, defence."**
> "Most of it generalises because the architecture is source-agnostic: register → score →
> extract → judge → deliver, with a value-chain map as the domain-specific layer. What *doesn't*
> generalise is the two things that make it good here: author-position credit assumes a
> publish-heavily culture (biotech has that, defence doesn't at all), and the value-chain map is
> hand-built domain judgment — that's weeks of analyst work per sector, not code. I'd be honest
> that the map is the moat and the code is the easy part."

**"What if a key person leaves and we don't catch it for a month?"**
> "That's the current failure mode and I can bound it: free lanes catch what gets indexed, so a
> quiet departure with no public post can genuinely take weeks. Three mitigations in cost order:
> the register's top decile gets a weekly per-person web search rather than relying on chatter
> (already built, just a cadence change); a licensed employment feed closes most of the rest; and
> the cheapest signal of all — a tracked person's *silence*, an activity gap versus their own
> baseline — is a leading indicator I don't currently use and would add."

**"How would you handle a lab that games this?"**
> "Interesting because the incentive is real — labs already publish strategically. Two defences
> exist by accident and I'd make them deliberate: engagement is measured relative to the account's
> *own* median, so buying reach doesn't help much; and corroboration requires independent lanes, so
> a single loud channel can't manufacture a signal. What's genuinely exploitable is the
> authority tier — a system card is trusted highly by design. I'd want the value-chain read to
> stay skeptical of vendor benchmark claims specifically, which is a prompt-level fix plus
> 'benchmark' being its own `kind` I could down-weight."

**"Your reports are weekly-ish. Why not per-item as it happens?"**
> "That's the alert channel, and the split is deliberate: the report is the *scan* — ranked,
> deduped, diversity-capped so it's readable — and alerts are the *interrupt*, with a higher bar.
> Pushing every item would destroy the filtering property that took most of my effort. The bar is
> the thing I'd tune with you: right now it's confirmed moves, high-signal rumors, adoption swings
> past 0.15, and top-decile insights."
