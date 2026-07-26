# Interview study guide — start here

Prep for the **on-site case discussion** on the Frontier Lab Intelligence submission.

> This folder lives on the `docs/interview-study-guide` branch only — deliberately **not**
> on `main` and not in any submission tag or zip.

## What the interview actually is

Straight from the brief:

> *"After submission, there's an on-site case discussion with the AI team. We'll go deep on
> your **design choices, trade-offs, and what you'd build next**, so come ready to
> **discuss and extend** your work."*

So: **not** a presentation. It's (a) defend every design decision, (b) name the trade-off
behind it, (c) think on your feet about extensions. Two more lines from the brief shape
your prep:

- *"Use any AI coding tools you want. We expect you to, and **we'll ask how you worked**."*
  → have a real answer ready ([05-qa-bank.md](05-qa-bank.md), last section).
- *"The single most important question we'll ask when we open your submission is: **did this
  surface something we'd genuinely want to know, and did it keep the noise out?**"*
  → that's the whole interview in one line. Your answer is below. Lead with it.

## The answer to their most important question (~45 seconds)

> "Yes, and I can show you both halves separately.
>
> **Did it surface something you'd want to know?** Five things. The one I'd lead with:
> Qwen shipped a 2.4-trillion-parameter open-weight model. The obvious read is 'Alibaba
> news.' My system read it as a *fab-capacity* event — a training run that size pulls
> through leading-edge wafer capacity — and pointed at the mid-cap metrology and test
> names, ONTO, FORM, ACLS, rather than the mega-cap everyone already owns. Second: it
> flagged that Daya Guo, one of DeepSeek's most important researchers, appears to have
> left — with *zero* web attention on the story. It surfaced only because his contributor
> score says he matters, which is exactly the quiet-signal case you described in the brief.
>
> **Did it keep the noise out?** That's measured, not asserted. Against a hand-labelled
> answer key I froze *before* the run: **83% precision, 95% recall**. So of what it
> surfaced, 83% was genuinely material, and it missed 5% of what was. And the filtering
> is layered — an engagement gate before any LLM sees a post, then a dated + in-window +
> score-floor gate, then a per-persona judgment pass with two independent models."

## The 60-second pitch

> "It tracks the people and the models at nine frontier labs and turns their public output
> into two tailored intelligence reports — one for the investment team, one for your AI team.
>
> It's **register-first**: the foundation is a curated register of labs as first-class
> entities plus ~2,900 people inside them, entity-resolved so one person's arXiv name,
> GitHub login and X handle are one identity. From that register two tracks run — a people
> track that ranks who matters and detects who's moving, and a models track that reads what
> each lab actually shipped. They rejoin at a validation layer scored against frozen answer
> keys, then split into the two persona reports.
>
> The design principle throughout is **cheap signal ranks everyone, budget enriches the few**.
> Deterministic scoring ranks all 2,871 people for free; the LLM is a tool the deterministic
> core calls, never the spine. Total spend was $18.58 of the €100.
>
> And the one architectural decision I'd point at: **the LLM never emits a ticker.** It
> classifies a development onto a fixed enum; ticker mapping is a deterministic lookup in
> pure code. That makes stock-picking hallucination structurally impossible, not
> prompt-dependent."

## Numbers to know cold

**Signal-vs-noise (20%)**
| | |
|---|---|
| Recent lead vs frozen gold | **83% precision · 95% recall** (n=29) |
| Extraction grounding | **425 / 427 claims** kept (99.5%); 104 ungrounded dropped in the live run |
| Engagement gate | a post needs **≥ 2× its own handle's median likes** before an LLM sees it |
| Lead gate | dated **+** inside 90 days **+** score ≥ 0.5 → 363 pass, 8 shown |
| Insight score weights | engagement .35 · recency .30 · authority .20 · corroboration .15 |

**Scoring (20%)**
| | |
|---|---|
| Contributor weights | position **.37** · frequency .28 · reports .13 · github .09 · adoption .08 · corroboration .05 |
| Role-separation AUC | **0.60** (5 known leads vs 13 layer-below) |
| Robustness | 2,000 random ±50% re-weightings → top-50 overlap median **47/50**, AUC stays [0.54, 0.65] |
| Ablation | drop author-position → AUC **0.40** (it's the load-bearing signal) |
| Blind 3-vendor jury | **84%** inter-model agreement (58/69 pairs) |
| Score ↔ jury concordance | **62%**, perm-p **0.19** — *honestly not significant at this n* |
| Human ↔ jury | 66% |

**Registry (20%)**
| | |
|---|---|
| Scope | **9 labs**, **2,871 people** scored |
| Gold set | **60/60 entries human-verified**, frozen before the run (9 labs + 4 rosters + 19 held-out people + 7 ER pairs + 21 moves) |
| Cohorts | established 1,411 · dormant 1,412 · rising 43 · active-core 5 |
| Vintage coverage | 1,730 of 2,871 carry an observed latest-activity year |

**Actionable (15%)**
| | |
|---|---|
| Materiality verdicts | 278 (item × persona) judged cross-vendor; **only 7% contested** (was 25% before the prompt v2 rewrite) |
| Moves | 34 leads, **8 verified** |
| Alert classes | confirmed moves · high-signal rumors · adoption swings \|Δ\|≥0.2 · top-decile fresh insights |

**Ingestion + Extraction (10% + 10%)**
| | |
|---|---|
| Sources | **16 lanes**; ~24.6k papers · 1,217 blog posts · **824 X posts** · 5,409 talks · 2,417 episodes · 12 model cards · **~78k usage observations** (3-yr Wayback backfill) |
| Insights | **536** grounded all-time (363 inside the current 90-day window) |

**Tokenomics**
| | |
|---|---|
| Total | **$18.58 / $20** ceiling · 2,312 calls · 3.89M in / 0.59M out tokens |
| Split | delivered pipeline **~$13.35** · archived backtest ~$5.22 |
| Top workflows | moves agent $3.48 · exposure $3.07 · handle-resolution $2.81 · claim extraction $2.33 · **materiality $2.31** |
| By model | Opus $11.67 (228 calls) · Sonnet $4.57 (730) · Haiku $1.36 (574) · gpt-4o-mini **$0.085** (694) |
| Cost of a *fresh* run | **~$2.6** (free lanes $0) |

**Engineering**
| | |
|---|---|
| Tests | **503**, all deterministic (no network, no LLM) |
| DB | one SQLite file, **40 tables**, ~107 MB, gitignored |
| Web | 12 nav views; standalone (reads committed JSON — no DB, no keys) |

## Your three strongest cards

1. **The pivot.** I built the obvious thing first (detect breakout *ideas* via citation
   bursts), measured it, and killed it: citation bursts have a **~2-year latency floor** —
   on the recent window it produced **zero clusters**. So I inverted to register-first,
   which is what the brief specified. Shows measurement over attachment.
2. **Scoring is validated three ways, and I know it's imperfect.** The brief says *"an
   arbitrary weighted sum dressed up as a 'score' is a red flag."* Mine is a simple
   defensible model with an AUC, a 2,000-run robustness sweep, an ablation, and an
   independent blind cross-vendor jury — and I'll tell you unprompted that AUC 0.60 means
   coarse tiering is validated and fine ordering isn't.
3. **Hallucination is contained structurally, not by prompting.** Quote-or-drop grounding
   plus the LLM-never-emits-a-ticker boundary.

## Your three honest weaknesses (say them before they find them)

1. **Alerts compute but don't push.** The brief asks for Slack/email delivery; I built the
   alert *feed* (four classes, cited, CLI-deliverable) and left the transport as a
   documented webhook call. I'd rather explain that trade than have it found.
2. **Small samples.** Precision/recall is n=29; score↔jury concordance n=21 with p=0.19.
   Directional, not conclusive.
3. **The materiality verdicts are validated by inter-model agreement, not human ground
   truth.** Agreement ≠ correctness — two models can be wrong together. A frozen human
   verdict key is the top of my next-steps list.

## How to use this folder

| Read | When |
|---|---|
| this README | first, and again 30 min before |
| [01-brief-coverage.md](01-brief-coverage.md) | to be sure you can answer *any* "did you do X?" |
| [02-pipeline-overview.md](02-pipeline-overview.md) | the high-level story + how to draw it from memory |
| [03-pipeline-deep-dive.md](03-pipeline-deep-dive.md) | stage-by-stage detail — the long study session |
| [04-design-decisions.md](04-design-decisions.md) | **the core of the interview**: every choice → why → alternative rejected |
| [05-qa-bank.md](05-qa-bank.md) | drill Q&A, including hostile questions and "how did you work?" |
| [06-extend-and-next.md](06-extend-and-next.md) | "what would you build next" — they *will* ask |
| [07-demo-script.md](07-demo-script.md) | if a laptop is open: the click path |

**Night-before plan:** read 02 → 04 → 05 (drill out loud) → skim the cram sheet.
**Morning-of:** this README top to bottom, then 07 if you'll demo.
