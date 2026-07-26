# High-level overview — the pipeline

The version you can say out loud and draw from memory.

## The whole system in one diagram

```
                    16 SOURCE LANES  (15 free · 1 paid)
   papers · lab blogs · X · model cards · usage rankings · GitHub
   conferences · podcasts · web search (HN / Google News / Brave)
                              │
                              ▼
                    ┌──────────────────┐
                    │  1 · INGEST      │  natural keys = idempotent
                    │  raw, immutable  │  nightly, can't spend
                    └────────┬─────────┘
                             ▼
                    ┌──────────────────┐
                    │  2 · REGISTER    │  9 labs as FIRST-CLASS entities
                    │  who exists      │  + 2,871 people, entity-resolved
                    └────────┬─────────┘
                             ▼
                    ┌──────────────────┐
                    │  3 · SCORE       │  contributor score = who matters
                    │  who matters     │  (validated: AUC + sweep + jury)
                    └────────┬─────────┘
                             │
              ┌──────────────┴──────────────┐
              ▼  PEOPLE TRACK               ▼  MODELS TRACK
      ┌───────────────┐             ┌────────────────────┐
      │  5 · MOVES    │             │  4 · SIGNALS       │
      │  who's leaving│             │  what labs shipped │
      │  (rumor-tier) │             │  → + ADOPTION      │
      └───────┬───────┘             └─────────┬──────────┘
              │                               │
              └──────────────┬────────────────┘
                             ▼
                    ┌──────────────────┐
                    │  JUDGE           │  per-persona materiality verdict,
                    │  what to do      │  scored CROSS-VENDOR (2 models)
                    └────────┬─────────┘   + value-chain read (which
                             │               suppliers benefit)
                             ▼
                    ┌──────────────────┐
                    │  6 · VALIDATE    │  vs FROZEN pre-registered gold
                    │  measured, not   │  83% precision / 95% recall
                    │  asserted        │
                    └────────┬─────────┘
                             ▼
              ┌──────────────┴──────────────┐
              ▼                             ▼
    ┌───────────────────┐        ┌───────────────────┐
    │ INVESTMENT REPORT │        │  AI TEAM REPORT   │   ← 7 · DELIVER
    │ tickers · theses  │        │ adopt/investigate │   + alerts + dashboard
    └───────────────────┘        └───────────────────┘

    ═══ throughout: LLM SPEND LEDGER (hard ceiling fires BEFORE each call) ═══
                              8 · EXPOSURE  (beyond-brief extension)
```

## How to draw it on a whiteboard in 60 seconds

Say this while you draw — five strokes:

1. **A funnel of sources at the top.** *"Sixteen lanes, one paid."*
2. **One box: the register.** *"Nine labs as first-class entities plus ~2,900 people. This is
   the foundation — everything downstream is only as good as who you chose to follow."*
3. **A fork into two tracks.** *"People on the left — rank them, watch who leaves. Models on
   the right — what each lab shipped, and whether it's actually being used."*
4. **The tracks rejoin into one judgment box, then a validation box.** *"They meet here,
   where each development gets a per-persona verdict from two independent models, and the
   whole thing is scored against an answer key I froze before running."*
5. **Two output boxes.** *"Same core, two last-mile framings — exactly as the brief asked.
   Not two systems."*

Then add one line under it all: *"and every LLM call goes through a spend ledger with a hard
ceiling that fires before the call, not after."*

## The 8 stages, one line each

*(These are the brief's own 8 sections — and the dashboard nav is literally this list in order.)*

| # | Stage | One line |
|---|---|---|
| 1 | **Frame** | 9 curated labs, closed-world by design; "key" is *measured*, not asserted. |
| 2 | **Ingest** | 16 lanes on a nightly schedule; natural-key idempotency; only X costs money. |
| 3 | **Register** | Labs *and* people as entities; ER links one person's arXiv/GitHub/X into one identity. |
| 4 | **Signals** | What each lab shipped, quote-grounded, + real-world adoption rank & momentum. |
| 5 | **Moves** | Who's leaving/founding/joining — staged as labelled rumors until a citation confirms. |
| 6 | **Validate** | Precision/recall vs a frozen gold; the score vs a blind cross-vendor jury. |
| 7 | **Deliver** | Two persona reports (+ PDF), an alert feed, and the dashboard. |
| 8 | **Exposure** | *Beyond brief:* open-world discovery of exposed mid-caps, citation-checked. |

## Why two tracks, and why they rejoin

**The insight:** the brief describes two different kinds of signal that need different
machinery, then wants one answer.

- **People signal is about *who*.** It's slow-moving, and its value is in the *ranking* — a
  departure only matters if the person matters. So the people track needs a validated score
  first, then move detection on top of it. That's why Daya Guo's departure ranked #1 with
  **zero** web attention: materiality = contributor score blended with crowd attention, so a
  top contributor surfaces even when nobody's talking.
- **Model signal is about *what*.** It's fast-moving and self-published, so it needs freshness
  gates and grounding, not ranking of people. Plus a second axis the brief hinted at
  ("often before it shows up in a product") — **adoption**: is the model actually being used?
  I reconstructed ~3 years of OpenRouter usage rankings to get rank + momentum, which works
  for closed models that have no download count.
- **They rejoin at judgment** because the *reader* doesn't care about my internal taxonomy.
  A PM wants one ranked list of what matters this week, whether it's a person or a release.

**Say:** *"Two tracks, one shared core, one merged output — because the machinery genuinely
differs but the reader's question doesn't."*

## Two personas from one core

The brief: *"Build one shared core (ingestion → register → extraction → scoring) and two
tailored last-mile outputs... We want to see that you understand the difference and tailor the
output, not that you build two separate systems."*

Everything up to `delivery/` is shared. The split happens in exactly three places:

| | Investment team | AI team |
|---|---|---|
| **Question** | "what does this mean for our positions?" | "what should we adopt or investigate?" |
| **Ordering** | corporate events + releases + efficiency first | capability + releases + architecture first |
| **Verdict ladder** | watch → thesis-relevant → **actionable** | ignore → investigate → **adopt** |
| **Extra payload** | the **value chain in words** — which supplier one layer down benefits, named | a build-relevance takeaway |

Same facts, same citations, same scores — three narrow divergences. **One shared
`select_lead()` function** serves both the report and the dashboard, so the UI can never
disagree with the PDF.

## Data at a glance

| | |
|---|---|
| Labs tracked | **9** (as first-class entities, not just their people) |
| People scored | **2,871** |
| Papers | ~24,600 (arXiv + OpenAlex enrichment) |
| X posts | **824** (official paid API; engagement-gated) |
| Lab blog posts | 1,217 |
| Model/system cards | 12 (highest-authority tier) |
| Usage observations | **~78,000** (daily + ~3-yr Wayback backfill) |
| Conference talks / podcasts | 5,409 / 2,417 |
| Grounded insights | **536** (363 inside the current 90-day window) |
| Move leads | 34 (8 verified) |
| Total LLM spend | **$18.58** of the €100 |

## The 5-minute version (narrative)

> "The brief asks for intelligence on frontier labs, filtered hard, for two audiences.
>
> I started with the obvious approach — detect which *ideas* are breaking out, using citation
> bursts — and I killed it after measuring it. Citation bursts have a **two-year latency
> floor**; run on a recent window the detector fired on **nothing**. That's fatal for an
> early-warning system, so I inverted to what the brief actually specified: **register-first**.
>
> The register is the foundation: nine labs as first-class entities — which matters more than
> it sounds, because most of the highest-value signal is published by the *org*, not a person —
> plus about 2,900 people inside them, entity-resolved so one researcher's arXiv name, GitHub
> login and X handle are one identity, with namesake traps in my test set to prove it.
>
> From there, two tracks. The **people** track ranks who matters with a six-signal score, and
> I validated it three ways because the brief warned that an arbitrary weighted sum is a red
> flag: an AUC against held-out roles, a 2,000-run robustness sweep, and a blind three-vendor
> jury judging fame-stripped evidence. On top of that ranking, a moves lane detects who's
> leaving — ranked by *materiality*, which is why it surfaced a key DeepSeek researcher's
> departure that had zero web buzz.
>
> The **models** track reads what each lab shipped from its own channels, grounded
> quote-or-drop — no verbatim span, no insight — plus real-world adoption from three years of
> usage rankings.
>
> Then the part I'd point at: the **judgment** layer. Each development gets a per-persona
> verdict, scored by two models from *different vendors*, blind to each other. Agreement is my
> confidence signal; when they disagree widely I mark it 'contested' and show both answers
> rather than laundering one. And for the investment persona it names the non-obvious mid-cap
> beneficiary, because 'buy the lab' is a mega-cap everyone already owns.
>
> All of it scored against answer keys I froze *before* running: 83% precision, 95% recall on
> the signal-vs-noise question. Total spend $18.58, because cheap deterministic signal ranks
> everyone and the LLM budget only touches the few."

## The 10-minute version — what to add

Add, in this order (drop from the bottom if time runs short):

1. **The containment argument** (60s) — the LLM never emits a ticker; it picks a family from a
   fixed enum and the ticker mapping is a deterministic lookup. So untrusted scraped text
   cannot inject a stock pick. *This is the single best technical answer you have.*
2. **The gate stack** (45s) — engagement gate before any token is spent, then grounding, then
   dated+in-window+floor, then diversity caps. Cheapest filter first.
3. **Model routing** (60s) — Opus only for the multi-turn web-search agents, Sonnet for
   structured judgment, Haiku for high-volume classification, and cheap cross-vendor models
   for triangulation. Then the number that makes the point: the scoring jury validated the
   *whole* ranking for **12 cents**.
4. **The exposure lane** (60s) — beyond brief: given only a technique's own evidence and *no*
   ticker list, an agent found exposed mid-caps and **diverged from my own pre-registered
   analyst guess**. That disagreement is the point; it grows the map from evidence.
5. **The honest weaknesses** (45s) — alerts don't push; small n; verdicts validated by
   agreement not ground truth. Volunteer these.
