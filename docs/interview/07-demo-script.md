# Demo script — if a laptop is open

The nav is ordered as the brief's 8 parts, but **don't demo in nav order.** Demo in the order
that answers their most important question first: *did it surface something we'd want to know,
and did it keep the noise out?*

## Before you go in

```bash
cd frontier-intel/dashboard && npm install && npm run dev     # http://localhost:3000
```

- Have it **already running** — don't install in front of them.
- Have the two persona PDFs open in tabs as a fallback (`reports/investment.pdf`, `ai_team.pdf`).
- Second terminal open in the repo root for the two commands in §Terminal below.
- Browser zoom ~110% if you're sharing a screen.

## The 5-minute path (evidence first)

### 1 · Reports → Investment *(~90s)* — the actual deliverable
Land here, **not** on the architecture.

- Point at the header: *"8 shown of 363 quality-gated"* → **"the filtering is visible, not implied."**
- Expand the **Qwen3.8** item and walk the four things inside it:
  1. the **verbatim quote** + source link → *"every claim traces to a primary source."*
  2. **why this score** — the per-signal bars → *"no black box."*
  3. **what to do** — *both judges*, their verdicts and reasoning, and the agree/contested marker
     → *"two models from different companies, judged blind. Agreement is my confidence signal."*
  4. the **Investment read** in words → ONTO/FORM/ACLS named, ASML/AMAT labelled consensus
     → *"one layer down the value chain, which is your mandate — not the mega-cap."*
- Click a ticker → the company popover. *"A PM shouldn't have to know what ONTO is."*
- Toggle to **AI team** → same item, different ladder (adopt/investigate) → *"one core, tailored
  last mile — not two systems."*
- Hit **Download PDF** → *"and it exports as the brief asked."*

### 2 · Validation *(~45s)* — "did it keep the noise out"
- **83% precision / 95% recall** vs the frozen gold. Say the word **frozen** and why it matters:
  *"locked before the run, so it's out-of-sample."*
- Panel numbers: 84% inter-model agreement, and **point at the non-significant p-value yourself**:
  *"62% concordance, p=0.19 — I print that rather than round it away."*

### 3 · People moves *(~45s)* — the best anecdote
- **Daya Guo, #1 on the watch-list, zero web attention.** *"It surfaced because his contributor
  score is the highest in the set — materiality, not buzz. That's your 'key researcher quietly
  moving' case."*
- Scroll to a **⚠ needs manual review** card → the LinkedIn story in one line: *"a name search hit
  the wrong Jared Kaplan. I won't scrape LinkedIn and I won't silently trust or drop it — so it's
  shown, flagged, with the reason."*
- Note the rumor/verified split → *"status is epistemic, not cosmetic."*

### 4 · Scoring & rating *(~60s)* — the 20% pillar
- The ranked list with **breakdown bars** → the six signals and their weights.
- Click a **cohort** (rising / established) → *"contribution × recency, so a veteran and an
  active-now IC coexist and are filterable apart."*
- Then say the validation sentence out loud: *"AUC 0.60, 2,000-run ±50% sweep with top-50 overlap
  47/50, ablation shows position carries it, and a blind three-vendor jury agrees 84%. Coarse
  tiering validated; fine ordering inside the layer-below, not yet."*

### 5 · Exposure discovery *(~40s)* — beyond brief
- ALAB / CRDO / COHR / FN / MPWR / HPE, each citation-checked. *"No ticker list was given to the
  agent. It diverged from my own pre-registered guess — that divergence is the point of a second
  opinion. And it declines names: SMCI is excluded with a stated reason."*

## If you get 10 minutes — add these

| Add | The line |
|---|---|
| **Ingestion** — expand a source card | *"16 lanes, each with a live example row. X is the only paid one — official API, never scraped, and engagement-gated at 2× the handle's own median before an LLM ever sees it."* |
| **Signal vs. noise** | the gate stack, cheapest filter first |
| **Register** | labs as first-class entities; ER with namesake traps in the test set |
| **Tracked config** | *"and you can see exactly what's being tracked"* — the brief's fourth UI ask |
| **Guided tour** (step 1) | *"and this is how I'd onboard a new reader — eight steps, plain language."* Good closer if they seem interested in the product, not the code. |

## Terminal moves that land well

Two only — don't turn it into a tour.

**1 · Dry-run cost discipline** (my favourite thing to show):
```bash
uv run python scripts/score_recent_materiality.py        # no --live
```
> *"Every paid script is dry-run by default: it prints the item count, per-vendor cost, projected
> total and remaining headroom against the ceiling — and spends nothing. That's how every cost
> number in my write-up was known before it was spent."*

**2 · The ledger is the source of truth**:
```bash
sqlite3 -header -column data/frontier.sqlite \
  'SELECT model, COUNT(*) n, ROUND(SUM(cost_usd),2) usd FROM llm_runs GROUP BY model ORDER BY usd DESC'
```
> *"Every tokenomics number comes from here, not an estimate. Opus is 228 calls and $11.67 — the
> three web-search agents. gpt-4o-mini is 694 calls and eight cents."*

If they ask about tests: `just test` → **503 passed**, *"all deterministic — no network, no LLM."*

## Where the code is, if they ask

| They ask about | Point here |
|---|---|
| "show me a clean primitive" | `src/frontier_intel/ingestion/blog/` — client [HTTP] / parse [PURE] / pipeline |
| the containment boundary | `scripts/recent_value_chain.py` (`TechTag` = enum only) + `config/value_chain.yaml` |
| grounding | `src/frontier_intel/extraction/agent.py` |
| the score | `src/frontier_intel/registry/scoring.py` (`WEIGHTS`) |
| the judgment layer | `src/frontier_intel/delivery/materiality.py` |
| the ledger + ceiling | `src/frontier_intel/llm/{client,budget}.py` |
| the database | `src/frontier_intel/storage/README.md` (plain-language + diagrams) |
| prompts | README **Prompts** section — 9 prompts, task → constant → file |
| the honesty rules | `src/frontier_intel/delivery/render.py` docstring (F1–F5) |

## Don'ts

- **Don't** open with the architecture diagram. Open with the report — the thing that answers
  their question. Architecture is the *answer to a follow-up*.
- **Don't** apologise for the UI. The brief said keep it light; you did, deliberately, and spent
  the effort on making every number traceable instead. Say that once if it comes up.
- **Don't** hide the gaps until asked. Alerts-don't-push, small n, agreement≠correctness — you
  volunteer all three. It's your strongest credibility move.
- **Don't** demo the Exposure lane *first* even though it's the coolest — it's beyond-brief, and
  leading with it looks like you're deflecting from the graded pillars.

## If the laptop fails

Everything above is in the two PDFs plus the final report:
- `docs/deliverable/final-report.pdf` — architecture, model routing, evaluation, tokenomics, insights
- `reports/investment.pdf` / `ai_team.pdf` — the actual deliverable, with the both-judges cards visible

And the whole thing runs from a clean clone with `npm install && npm run dev` — verified from the
submission zip, no DB and no keys needed.
