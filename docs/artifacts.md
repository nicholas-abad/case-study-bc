# Visual documentation (artifacts)

Interactive companion pages for this system, hosted as Claude artifacts. Each is a
self-contained page — **private by default**; open the artifact's *Share* menu to give a
reviewer (e.g. BIT) access.

Together they cover the three things a reader wants: **how it works** (pipeline map),
**what it produces** (persona briefing), and **why these data-source choices** (scorecards).

---

## 1. Pipeline map — architecture + evaluation
<https://claude.ai/code/artifact/b2b0d686-5b84-4d1c-9dfc-589fc9337e7d>

The end-to-end system as **stage 0 (the pre-registered gold set) + 7 stages**:
`discover → resolve (ER) → rank → detect moves → enrich → map → deliver`.

For every stage it shows:
- **status** — built · in-PR · planned;
- **cost tier** — free · cheap-LLM · vendor (PDL) · agentic loop (the deliberate
  free-first cost gradient);
- **module** — the file that runs it;
- **ideal output** — what "good" looks like;
- **correctness** — how it's checked, tagged by *type*: gold metric · precision-by-sampling ·
  by-construction · grounded · judge/human;
- **could add / if time** — the parked backlog per stage.

Stage 0 documents **how the gold set was created** (scope → pre-registered before any
code → best-effort draft with confidence tiers → human-verified/dated/sourced → frozen
answer-keys split from living config). Doubles as the architecture + evaluation sections
of the write-up.

## 2. Persona briefing — the deliverable (mockup)
<https://claude.ai/code/artifact/66e99b7f-e992-4bbc-ab4a-f973b057c863>

The two persona reports rendered with **real verified moves**:
- **Investment** — each move → ticker(s) + direction → thesis → BIT-book tag
  (held / thesis-aligned / new); private destinations read as founder-exit *watch* signals.
- **AI team** — works-on · notable output · X presence · verdict (adopt / investigate / watch).

A "fields behind this view" footer marks which fields we capture today vs need to enrich
(toggle to highlight the new ones) — i.e. the enrichment spec, derived from the report.

## 3. Source-strategy scorecard (earlier)
<https://claude.ai/code/artifact/d532c1bc>

The weighted decision on which data sources to buy/build (X, PDL, agents) against the
€100 budget — source coverage vs cost.

## 4. Contributor-priority scorecard (earlier)
<https://claude.ai/code/artifact/b2fac880>

The scoring-design reasoning: signals, weights, transforms, and the U-shaped author
position, with the measured AUC experiment behind them.

---

*Artifact URLs are stable across redeploys. If a link 404s, the artifact may not be
shared yet — open it while signed in as the owner and use the Share menu.*
