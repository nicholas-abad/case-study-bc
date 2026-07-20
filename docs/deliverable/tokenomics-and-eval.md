# Tokenomics and evaluation: spend only where cheap signal runs out

_Frontier Lab Intelligence · cost discipline + how correctness is measured · 2026-07-20_

Two questions decide whether an intelligence system is trustworthy: **where does it spend
money, and how does it know it's right?** This note answers both — including one expensive
mistake and what it taught us.

## The tokenomics principle: cheap signal ranks everyone, budget enriches the few

The entire system is built so that the expensive layer (LLM agents, licensed data) only
ever touches a short list that a **free, deterministic layer** has already ranked.

- **Discovery and ranking are free and deterministic.** OpenAlex works, GitHub org
  membership, an arXiv author-list fallback, and five attention channels (HN, HuggingFace,
  blogs, conferences, podcasts) produce the register. A deterministic contributor score
  ranks it. No tokens spent to decide who matters.
- **Enrichment is gated to the top-N.** Only the highest-ranked people/movements get an
  agentic deep-dive. The budget is spent on the few, not sprayed across the many.
- **Every LLM call goes through a budget ledger.** `llm/budget.py` holds a hard ceiling
  (`CEILING_USD = 16.00`, the LLM slice of the case study's ~€100 budget) and refuses any
  call whose *projected* spend would exceed it. Every ceiling raise in the project history
  is annotated with who approved it and why.
- **The model tier is a per-task choice, not a default.** Model assignment lives in
  `config/models.yaml`, one entry per task: cheap high-volume post extraction runs on Haiku
  (`extract_post`), while the reasoning-heavy agent tasks (extraction, moves discover/verify,
  exposure discover) default to Opus where the quality matters. The point is that each task's
  tier is a deliberate, auditable line in one file — not that everything is cheap.

The result: the system ranks thousands of people and 914 models for free, and spends real
money only on bounded, cited, top-N agent work — measured in cents per lead.

## The spend post-mortem: an invisible retry burn (and the fix)

The most valuable tokenomics lesson came from a real overspend during the
exposure-discovery live runs. It is documented here in full because "we spent money and
learned nothing" is the failure a case study should never hide.

**What happened.** The exposure agent's discovery turn used Anthropic **server-side
web_search**. On several runs the tool errored on invocation ("Server tool use limit
exceeded"), and on one run a streaming request **hung** rather than failing cleanly. The
LLM client had `num_retries = 2` (via litellm/tenacity). Those retries fired on the hung
request — and because web_search is billed **server-side**, every silent retry attempt was
billed even though no usable response ever came back. The retries continued for hours. The
token ledger, which prices *tokens in the returned response*, was structurally blind to
billing that produced no response: it showed one small pending row while the real invoice
drained the org's credits and eventually disabled API access.

**The measured damage.** Reconciling the console against the ledger showed roughly a
**1.45× off-ledger multiplier** on that run — the true invoice materially exceeded what the
ledger recorded, entirely from no-response server-side billing.

**The fix, pinned in code.** Two lines in `llm/client.py`, with a test that locks the
policy so it can't silently regress:

- `NUM_RETRIES = 0` — a hung or erroring request dies once, immediately. We never retry a
  server-billed tool blind.
- `REQUEST_TIMEOUT_S = 300` — a hard per-attempt timeout so a hang dies fast and cheap
  instead of running for hours.

**The deeper lesson — and the pivot it forced.** A token ledger cannot police a cost model
where you're billed for work that yields no tokens. The lane's *default* design
(`config/models.yaml`) is cross-vendor: **Anthropic Opus + server-side web_search does
discovery** (it needs a search tool and a `submit_candidates` function tool in one loop,
which only Anthropic supports), and **Gemini does a single-turn grounded refutation** (its
grounding can't mix with function tools, so it can't run the discovery loop). When
server-side web_search proved unreliable, we added a **Plan-B `--grounded` path** and ran
the two committed families through it: a single **Gemini-grounded discovery turn** (whose
search path was reliable across every run in our ledger — the `llm_runs` ledger confirms
both committed runs billed Gemini, not Anthropic), with **client-side citation
corroboration** replacing the Gemini refutation — we fetch the cited URLs ourselves and
machine-check them, at zero marginal cost and with no server-side billing surface. The
retry hardening (`NUM_RETRIES=0` + 300s timeout) makes the default Anthropic path safe to
use again; Plan B is the cheaper route the reported runs actually took. Total discovery
spend for the two families run under Plan B: **$0.17** ($0.08 + $0.09; the failed truncated
attempt that preceded them added ~$0.03).

**Honest note on the residual gap.** The ledger still prices tokens only; Anthropic
server-side web_search and Gemini grounding fees are not in it. The spike runner prints
this caveat to stdout on every run ("the ledger prices TOKENS only … server-side
web_search and Gemini grounding fees are NOT in it") rather than presenting the ledger as
the whole truth. Known and disclosed beats precise-looking and wrong.

## Integrity under failure: the agent refused to fabricate

A side effect worth recording: on the two runs where the search tool failed mid-discovery,
the agent returned an honest `none_found` — twice — rather than inventing plausible
candidates from memory ("I cannot responsibly submit candidates I could not verify"). The
rubric's "never from memory" instruction plus the cite-or-drop resolver held under adverse
conditions. A system that fails to a **safe, honest empty result** rather than a confident
fabrication is the one you want touching investment signal.

## Evaluation: measured, not asserted

Three things are measured against fixed references, so "it works" is a number, not a claim.

**Entity resolution — F1 = 100% on the scoreable set.** ER (linking a person's arXiv name
↔ GitHub ↔ X handle while keeping same-named strangers apart) is precision-first by
design: exact normalized-name equality clustered on OpenAlex author-ids, so two distinct
"Wei Wang"s never merge. Against the pre-registered gold pairs, precision = recall = F1 =
**100% on the 3 scoreable pairs**; the remaining gold pairs are honest **unscoreables** —
they require identity data (namesake disambiguation, cross-source handles) that the free
lanes structurally can't attach, which is exactly the documented PDL ER gap, not an
accuracy failure. Blanket fuzzy matching was **rejected** because a similarity threshold
would merge the two string-identical Wei Wangs — trading the metric that matters
(precision) for recall on typos. See `source-strategy.md` for that argument in full.

**Insight scoring — a transparent, weighted, deterministic formula.** Signal-vs-noise
ranking (`registry/insight_scoring.py`) is a fixed linear blend, not a black box:

| Component | Weight | What it captures |
|---|--:|---|
| engagement | 0.35 | a post's likes vs **its own handle's** median (normalizes for follower count) |
| recency | 0.30 | half-life decay on the source event date |
| authority | 0.20 | source tier: lab system/model card (1.0) > org post (0.6) > individual (0.4) |
| corroboration | 0.15 | the same development in multiple independent sources (saturates at ~3) |

The extractor's own confidence multiplies the total (high 1.0 / med 0.85 / low 0.6), so a
weakly-supported insight can rank but never above an equally-hot well-supported one. Near-
duplicate developments are clustered (Jaccard ≥ 0.5 of summary tokens within a lab); the
highest-(engagement, authority) member represents the cluster and the rest become its
corroboration count. This deduped a run of 179 raw signals down to 170 distinct clusters.
Because it's deterministic and `[PURE]`, the ranking is fully replayable.

**Exposure discovery — scored against a pre-registered baseline.** Each family run is
graded converged / agent-only / baseline-only against an analyst slate held out of the
agent's context. This turns a subjective "did the agent find good companies?" into a
pre-committed comparison: two families produced exact convergence on ALAB and COHR plus
three new in-band names, with every candidate's citations machine-checked client-side.

## What this adds up to

The spend discipline and the eval discipline are the same discipline pointed in two
directions: **don't spend (money, or trust) on something you haven't first bounded with a
cheap, checkable signal.** Free deterministic layers rank everything and are replayable
against gold; paid agentic layers are gated, cited, and reconciled against the real
invoice — including when the real invoice caught us out.
