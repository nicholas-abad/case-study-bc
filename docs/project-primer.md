# Frontier Lab Intelligence — Project Primer

*A self-contained context document. If you're an AI assistant reading this with no prior
knowledge of the project, this is everything you need to answer questions about it. Written
in plain language; a glossary is at the end.*

---

## 1. What this project is

It's a take-home case study for an **AI Engineer** role at **BIT Capital**, a Berlin
technology-focused investment fund (~€3B AUM; invests in semiconductors, AI compute, cloud,
internet platforms, energy). The fund's edge is being *early* — knowing what the frontier AI
labs (OpenAI, Anthropic, Google DeepMind, Meta, xAI, Mistral, DeepSeek, Qwen, and stealth
startups) are actually doing **before it shows up in a product or a stock price**.

Those labs and their researchers broadcast enormous signal in public — papers, blogs, GitHub,
conference talks, X. Buried in that firehose are a few genuinely valuable early signals: a
capability breakthrough months before it's productized, a key researcher quietly moving to a
competitor, a shift in a lab's strategic direction, an architectural innovation with
ramifications through the semiconductor supply chain.

**The task: build a working system that tracks this.** The single most important test the
fund stated: *"did this surface something we'd genuinely want to know, and did it keep the
noise out?"* They explicitly do NOT want a vibe-coded demo — they want real, filtered
intelligence with taste and data-science rigor.

## 2. The two audiences (one engine, two tailored outputs)

The same core intelligence serves two internal teams:

- **Investment team (PMs/analysts):** *"What does this mean for our positions?"* — tickers,
  theses, competitive-map shifts, semiconductor/energy supply-chain implications. (Note: most
  labs are private, so part of the judgment is connecting lab developments to where they land
  for a *public-equity* investor.)
- **AI team (the engineers you'd join):** *"What should we adopt or investigate?"* — a new
  technique, a cheaper/better open model, a paper that changes how they'd build a pipeline.

The design requirement is one shared core with two *tailored* last-mile outputs — not two
separate systems.

## 3. How the system works (the pipeline)

Seven stages. LLMs are used ONLY where reading and judgment are genuinely needed; statistics
and plain deterministic code do everything they can do more cheaply and verifiably.

1. **LISTEN (ingestion):** pull in what labs/researchers publish. Built: arXiv papers
   (cs.LG/cs.CL/cs.AI) plus Hacker News and HuggingFace as attention signals. A clever trick:
   the *reference lists of new papers* are used as a near-real-time citation stream, avoiding
   the multi-month lag of citation indexes.
2. **DETECT (the signal-vs-noise core):** fire when a paper's citations accelerate abnormally
   fast versus other papers of the same age. This is the heart of "find the signal, keep out
   the noise."
3. **GROUP (clustering):** cluster co-cited papers into "movements" (research storylines). A
   dense tangle the graph math couldn't split was separated by an LLM.
4. **READ (extraction):** an LLM reads each bursting paper and extracts its key claims — but
   every claim must carry a **verbatim quote** from the source that our code string-matches
   against the text. No match, no claim. This is the hallucination control.
5. **MAP TO MONEY:** connect each movement to where value accrues in the tech stack, via a
   hand-written config file (`value_chain.yaml`). The LLM only picks a technique *category*;
   deterministic code does the category→tickers lookup — so the LLM can never invent a ticker.
6. **JUDGE (scoring):** score each movement 1–5 for *both* personas (investment: watch /
   thesis-relevant / actionable; AI team: ignore / investigate / adopt), with a written
   rationale.
7. **DELIVER (reports + alerts):** turn all of the above into the two tailored reports and
   alerts. **This is currently being built** (see §7).

## 4. What's actually been built, with real numbers

- **Detection + backtest:** validated. Detector config `accel-q0.95-s3.0`. Against 5
  pre-registered breakout papers (Mamba, DPO, speculative decoding, test-time compute, GRPO)
  labeled *before* the detector was written, it caught **5/5 in-window** while firing on only
  **3.4%** of ordinary papers. Leave-one-out 5/5. No-lookahead discipline throughout.
- **53 bursting papers → 27 named movements.**
- **Extraction (v2):** 376 grounded claims, **0 hallucinations**, 2 near-miss rejections.
  Claim types: contribution, novelty, result, method, resource, deployment.
- **Registry:** ~393 entities (12 seeded labs + 381 people, most discovered as authors of
  bursting papers), with provenance receipts.
- **LLM infrastructure:** all calls go through a two-phase spend **ledger** with a hard **$12
  ceiling**; total spend so far **$4.62**. Model routing: Haiku for cheap classification,
  Sonnet 5 for extraction, Opus 4.8 for the hard synthesis (splitting/naming/scoring). Backed
  by **LiteLLM** (one interface for multiple providers).

## 5. Key design decisions & why (the "taste")

- **Nothing is trusted:** labels pre-registered before the detector (git-provable, immunizes
  against overfitting); claim quotes verified before they count; tickers physically impossible
  for the LLM to emit.
- **Everything is auditable:** every insight traces score → claim → quoted span → source
  paper; every dollar → a ledger row.
- **LLMs only where judgment lives:** detection, clustering, grounding, and money-mapping are
  deterministic code; the LLM reads, names, scores.
- **A [PURE] "zone contract":** modules that must stay deterministic/replayable are forbidden
  (by a test) from importing any network or LLM library.
- **Model-per-task routing with a spend ledger** = the tokenomics story the case study asks
  for.

## 6. The honest audit (three independent reviews agreed)

The system is a rigorous, well-built **engine**, but it's aimed at a slightly different and
staler target than the case study's stated priorities:

- **Register inversion (the #1-weighted item, 20%):** the case study wants a register of labs
  and people tracked via the labs' *official channels*, kept current as people move. Our
  system instead treats *ideas* (citation bursts) as primary and the register as a byproduct.
  The register doesn't drive ingestion; it's a log of what detection found.
- **Staleness:** every result so far is from a 2023–24 historical backtest (the "s2" channel);
  no live burst has ever fired. So demonstrated insights (Mamba, DPO) are ~2 years old.
- **Contributor scoring missing:** movements are scored, but individual people/labs are not.
- **Delivery (15%) is unbuilt** (being built now).
- **Deep reason:** citation-burst detection has a structural *latency floor* (citations take
  weeks–months to accumulate), which is exactly why it leaned on a backtest. The low-latency
  signal the fund wants lives in lab blogs / X / model cards — sources not yet ingested.

What's genuinely strong and will impress: the validated backtest, the 0-hallucination grounded
extraction, the injection-proof ticker containment, the honest ledger/tokenomics, and the
intellectual-honesty throughout.

## 7. What's being built right now: the delivery layer

The two tailored reports + alerts (case study item 7, 15% weight). Phase 1 = **two persona
Markdown reports** generated from data that already exists (scored movements + grounded
claims). Key honesty rules baked in:
- **Filter, don't dump** — show only movements worth reading; call single papers "signals,"
  reserve "movement" for multi-paper clusters.
- **Tickers always with direction** — never print "NVDA" without saying whether the movement
  is bullish or bearish for it (the top movement is actually *deflationary* for chipmakers).
- **Cite the verbatim quote**, not just a paper link, so a reader can verify.
- **Stamp the data vintage** — honestly labeled as a backtest demonstration, not a live feed.

Later phases: HTML/print-to-PDF export, alerts (as a snapshot-diff), and DB persistence for a
small web UI. A designed-but-not-built **"dossier agent"** (an Opus agent with read-only tools
that deep-dives the top movements) will later enrich the reports.

## 8. Ideas explored for detecting personnel moves (and their verdicts)

The fund's flagship example is "a researcher quietly moving to a competitor." We ran four
cheap **falsify-first probes** to see if this is detectable from free/affordable data:

1. **Silence detection** (per-person activity time series → flag a drop-off): **DEAD.** Our DB
   has a median of 1 paper per author — no trajectory to watch.
2. **Model-card / technical-report contributor diffing** (diff successive same-lab report
   author lists): **VIABLE but noisy.** Works and is free, but the raw diff is dominated by
   *crediting-convention* changes (Meta credited 68 people on Llama 2, 561 on Llama 3 — not
   500 hires) and name-variant typos. Best use: keeping a live *roster* of who's at each lab
   (register maintenance), with departures as weak *leads*.
3. **Bluesky** (open API): **WEAK.** Name→account resolution is high-noise (namesakes,
   parody/mirror accounts), and coverage skews to Western academics, missing the frontier-lab
   engineers who matter.
4. **GitHub org membership:** **THIN for moves** (membership is private-by-default; Anthropic
   and Google Research expose zero public members), but a genuine *silver lining* for the
   register — ~160 confirmed, resolvable lab affiliations for free.

**Honest conclusion:** reliable, structured, engineer-inclusive mover data is **gated/paid**
(LinkedIn-type vendors: Revelio Labs, People Data Labs, Live Data Technologies; stealth-startup
discovery: Harmonic, Specter). Free public data yields noisy leads for the already-famous. This
is a real property of the information environment, and it's a strong *honest* answer for the
interview, not a failure. Related free sources worth using: OpenAlex (author IDs +
affiliation-over-time, the backbone of academic mobility research), ORCID (consented employment
history), GH Archive (public GitHub events). AI-specific prior art: MacroPolo's Global AI
Talent Tracker, Stanford HAI AI Index.

## 9. Entity resolution (a recurring hard sub-problem)

Knowing that an X handle, an arXiv author, and a GitHub account are the same person. Current
system uses exact-normalized-name only (the "Wei Wang problem" — same-name people collide).
The intended fix: use OpenAlex/Semantic Scholar disambiguated author IDs as the canonical key,
attach X/GitHub only via *confirmed* self-published cross-links, and let an LLM adjudicate
gathered evidence (never assert identity from a name).

## 10. Deliverables the case study expects

Git repo (clean, modular) · database schema + real data · architecture write-up (incl.
model-per-task choices + fallbacks) · prompts with rationale · evaluation (extraction quality,
hallucination control, scoring validation, ground-truth approach) · tokenomics (token/$ per
workflow, cost-quality tradeoffs) · final report with the 3–5 most interesting *real* insights
the system surfaced · optional video demo. Grading weights: registry 20%, signal-vs-noise 20%,
scoring 20%, delivery 15%, ingestion 10%, extraction 10%, web UI 5%.

## 11. Glossary

- **Frontier lab:** a leading AI research organization (OpenAI, Anthropic, DeepMind, etc.).
- **Burst / bursting paper:** a paper whose citations are accelerating abnormally fast for its
  age — the detection signal.
- **Movement:** a cluster of co-cited papers forming one research storyline.
- **Grounding / grounded claim:** a claim whose supporting quote is verified to appear
  verbatim in the source; ungrounded claims are rejected.
- **Materiality score:** the 1–5 score of how much a movement matters, per persona.
- **Register / registry:** the tracked set of labs and key individuals — "who and what to
  follow."
- **Entity resolution:** determining that different online identities are the same person.
- **Value chain (`value_chain.yaml`):** the hand-written map from technique category → where
  value accrues in the tech stack → illustrative public tickers.
- **The ledger (`llm_runs`):** the table recording every LLM call (model, tokens, cost) — the
  basis for budget enforcement and tokenomics.
- **Persona:** one of the two audiences (investment team, AI team).
- **Backtest / "s2" channel:** the historical (2023–24) reconstruction used to validate the
  detector; distinct from live intelligence.
- **Falsify-first probe:** a cheap ~1-hour test to check whether an idea's core assumption
  holds against real data before building it.

## 12. Tech stack

Python 3.12 / uv · SQLite (single `schema.sql`, natural-key idempotency, immutable raw layer) ·
httpx · pydantic · LiteLLM (pinned) · typer (CLI: `fi ...`) · pytest · ruff · GitHub Actions CI.
Models: Claude Haiku 4.5 / Sonnet 5 / Opus 4.8 via LiteLLM; Gemini planned as a cross-vendor
faithfulness judge. €100 API budget (LLM spend so far ~$4.62).

---

*This primer is a point-in-time snapshot. The live plan (with a worked example and an audit
tab) is in `docs/frontier-intel-plan.html`. Ask basic questions freely — this document is
meant to answer them.*
