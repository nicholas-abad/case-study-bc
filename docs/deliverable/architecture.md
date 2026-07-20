# Architecture: two subjects, one register, delivered to two desks

_Frontier Lab Intelligence · system design · 2026-07-20_

The brief asks for a system that tracks **people and models** at frontier AI labs, ranks
who and what matters, detects moves, and delivers to two audiences. That is two subjects
(people, models) crossed with two personas (investment, AI team). The design keeps the
two subjects on **separate tracks that never contaminate each other**, and joins them
only at the final delivery step — which is also the only place a stock ticker is ever
allowed to appear.

## The shape in one picture

```
                        ┌──────────────────────── PEOPLE TRACK ───────────────────────┐
  ingestion (free) ───▶ register (discover) ─▶ rank ─▶ enrich top-N ─┐
   OpenAlex, GitHub,                                                  │
   arXiv fallback,                                                    ├─▶ DELIVERY ─▶ investment report
   HN/HF/blogs/conf/                                                  │      │          AI-team report
   podcasts (attention)                                              │      │
                                                                      │      └── join via config/value_chain.yaml
  ingestion (free) ───▶ adoption lane ─▶ usage rank + momentum ──────┘          (family → tickers)
   OpenRouter live +
   ~3yr Wayback rebuild
```

Everything left of DELIVERY is deterministic and replayable. The two tracks are
independent pipelines with independent failure modes; the report is the first artifact
that sees both.

## Why register-first (and not idea-first)

The register — the who's-who of each lab — is the spine. We **discover** people from each
lab's research output (OpenAlex works + a thin arXiv author-list fallback for the
org-authored flagship reports OpenAlex can't see) and code (GitHub org membership), each
person carrying a disambiguated id. We **rank** them with a cheap, deterministic,
validated contributor score. We **enrich** only the top of that list with agents. We
**deliver** two persona reports plus on-demand deep-dives.

This ordering was earned, not assumed. The first architecture was **idea-first**
(citation-burst detection → LLM technique extraction). It was archived after we measured a
**~2-year latency floor** on citation bursts — fatal for a system whose entire value is
early warning. That work lives under `legacy/` at the `v1-idea-first` tag. The lesson
that survived: surface entities from evidence, then reason over them — which is exactly
what the exposure-discovery lane (below) does, but on a low-latency signal.

## The closed-world scope decision

The register is **closed-world by design**: a curated set of frontier labs (9 AI-centric
labs first; non-AI labs deferred). The system finds **new people within those labs** — it
does not attempt to discover new organizations. This is a deliberate precision choice: an
open-world "find me every lab that matters" lane has a much worse false-positive profile
and no ground truth to score against. The curated register *does* have ground truth (the
pre-registered gold set), which is what makes the eval meaningful. Open-world org
surfacing is documented as a future lane, not silently omitted.

## The two tracks in plain terms

**People track — "who matters and who is moving."** Ingestion pulls free signal
(publications, code, and five attention channels — Hacker News, HuggingFace daily papers,
lab blogs, conference talks, podcasts). Discovery turns that into a register of
identified people. A deterministic score ranks them so that budget is spent only on the
few who matter. The flagship output is **moves**: who left which lab for where, each a
staged claim that only becomes a fact through a public citation or an explicit human
decision (see `source-strategy.md` for the measured free ceiling and the PDL ROI case).

**Model-adoption track — "what is actually being used."** In parallel, the adoption lane
reconstructs real-world model usage from OpenRouter — a live pull plus a **~3-year Wayback
reconstruction** (77,942 rows across 914 model permaslugs). Rather than trust raw token
counts, it ranks: a model's **usage percentile** and its **momentum** (change in
percentile over an OR-only dated series). This answers "what is gaining or losing real
demand," not "what is being talked about."

**Where they join.** The two tracks meet only in `delivery/`. A model or research family
that is surging maps — through `config/value_chain.yaml` — to the public companies exposed
to it. A lab that a person moved to maps, through the same file, to that lab's public
proxies. The join is a lookup in one human-curated file; neither track knows about tickers
until this step.

## Containment: the LLM never emits a ticker

This is the single most important invariant in the delivery layer. **`config/value_chain.yaml`
is the only source of tickers in a *delivered* report.** No model — not the extractor, not
the moves agent — ever writes a stock symbol into a persona/investment report. (The
exposure-discovery agent is the deliberate exception that proves the rule: it *does* emit
candidate tickers, but only into human-vetted staging scorecards under `reports/exposure/`,
never into a delivered report — a human promotes survivors into the yaml, and only then can
delivery render them.) The reasons:

- **Auditability.** Every ticker in an investment report traces to a line a human wrote in
  a version-controlled file, with a mechanism and a source comment. A reviewer can diff it.
- **Hallucination containment.** An LLM confidently emitting "buy $XYZ" is the highest-cost
  failure mode in a finance context. Structurally forbidding it removes the failure mode
  rather than hoping the model behaves.
- **Separation of concerns.** The models reason about *mechanisms* ("longer reasoning chains
  drive datacenter interconnect demand"); the human-curated map turns a mechanism into a
  ticker. The machine does the part it's good at; the human owns the part with money attached.

The investment report renders each implication as "mega-cap proxies: …" plus a
"mid/large-growth exposure: …" line (the latter for BIT's actual mandate band, $2–100bn
outside the index). The AI-team report has no ticker block at all — it's adopt/investigate
guidance, by persona.

## The exposure-discovery lane: closing the map-maintenance loop

The value-chain map is powerful precisely because it's human-curated — but that means it
goes stale as an analyst's priors age, and it was mega-cap-skewed relative to BIT's
mandate. The exposure-discovery lane addresses this **without** breaking containment:

1. The pipeline's own evidence for a surging family (its burst-clustered papers, grounded
   claims, and an adoption read) is assembled into a payload — **no candidate names**.
2. A **blind agent** researches the open web against a written rubric (listed, cap
   $2–100bn with a dated source, a NAMED revenue segment cited to a filing, ≥2 independent
   sources, never from memory) and returns cited scorecards.
3. Citations are verified **client-side** — we fetch each cited URL ourselves and
   machine-check it exists, names the company, and carries the claimed quote. The model
   cannot satisfy this by inventing URLs.
4. A **human promotes** survivors into `value_chain.yaml`. The agent stages candidates to
   files; it never writes the map.
5. **Compare (extension).** Once a candidate is confirmed, a further stage answers the
   analyst's next question — "who else plays here, and why this one?" — with one grounded
   turn that maps the candidate's *listed* rivals in the exposed segment and a **cited**
   edge. Same discipline: an uncited rival is dropped and an uncited edge is blanked, so
   the "why this one" claim can never come from memory. Built and tested; the live run is a
   deliberate, budgeted step (it had not been run live at the time of writing).

A pre-registered analyst baseline (held out of the agent's context but findable) lets each
run be scored as converged / agent-only / baseline-only. In two live families ($0.17
discovery spend total) the agent **independently converged** on ALAB and COHR (the
pre-registered slate),
surfaced genuinely new in-band names (Modine $12bn, Fabrinet $17bn, Credo $37.8bn), and
correctly re-surfaced SMCI — which the human gate vetoes on an undisclosed negative
signal. That last case is the division of labor working: the machine finds, the human
decides. See `tokenomics-and-eval.md` for the cost story behind this lane — including why
the committed runs used the Gemini-grounded Plan-B path after Anthropic's server-side
web_search proved unreliable.

## Determinism where it counts

`[PURE]` modules contain no HTTP or LLM imports, enforced by a zone-contract test
(`tests/test_zones.py`). This is not stylistic: it keeps every deterministic layer —
scoring, parsing, the eval harness, the schemas — fully **replayable**. The eval can
re-run the scoring pipeline over fixed inputs and get identical output, which is what makes
"scored against a pre-registered gold set" a real claim rather than a slogan. The
non-deterministic parts (HTTP ingestion, LLM agents) are pushed to the edges and gated
behind the budget ledger.

## Scheduling and spend safety

`fi refresh` runs the free lanes on their cadences; a GitHub Actions cron calls it nightly.
The cron is **structurally unable to spend**: paid lanes (the X pull) are gated behind a
manual `--live-x` dispatch and a repo secret the scheduled path never reads. This is the
same discipline as the budget ledger — cheap/free signal runs freely and often; anything
that costs money requires an explicit human act.
