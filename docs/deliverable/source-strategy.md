# Source strategy: what we build free, and where paid enrichment earns its cost

_Frontier Lab Intelligence · build-vs-buy for the moves signal · 2026-07-17_

The system's flagship signal is **who is moving between frontier labs** — the most
actionable output for both personas (investment: a move → thesis/tickers; AI team: a
move → who to watch). This note sets out how much of that signal we get for free, where
the free path provably stops, and the one paid tier (People Data Labs) whose ROI we
established **empirically** rather than by assertion.

## The principle: measure the free ceiling before you spend

We built three free/cheap move sources before considering any vendor:

| Lane | Cost | What it catches | Structural blind spot |
|---|---|---|---|
| OpenAlex affiliations | free | lab→lab moves visible in publication metadata | can't see founder-exits or moves into non-indexed labs (Anthropic) |
| Conference-transition parse | free | stated-affiliation changes year-over-year | namesake collisions; stated ≠ current |
| Cited moves-agent (Opus / Gemini web-search) | ~$0.03–0.19/lead | founder-exits + non-indexed labs, with a public citation | corroboration fetch fails on JS pages / paywalls / bot-blocks; namesakes |

Every source is gated by the same discipline: a claim lands in a `move_leads` staging
table as **unverified**, and only flips to **confirmed** (feeding the eval) via a public
citation that fetches and mentions the person, or an explicit human decision. Nothing
becomes a "fact" on a single model's say-so.

## Exhibit A: the measured ceiling (12-lead queue, 2026-07-17)

We ran the full moves pipeline live over the conference-derived queue, then a dual-vendor
A/B verifier (Opus tool-loop vs Gemini grounded search), then a human review of the
residue. Outcome:

- **6 / 12 leads confirmed** by the free + agent path (with public citations).
- **6 / 12 required judgment the free path structurally cannot supply** — and a manual
  LinkedIn review resolved each one:

  | Residual lead | Why the free path failed | What resolved it |
  |---|---|---|
  | Hao Zhou → Qwen | namesake: a *different* Hao Zhou is still at DeepMind/Gemini | identity resolution |
  | Lei Zhang → OpenAI | namesake: this Lei Zhang went OpenAI→GDM and stayed | identity resolution |
  | Daniel Jiang → FAIR | namesake: this Daniel Jiang has been at Meta since 2019 | identity resolution |
  | Milad Nasr → OpenAI | stated move was **stale** — he is now at Anthropic (Feb 2026) | current employer + history |
  | Christopher Choquette-Choo, Matthew Jagielski | true moves; agent citation was a JS-rendered page the fetch couldn't read | (confirmed on human render) |
  | Jeff Clune → GDM | staged claim was a stale part-time *advisory* role; the real signal was **co-founding Recursive (Jan 2026)** — a founder exit | employment history |

The pattern is unambiguous: the free path's residue is **identity resolution** (3
namesakes) and **employment freshness / non-indexed coverage** (2 stale-or-missed moves).
Those are not tuning problems — they are the boundary of what free publication and
conference metadata can express.

> Bonus finding from the same review: **4 of the 6 confirmed moves are departures from
> Google DeepMind** (→ OpenAI ×3, → Anthropic). A thesis-grade concentration pattern,
> surfaced by the pipeline, not hand-picked.

## The paid tier: People Data Labs (PDL) — evidence-backed, scoped, deferred

The manual LinkedIn review that closed the queue *is* PDL's product delivered as an API.
Every residual lead maps to a PDL capability:

- **Identity-resolved person records** → the 3 namesakes disambiguate (matches on
  field / coauthors / prior employer, not just name). This is the documented **ER F1
  gap**.
- **Structured employment history with dates** → current employer + transition dates (the
  Nasr and Clune cases).
- **Coverage of non-indexed labs** → PDL's LinkedIn-derived employment sees Anthropic,
  which OpenAlex cannot.

**Where PDL plugs in — and where it does not.** PDL feeds the **lead-generation** lane
(higher-recall than conference transitions) and the **entity-resolution** lane (resolves
namesakes, attaches handles). It does **not** become the confirmation oracle: PDL returns
a structured *claim*, not a citable public *page*, so the cite-and-corroborate gate stays.
A PDL lead confirms either via a public citation or via an explicit, labelled
`source=pdl` "vendor-attested, un-citable" tier — a deliberate trust decision, never a
silent one.

**Compliance is a point in PDL's favour, not against.** We used LinkedIn-grade signal by
hand today; doing that *programmatically* by scraping LinkedIn violates their ToS. PDL is
the **licensed, contractually-clean** way to obtain the same employment signal. Consistent
with our data-handling rule, PDL data is treated as non-committable — it lives behind the
API, gated and ephemeral, never checked into the repo.

**Honest caveats.** PDL is per-match priced and typically requires a paid plan (not tiny
pay-as-you-go), though a bounded top-N register (hundreds of people) is cheap per lookup.
PDL is also not ground truth — it can be stale — so it *shrinks* the human review queue
rather than eliminating it.

**Recommendation.** Adopt PDL as the next enrichment tier when the register scales beyond
what a periodic manual review can absorb. It is deliberately **not** built for this
deliverable: the disciplined sequence is free-first → measure the ceiling → buy the tier
that provably clears the residue. This note is the ROI justification; the 12-lead queue is
the evidence.

## Discovery side: the same coverage gap, closed for free with arXiv

The moves lane isn't the only place OpenAlex is blind. **Discovery** (who is at each lab)
is OpenAlex-works-based, and OpenAlex returns **0 authorships** for the org-authored
flagship reports — GPT-4, the Llama 3 herd, DeepSeek-R1 — i.e. the teams at the labs that
matter most. The instinct is to reach for a paid source; the free fix turned out to be
sufficient. **arXiv's own metadata carries the full ordered author list** those reports
publish (verified: 281 / 561 / 200 authors), so a thin arXiv fallback behind OpenAlex in
report-discovery recovers them. Measured lift, report-people per lab:

| lab | OpenAlex only | + arXiv fallback | recovered |
|---|--:|--:|--:|
| OpenAI | 26 | 289 | +263 (GPT-4 team) |
| Meta (FAIR/flagship) | 95 | 596 | +501 (Llama 3 herd) |
| DeepSeek | 243 | 369 | +126 (R1 team) |

This is built and live. The lesson generalises the build-vs-buy discipline: **not every
coverage gap needs a vendor** — the flagship-team discovery gap looked like a PDL/paid-API
problem but was closed by a free, authoritative source once we checked empirically rather
than trusting one index's zero. PDL remains justified for what arXiv/OpenAlex genuinely
cannot supply — *current employment and identity resolution* (the namesake + freshness
residue above) — but raw lab-membership discovery is now a solved, free problem.

## Entity resolution: the ER-verifier, and why NOT fuzzy matching

ER (linking a person's arXiv name ↔ GitHub ↔ X handle, while keeping same-named
strangers apart) is precision-first by design: `resolution.py` does exact
normalized-name equality and clusters on OpenAlex author-ids, so the two "Wei Wang"s
stay in different clusters. The eval measures **P=R=F1=100% on the scoreable set** (3 of
7 gold pairs); the other 4 are **unscoreable — coverage-gated, not accuracy-broken**: they
use synthetic namesake ids a real register can't contain, or cross-source (handle) pairs
that need handles the free lanes don't yet attach at scale. The score reflects what the
register can actually see, and is honest about what it can't (the PDL residue above).

**Rejected: blanket fuzzy matching.** A name-similarity threshold would help a typo
variant ("Deng"↔"Dengr") but would *merge* the two Wei Wangs (string-identical) —
turning the namesake guard into false-positive merges and destroying ER precision,
the metric that matters most (an over-merge corrupts both people's signals, and
un-merging is harder than merging). String distance can't disambiguate identical
names; *evidence* can. Fuzzy is only safe constrained (within an already-id-
disambiguated cluster, or gated on shared coauthors/institution).

**The sound lift: an evidence-based ER verifier.** The same bounded, cited pattern as
the moves verifier — for a candidate identity pair, search + judge same/different with
evidence ("is arXiv 'Andrej Karpathy' the same as github 'karpathy'?" → his site links
it). This reasons over evidence, not string overlap, so it handles both handle↔name
and namesakes correctly. It is the same capability as the PDL identity-resolution tier
(`resolution.py`: "cross-source ID linkage is the real fix"). Deferred with PDL —
bounded LLM spend, precision-first, not built pre-deadline.
