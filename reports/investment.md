# Investment Team Report

*What does this mean for our positions?*

_The sections below lead with the live window — dated, quote-grounded items from lab channels, people moves, and adoption shifts. The citation-burst movement analysis is preserved as a methodology appendix at the end._

## Recent developments — last 90 days

_8 shown of 363 quality-gated developments (dated, in-window, above the score floor) — selected by persona-ordered kind priority and score, with per-kind and per-lab diversity caps; every item carries its verbatim source span._

- **[release] Qwen (Alibaba)** · 2026-07-19 · score 0.84 (x_org)
  Qwen3.8 model with 2.4 trillion parameters is launching with open-weight release
  > Qwen3.8 is launching and going open-weight soon!🌐 With a massive 2.4T parameters
  — https://x.com/alibaba_qwen/status/2078759124914098291
  What to do — asked: _Is this development material to public-equity theses over 1-3 years? (1-5 → watch / thesis-relevant / actionable)_
    · openai: **thesis-relevant** (3/5) — The launch of the Qwen3.8 model with 2.4 trillion parameters could significantly increase demand for semiconductor capital equipment, as the open-weight nature may drive broader adoption and usage of advanced AI models. However, the current economic impact on specific companies in the semiconductor space is not yet clear, limiting the confidence in quantifying the financial implications.
    · sonnet: **thesis-relevant** (3/5) — A 2.4T-parameter open-weight frontier-scale model from Alibaba would meaningfully pull through inference/serving demand and reinforce hyperscaler and accelerator narratives, but the claimed value-chain link to fab-capacity equipment (ONTO/FORM/ACLS) is indirect and speculative, and the development itself is thinly sourced (single tweet-style quote, no benchmarks or deployment details confirming quality/efficiency). Given the lack of quantification and the tenuous mechanism to the specifically named capital-equipment tickers, this is a trackable open-weight release rather than a thesis-moving event.
    ✓ Both judges agree: **thesis-relevant**.
  **Investment read.** More training compute pulls through leading-edge wafer capacity; equipment and process-control makers capture it — the consensus read is the large-cap tools names, the edge is the mid-cap metrology/test/subsystem tail.
  Why this development maps here: A 2.4T-parameter open-weight model release from Alibaba signals a very large-scale training compute event. This magnitude of pretraining (likely 10^24+ FLOPs) directly pulls through leading-edge GPU/accelerator wafer capacity at foundries like TSMC. The open-weight release amplifies the signal: it removes any compute moat for Alibaba and forces competing labs and cloud infra operators to replicate or exceed the training — multiplicative demand for leading-edge silicon. This drives the binding constraint upstream to fab capacity, process node maturity, and equipment makers (EUV lithography, deposition, etch tools). The value accrues to semiconductor equipment suppliers and foundry capacity allocation, not to Qwen labs or inference optimization.
  Value accrues to **fab-capacity** (demand tailwind); the non-obvious beneficiary is **ONTO (Onto Innovation); FORM (FormFactor); ACLS (Axcelis Technologies)**. Large-cap exposure: ASML (ASML Holding), AMAT (Applied Materials), LRCX (Lam Research), KLAC (KLA Corporation). [Semiconductor capital equipment (fab tools for the buildout), confidence high]
- **[release] Qwen (Alibaba)** · 2026-06-01 · 2 sources · score 0.77 (x_org)
  Qwen releases Qwen3.7-Plus, a multimodal agent model integrating vision and language capabilities.
  > Introducing Qwen3.7-Plus — a multimodal agent model that unifies vision and language into one versatile agent foundation.
  — https://x.com/alibaba_qwen/status/2061506641120641494
  What to do — asked: _Is this development material to public-equity theses over 1-3 years? (1-5 → watch / thesis-relevant / actionable)_
    · openai: **thesis-relevant** (3/5) — The introduction of the multimodal agent model Qwen3.7-Plus could potentially enhance capabilities in AI applications, impacting demand for infrastructure capable of supporting such models, specifically in cloud services and AI computing. However, the specifics of its deployment and adoption, as well as the direct implications for revenue or cost margins for specific companies in the sector, remain unclear, suggesting that its immediate impact may not be quantifiable yet.
    · sonnet: **thesis-relevant** (3/5) — A new Qwen multimodal release adds to Alibaba's open/proprietary model lineup and could pull through some incremental cloud inference demand on Alibaba Cloud, but the quote contains no benchmark, compute, or deployment scale detail to quantify impact, and multimodal agent launches are now routine across labs. This is a sector-narrative-only data point with a plausible but unquantified transmission mechanism, similar to a capable model launch rather than a name-specific demand shift.
    ✓ Both judges agree: **thesis-relevant**.
- **[release] OpenAI** · 2026-07-10 · 2 sources · score 0.70 (x_org)
  OpenAI released GPT-5.6, positioned as a major advance for health intelligence applications.
  > GPT-5.6 is a major step forward for health intelligence.
  — https://x.com/openai/status/2075686461693898868
  What to do — asked: _Is this development material to public-equity theses over 1-3 years? (1-5 → watch / thesis-relevant / actionable)_
    · openai: **thesis-relevant** (4/5) — The release of the GPT-5.6 Luna model, which offers significantly improved performance at a drastically reduced cost, is likely to drive demand for inference-compute solutions, benefiting specific companies in this space. This strong economic mechanism coupled with the notable cost advantage supports a higher confidence in its impact on public equities, particularly those within the specified value chain.
    · sonnet: **thesis-relevant** (3/5) — A 25x cost reduction at equal-or-better quality directly lowers inference-compute costs per query, which could either compress per-token pricing/revenue for neocloud/inference providers or dramatically expand query volume—transmission is real but the net effect on named mid-cap inference infrastructure names (CRWV, NBIS, IREN, BE, MOD) is directionally ambiguous and not yet quantified in terms of volume elasticity versus price compression. Confidence is limited because this is a single vendor's efficiency claim without independent benchmark verification, deployment scale, or evidence of how it changes token demand versus token pricing for third-party infrastructure providers.
    ✓ Both judges agree: **thesis-relevant**.
  **Investment read.** Spending more compute per query (search, long chains of thought) moves the compute bill from one-off training to recurring inference — the strongest structural demand signal for inference silicon, power, and datacenter build-out.
  Why this development maps here: GPT-5.6 Luna achieves parity or better performance at a 25x cost reduction while OpenAI's "highest reasoning setting" (likely o1-style chain-of-thought) implies extended test-time compute. The efficiency gain suggests either (1) more efficient per-token inference reducing tokens needed for the same output quality, or (2) smarter allocation of test-time compute to reach the same reasoning performance with fewer tokens/steps. Both interpretations point to test_time_compute optimization: the model achieves superior reasoning outcomes at lower cost by better deploying compute at inference rather than requiring expensive extended reasoning chains. This shifts value toward serving infrastructure (higher tokens/sec per dollar, better compute utilization) and favors inference-optimized deployments over raw training-scale.
  Value accrues to **inference-compute** (demand tailwind); the non-obvious beneficiary is **CRWV (CoreWeave); NBIS (Nebius Group); IREN (IREN Limited); BE (Bloom Energy); MOD (Modine Manufacturing)**. Large-cap exposure: NVDA (NVIDIA), AVGO (Broadcom), VRT (Vertiv Holdings), TSM (TSMC (Taiwan Semiconductor)). [Test-time compute / reasoning-at-inference, confidence high]
- **[efficiency] OpenAI** · 2026-07-10 · 2 sources · score 0.70 (x_org)
  GPT-5.6 Luna model outperforms GPT-5.5 at its highest reasoning setting while being 25x cheaper.
  > GPT-5.6 Luna outperforms GPT-5.5 at its highest reasoning setting while costing 25x less.
  — https://x.com/openai/status/2075686461693898868
  What to do — asked: _Is this development material to public-equity theses over 1-3 years? (1-5 → watch / thesis-relevant / actionable)_
    · openai: **thesis-relevant** (4/5) — The release of the GPT-5.6 Luna model, which offers significantly improved performance at a drastically reduced cost, is likely to drive demand for inference-compute solutions, benefiting specific companies in this space. This strong economic mechanism coupled with the notable cost advantage supports a higher confidence in its impact on public equities, particularly those within the specified value chain.
    · sonnet: **thesis-relevant** (3/5) — A 25x cost reduction at equal-or-better quality directly lowers inference-compute costs per query, which could either compress per-token pricing/revenue for neocloud/inference providers or dramatically expand query volume—transmission is real but the net effect on named mid-cap inference infrastructure names (CRWV, NBIS, IREN, BE, MOD) is directionally ambiguous and not yet quantified in terms of volume elasticity versus price compression. Confidence is limited because this is a single vendor's efficiency claim without independent benchmark verification, deployment scale, or evidence of how it changes token demand versus token pricing for third-party infrastructure providers.
    ✓ Both judges agree: **thesis-relevant**.
  **Investment read.** Spending more compute per query (search, long chains of thought) moves the compute bill from one-off training to recurring inference — the strongest structural demand signal for inference silicon, power, and datacenter build-out.
  Why this development maps here: GPT-5.6 Luna achieves parity or better performance at a 25x cost reduction while OpenAI's "highest reasoning setting" (likely o1-style chain-of-thought) implies extended test-time compute. The efficiency gain suggests either (1) more efficient per-token inference reducing tokens needed for the same output quality, or (2) smarter allocation of test-time compute to reach the same reasoning performance with fewer tokens/steps. Both interpretations point to test_time_compute optimization: the model achieves superior reasoning outcomes at lower cost by better deploying compute at inference rather than requiring expensive extended reasoning chains. This shifts value toward serving infrastructure (higher tokens/sec per dollar, better compute utilization) and favors inference-optimized deployments over raw training-scale.
  Value accrues to **inference-compute** (demand tailwind); the non-obvious beneficiary is **CRWV (CoreWeave); NBIS (Nebius Group); IREN (IREN Limited); BE (Bloom Energy); MOD (Modine Manufacturing)**. Large-cap exposure: NVDA (NVIDIA), AVGO (Broadcom), VRT (Vertiv Holdings), TSM (TSMC (Taiwan Semiconductor)). [Test-time compute / reasoning-at-inference, confidence high]
- **[efficiency] Google DeepMind** · 2026-05-05 · score 0.51 (x_person)
  Gemma 4 Drafters provides efficiency improvements across five model checkpoint sizes.
  > all model checkpoints (E2B, E4B, 31B, 26B A4B)
  — https://x.com/maartengr/status/2051698910943408261
  What to do — asked: _Is this development material to public-equity theses over 1-3 years? (1-5 → watch / thesis-relevant / actionable)_
    · openai: **thesis-relevant** (3/5) — The release of Gemma 4 Drafters provides a significant speedup (up to 3x) for AI model processing while maintaining performance quality, which suggests potential improvements in efficiency and cost-effectiveness for companies involved in AI infrastructure and related services. However, the immediate impact on revenue or margins for specific companies is not clear, as the economic transmission mechanism to public equities is not yet quantified.
    · sonnet: **thesis-relevant** (3/5) — Speculative decoding "drafter" models reduce inference latency/cost by up to 3x with no quality loss, which could lower serving costs or increase throughput for Gemma deployments on Google Cloud/TPU infrastructure—a real mechanism affecting inference economics. However, this is an open-weight technique release without disclosed adoption scale, revenue impact, or competitive displacement of a specific silicon/cloud vendor, so it's a trackable efficiency development rather than a quantifiable thesis mover.
    ✓ Both judges agree: **thesis-relevant**.
  Lab proxies (direction unassessed): GOOGL, AVGO, TSM, AAPL
- **[capability] Google DeepMind** · 2026-07-16 · score 0.70 (blog)
  AlphaEvolve agent optimizes metagenomic sequencing data analysis algorithms for faster and cheaper outbreak detection.
  > our agent AlphaEvolve can optimize algorithms used for producing and analyzing metagenomic sequencing data, helping detect new outbreaks faster
  — https://deepmind.google/blog/our-approach-to-bioresilience
  What to do — asked: _Is this development material to public-equity theses over 1-3 years? (1-5 → watch / thesis-relevant / actionable)_
    · openai: **thesis-relevant** (3/5) — This development has the potential to enhance public health and safety applications, which could translate into increased demand for cloud services and AI infrastructure that support data-intensive health analytics. However, the direct impact on specific tech equity margins or revenues remains unquantified at this stage, leading to a lower confidence in immediate financial implications.
- **[capability] Mistral AI** · 2026-05-28 · score 0.63 (blog)
  Mistral introduced an integrated AI stack for industrial engineering with partnerships with Airbus, BMW, and ASML to optimize design, simulation, and production while maintaining data security.
  > Mistral unveiled a new AI stack for industrial engineering, partnering with Airbus, BMW, and ASML to optimize design, simulation, and production while ensuring data security.
  — https://mistral.ai/news/ai-now-summit-2026/
  What to do — asked: _Is this development material to public-equity theses over 1-3 years? (1-5 → watch / thesis-relevant / actionable)_
    · openai: **thesis-relevant** (3/5) — The collaboration between ASML and Mistral AI aims to leverage AI for optimizing semiconductor manufacturing processes, which could enhance efficiency and reduce costs for semiconductor companies using ASML's equipment. However, the specifics of the economic impact, such as quantifiable improvements in manufacturing output or cost reduction, have not been detailed, making it challenging to assess the immediate financial implications for public equities in the semiconductor sector.
    · sonnet: **thesis-relevant** (3/5) — This is an early-stage engineering collaboration where ASML uses Mistral's models to optimize part design and control loops in lithography manufacturing — a plausible mechanism for incremental yield/efficiency gains at ASML over time, but there is no quantified impact on revenue, cost, or margin, no product launch, and no indication of scale or timeline. Confidence is limited because this reads as an R&D pilot/partnership announcement rather than a deployed capability with measurable economic effect, though it does name a specific, investable company (ASML) which nudges it above a pure sector-narrative score.
    ✓ Both judges agree: **thesis-relevant**.
  Lab proxies (direction unassessed): ASML, NVDA, STLA, MSFT
- **[capability] Mistral AI** · 2026-05-28 · score 0.63 (blog)
  Mistral's agentic AI tool Vibe now handles long-horizon multi-step tasks including coding, research, and calendar management.
  > Vibe is now one agent for long-running, multi-step work. It catches up across your inbox and calendar, runs deep research, drafts deliverables, and orchestrates the recurring processes that run your day-to-day.
  — https://mistral.ai/news/ai-now-summit-2026/
  What to do — asked: _Is this development material to public-equity theses over 1-3 years? (1-5 → watch / thesis-relevant / actionable)_
    · openai: **thesis-relevant** (3/5) — The collaboration between ASML and Mistral AI aims to leverage AI for optimizing semiconductor manufacturing processes, which could enhance efficiency and reduce costs for semiconductor companies using ASML's equipment. However, the specifics of the economic impact, such as quantifiable improvements in manufacturing output or cost reduction, have not been detailed, making it challenging to assess the immediate financial implications for public equities in the semiconductor sector.
    · sonnet: **thesis-relevant** (3/5) — This is an early-stage engineering collaboration where ASML uses Mistral's models to optimize part design and control loops in lithography manufacturing — a plausible mechanism for incremental yield/efficiency gains at ASML over time, but there is no quantified impact on revenue, cost, or margin, no product launch, and no indication of scale or timeline. Confidence is limited because this reads as an R&D pilot/partnership announcement rather than a deployed capability with measurable economic effect, though it does name a specific, investable company (ASML) which nudges it above a pure sector-narrative score.
    ✓ Both judges agree: **thesis-relevant**.

## People moves

_8 verified moves (citation-gated)._

- **baptiste roziere** Meta AI / FAIR → Mistral AI · 2024-08 · contributor 0.29
  - ASML, NVDA, STLA, MSFT — _baptiste roziere → Mistral AI_
  - source: https://vercel.hyper.ai/en/stories/4fd7af88858f657bce30ee29ae79fd16
- **christopher choquette-choo** Google DeepMind → OpenAI · 2025-08
  - MSFT, NVDA, AMZN, ORCL, AMD, AVGO — _christopher choquette-choo → OpenAI_
  - source: https://christopherchoquette.com
- **jaehoon lee** Google DeepMind → Anthropic · 2025-01
  - AMZN, GOOGL, MSFT, NVDA, AVGO, SPCX — _jaehoon lee → Anthropic_
  - source: https://github.com/jaehlee
- **katherine lee** Google DeepMind → OpenAI · 2025 · contributor 0.03
  - MSFT, NVDA, AMZN, ORCL, AMD, AVGO — _katherine lee → OpenAI_
  - source: https://katelee168.github.io/
- **matthew jagielski** Google DeepMind → Anthropic · 2025-09
  - AMZN, GOOGL, MSFT, NVDA, AVGO, SPCX — _matthew jagielski → Anthropic_
  - source: https://jagielski.github.io/
- **milad nasr** Google DeepMind → OpenAI · 2025-07
  - MSFT, NVDA, AMZN, ORCL, AMD, AVGO — _milad nasr → OpenAI_
  - source: https://arxiv.org/abs/2510.09023
- **milad nasr** OpenAI → Anthropic · 2026-02
  - AMZN, GOOGL, MSFT, NVDA, AVGO, SPCX — _milad nasr → Anthropic_
  - source: https://scholar.google.com/citations?user=k6-nvDAAAAAJ&hl=en
- **jeff clune** Google DeepMind → recursive · 2026-01
  - _jeff clune → recursive (private/unknown destination — watch)_
  - source: https://jeffclune.com/why-work-on-self-improving-ai-given-the-risks.html

### ⚠️ Unconfirmed signals (rumor tier)

_5 of 26 unverified leads shown (top 5 of 26 — full watch-list in the dashboard), ranked by MATERIALITY (the subject's contributor score blended with crowd-attention) — so a top-contributor's departure surfaces even with no web buzz, not just the loudest name. These become moves only after the citation gate confirms a primary source — act as WATCH items, not facts._

- **daya guo** DeepSeek → departed · 2026-03-21 · contributor 0.43
  - _daya guo → departed (private/unknown destination — watch)_
  - source: https://www.reddit.com/r/LocalLLaMA/comments/1rzu7rc/deepseek_core_researcher_daya_guo_rumored_to_have/
- **jared kaplan** Anthropic → departed · 2020-03-26 · contributor 0.41
  - _jared kaplan → departed (private/unknown destination — watch)_
  - source: https://www.linkedin.com/in/jared-kaplan-683412
  - ⚠ **NEEDS MANUAL REVIEW** — LinkedIn source — we can't verify it (no scraping) and it's namesake-prone; confirm the person and the move by hand before trusting.
- **ilya sutskever** → new_venture · 2024-06-19 · attention 11 · contributor 0.36
  - also reported → OpenAI, ssi (unconfirmed)
  - _ilya sutskever → new_venture (private/unknown destination — watch)_
  - source: https://news.ycombinator.com/item?id=40730198
- **devendra singh chaplot** → xAI · Sat, 14 Ma · 2 sources · contributor 0.31
  - SPCX, NVDA, TSLA, DELL, SMCI — _devendra singh chaplot → xAI_
  - source: https://news.google.com/rss/articles/CBMisgFBVV95cUxQcW1tb0sxNzBRbHB3Y1A2Z0ZEWkRCLXdONmFDY0p4TlNNR3UzNi1zXy1QUVF2bmY2VkFZWUMtTW5CZjFIYWJrZjI2R1otUlJEQXd5QXUzc1l1enI3a1RFWEt0eFlFOGVyYy12UDl0Z0ZCcmhxX3JfckhzbU44UXlkSTM0cW9FZUhNaUZ0ZDlYWlJNZUhqR1RCMHZPaWI3MnN0QXpIbFZJZjcwT3l1VWtJODVn0gG6AUFVX3lxTE1SZ3AyOXNRbG16Q1o4bmRYWDkzZmtDa1ZrU0c2cDE5aW1qUjJMVUJmWEpNTkU3cWhMclVLbVpwX2t4cnd4dWM4X0U4QWZhek5UY2VQNk9uZHJKSXJiOFhtSk9tMkJMdFoxMkxCejVaRWxGNm5UU1lCemplNU9KdnZ0dVBqRnZxTEZSMVNZbVMzMDRDY2NKWUxlc2N2RU1vM08xemprNmNFbl9FZjg3V2x3d3g1RWttZ0JuZw?oc=5
- **demis hassabis** → Anthropic · Fri, 19 Ju · contributor 0.30
  - also reported → Google DeepMind (unconfirmed)
  - AMZN, GOOGL, MSFT, NVDA, AVGO, SPCX — _demis hassabis → Anthropic_
  - source: https://news.google.com/rss/articles/CBMitAFBVV95cUxPeVp0TFo1UlZJZXB5TkxJRGt4azJMM0lwTVA2OW4tdlU2N0pXRGRGOUhoLUxETURIRkx4cTREVU9KN3NMN3g4dVhHbl9odWZYTUx0YjlBdG9VcFNFeTRwMUt4R0ZWeVpPVEZZQzVFNGI1ZG9UY0tLUlF2S3pjcXNNQ2J2alRTME1uQWdJTE04bWJqcTdLSzhabUtadVpQek1RYXdlS01GUmZGMGZ6VExLNDFVdXM?oc=5

## Adoption movers

_Real-world usage rank moves (OpenRouter + HuggingFace), as of `2026-07-21` — a separate vintage from the movements above. 145 of 370 tracked models moved past the noise floor._

_Direction = usage trend; tickers are the lab's public proxies._

- **qwen3next80ba3binstruct** (Qwen (Alibaba)) — ▲ rising · usage pct 0.90 · Δ +0.55
  - BABA, 0981.HK, NVDA — _Qwen (Alibaba) inference usage rising — demand tailwind for its compute/proxy exposure_
- **devstralsmall** (Mistral AI) — ▼ falling · usage pct 0.36 · Δ -0.34
  - ASML, NVDA, STLA, MSFT — _Mistral AI inference usage falling — watch for demand softening_
- **mistralsmall** (Mistral AI) — ▲ rising · usage pct 0.87 · Δ +0.32
  - ASML, NVDA, STLA, MSFT — _Mistral AI inference usage rising — demand tailwind for its compute/proxy exposure_
- **gpt52pro** (OpenAI) — ▼ falling · usage pct 0.51 · Δ -0.28
  - MSFT, NVDA, AMZN, ORCL, AMD, AVGO — _OpenAI inference usage falling — watch for demand softening_
- **gemma34bit** (Google DeepMind) — ▲ rising · usage pct 0.80 · Δ +0.27
  - GOOGL, AVGO, TSM, AAPL — _Google DeepMind inference usage rising — demand tailwind for its compute/proxy exposure_
- **devstral** (Mistral AI) — ▼ falling · usage pct 0.75 · Δ -0.23
  - ASML, NVDA, STLA, MSFT — _Mistral AI inference usage falling — watch for demand softening_
- **qwen3vl32binstruct** (Qwen (Alibaba)) — ▲ rising · usage pct 0.85 · Δ +0.21
  - BABA, 0981.HK, NVDA — _Qwen (Alibaba) inference usage rising — demand tailwind for its compute/proxy exposure_
- **gpt51codexmax** (OpenAI) — ▼ falling · usage pct 0.65 · Δ -0.20
  - MSFT, NVDA, AMZN, ORCL, AMD, AVGO — _OpenAI inference usage falling — watch for demand softening_
- **llama323binstruct** (Meta AI / FAIR) — ▼ falling · usage pct 0.69 · Δ -0.20
  - META, NVDA, AMD, AVGO, CRWV, CEG — _Meta AI / FAIR inference usage falling — watch for demand softening_
- **qwen25coder32binstruct** (Qwen (Alibaba)) — ▼ falling · usage pct 0.52 · Δ -0.20
  - BABA, 0981.HK, NVDA — _Qwen (Alibaba) inference usage falling — watch for demand softening_
- **deepseekr1distillllama70b** (DeepSeek) — ▼ falling · usage pct 0.57 · Δ -0.18
  - NVDA, 0981.HK — _DeepSeek inference usage falling — watch for demand softening_
- **qwen3vl235ba22bthinking** (Qwen (Alibaba)) — ▼ falling · usage pct 0.67 · Δ -0.18
  - BABA, 0981.HK, NVDA — _Qwen (Alibaba) inference usage falling — watch for demand softening_
- **codestral** (Mistral AI) — ▼ falling · usage pct 0.67 · Δ -0.18
  - ASML, NVDA, STLA, MSFT — _Mistral AI inference usage falling — watch for demand softening_
- **gpt5chat** (OpenAI) — ▼ falling · usage pct 0.72 · Δ -0.18
  - MSFT, NVDA, AMZN, ORCL, AMD, AVGO — _OpenAI inference usage falling — watch for demand softening_
- **qwen3next80ba3bthinking** (Qwen (Alibaba)) — ▼ falling · usage pct 0.65 · Δ -0.18
  - BABA, 0981.HK, NVDA — _Qwen (Alibaba) inference usage falling — watch for demand softening_
- **grok4** (xAI) — ▼ falling · usage pct 0.70 · Δ -0.17
  - SPCX, NVDA, TSLA, DELL, SMCI — _xAI inference usage falling — watch for demand softening_
- **mistralembed** (Mistral AI) — ▲ rising · usage pct 0.85 · Δ +0.17
  - ASML, NVDA, STLA, MSFT — _Mistral AI inference usage rising — demand tailwind for its compute/proxy exposure_
- **claude35sonnet** (Anthropic) — ▼ falling · usage pct 0.69 · Δ -0.17
  - AMZN, GOOGL, MSFT, NVDA, AVGO, SPCX — _Anthropic inference usage falling — watch for demand softening_
- **mixtral-8x7b-instruct** (Mistral AI) — ▼ falling · usage pct 0.59 · Δ -0.17
  - ASML, NVDA, STLA, MSFT — _Mistral AI inference usage falling — watch for demand softening_
- **gpt51codex** (OpenAI) — ▼ falling · usage pct 0.70 · Δ -0.17
  - MSFT, NVDA, AMZN, ORCL, AMD, AVGO — _OpenAI inference usage falling — watch for demand softening_
- **mistralsmallcreative** (Mistral AI) — ▼ falling · usage pct 0.67 · Δ -0.17
  - ASML, NVDA, STLA, MSFT — _Mistral AI inference usage falling — watch for demand softening_
- **gpt52codex** (OpenAI) — ▼ falling · usage pct 0.71 · Δ -0.16
  - MSFT, NVDA, AMZN, ORCL, AMD, AVGO — _OpenAI inference usage falling — watch for demand softening_
- **llama38binstruct** (Meta AI / FAIR) — ▼ falling · usage pct 0.62 · Δ -0.16
  - META, NVDA, AMD, AVGO, CRWV, CEG — _Meta AI / FAIR inference usage falling — watch for demand softening_
- **llama3211bvisioninstruct** (Meta AI / FAIR) — ▼ falling · usage pct 0.65 · Δ -0.16
  - META, NVDA, AMD, AVGO, CRWV, CEG — _Meta AI / FAIR inference usage falling — watch for demand softening_
- **gemini20flashthinkingexp** (Google DeepMind) — ▼ falling · usage pct 0.66 · Δ -0.15
  - GOOGL, AVGO, TSM, AAPL — _Google DeepMind inference usage falling — watch for demand softening_
- **claude37sonnet** (Anthropic) — ▼ falling · usage pct 0.66 · Δ -0.15
  - AMZN, GOOGL, MSFT, NVDA, AVGO, SPCX — _Anthropic inference usage falling — watch for demand softening_
- **grok3mini** (xAI) — ▼ falling · usage pct 0.74 · Δ -0.15
  - SPCX, NVDA, TSLA, DELL, SMCI — _xAI inference usage falling — watch for demand softening_
- **gemini20flashlitepreview** (Google DeepMind) — ▼ falling · usage pct 0.66 · Δ -0.15
  - GOOGL, AVGO, TSM, AAPL — _Google DeepMind inference usage falling — watch for demand softening_
- **gemini25proexp** (Google DeepMind) — ▼ falling · usage pct 0.76 · Δ -0.15
  - GOOGL, AVGO, TSM, AAPL — _Google DeepMind inference usage falling — watch for demand softening_
- **gemini25flashlitepreview** (Google DeepMind) — ▼ falling · usage pct 0.66 · Δ -0.15
  - GOOGL, AVGO, TSM, AAPL — _Google DeepMind inference usage falling — watch for demand softening_
- **o3pro** (OpenAI) — ▲ rising · usage pct 0.43 · Δ +0.14
  - MSFT, NVDA, AMZN, ORCL, AMD, AVGO — _OpenAI inference usage rising — demand tailwind for its compute/proxy exposure_
- **llama370binstruct** (Meta AI / FAIR) — ▼ falling · usage pct 0.53 · Δ -0.14
  - META, NVDA, AMD, AVGO, CRWV, CEG — _Meta AI / FAIR inference usage falling — watch for demand softening_
- **ministral3b** (Mistral AI) — ▼ falling · usage pct 0.73 · Δ -0.14
  - ASML, NVDA, STLA, MSFT — _Mistral AI inference usage falling — watch for demand softening_
- **deepseekv32speciale** (DeepSeek) — ▼ falling · usage pct 0.64 · Δ -0.14
  - NVDA, 0981.HK — _DeepSeek inference usage falling — watch for demand softening_
- **tongyideepresearch30ba3b** (Qwen (Alibaba)) — ▼ falling · usage pct 0.64 · Δ -0.14
  - BABA, 0981.HK, NVDA — _Qwen (Alibaba) inference usage falling — watch for demand softening_
- **gpt4turbo** (OpenAI) — ▼ falling · usage pct 0.54 · Δ -0.14
  - MSFT, NVDA, AMZN, ORCL, AMD, AVGO — _OpenAI inference usage falling — watch for demand softening_
- **o4mini** (OpenAI) — ▲ rising · usage pct 0.87 · Δ +0.14
  - MSFT, NVDA, AMZN, ORCL, AMD, AVGO — _OpenAI inference usage rising — demand tailwind for its compute/proxy exposure_
- **gemini25flashpreview** (Google DeepMind) — ▼ falling · usage pct 0.63 · Δ -0.14
  - GOOGL, AVGO, TSM, AAPL — _Google DeepMind inference usage falling — watch for demand softening_
- **gemma29bit** (Google DeepMind) — ▼ falling · usage pct 0.62 · Δ -0.14
  - GOOGL, AVGO, TSM, AAPL — _Google DeepMind inference usage falling — watch for demand softening_
- **deepseekr1distillqwen32b** (DeepSeek) — ▼ falling · usage pct 0.51 · Δ -0.14
  - NVDA, 0981.HK — _DeepSeek inference usage falling — watch for demand softening_
- **mistraltiny** (Mistral AI) — ▼ falling · usage pct 0.63 · Δ -0.14
  - ASML, NVDA, STLA, MSFT — _Mistral AI inference usage falling — watch for demand softening_
- **chatgpt4olatest** (OpenAI) — ▼ falling · usage pct 0.62 · Δ -0.13
  - MSFT, NVDA, AMZN, ORCL, AMD, AVGO — _OpenAI inference usage falling — watch for demand softening_
- **qwen25vl32binstruct** (Qwen (Alibaba)) — ▼ falling · usage pct 0.62 · Δ -0.13
  - BABA, 0981.HK, NVDA — _Qwen (Alibaba) inference usage falling — watch for demand softening_
- **gemini25flashpreview09** (Google DeepMind) — ▼ falling · usage pct 0.81 · Δ -0.13
  - GOOGL, AVGO, TSM, AAPL — _Google DeepMind inference usage falling — watch for demand softening_
- **grok3** (xAI) — ▼ falling · usage pct 0.61 · Δ -0.13
  - SPCX, NVDA, TSLA, DELL, SMCI — _xAI inference usage falling — watch for demand softening_
- **gemini20flashlite001** (Google DeepMind) — ▼ falling · usage pct 0.82 · Δ -0.13
  - GOOGL, AVGO, TSM, AAPL — _Google DeepMind inference usage falling — watch for demand softening_
- **gemini20flashexp** (Google DeepMind) — ▼ falling · usage pct 0.62 · Δ -0.13
  - GOOGL, AVGO, TSM, AAPL — _Google DeepMind inference usage falling — watch for demand softening_
- **geminiflash15** (Google DeepMind) — ▼ falling · usage pct 0.61 · Δ -0.12
  - GOOGL, AVGO, TSM, AAPL — _Google DeepMind inference usage falling — watch for demand softening_
- **o1pro** (OpenAI) — ▲ rising · usage pct 0.34 · Δ +0.12
  - MSFT, NVDA, AMZN, ORCL, AMD, AVGO — _OpenAI inference usage rising — demand tailwind for its compute/proxy exposure_
- **gpt52chat** (OpenAI) — ▼ falling · usage pct 0.76 · Δ -0.12
  - MSFT, NVDA, AMZN, ORCL, AMD, AVGO — _OpenAI inference usage falling — watch for demand softening_
- **mistralsaba** (Mistral AI) — ▲ rising · usage pct 0.50 · Δ +0.12
  - ASML, NVDA, STLA, MSFT — _Mistral AI inference usage rising — demand tailwind for its compute/proxy exposure_
- **qwen2vl72binstruct** (Qwen (Alibaba)) — ▼ falling · usage pct 0.60 · Δ -0.12
  - BABA, 0981.HK, NVDA — _Qwen (Alibaba) inference usage falling — watch for demand softening_
- **qwen330ba3bthinking** (Qwen (Alibaba)) — ▼ falling · usage pct 0.72 · Δ -0.12
  - BABA, 0981.HK, NVDA — _Qwen (Alibaba) inference usage falling — watch for demand softening_
- **qwq32b** (Qwen (Alibaba)) — ▼ falling · usage pct 0.60 · Δ -0.12
  - BABA, 0981.HK, NVDA — _Qwen (Alibaba) inference usage falling — watch for demand softening_
- **qwen314b** (Qwen (Alibaba)) — ▼ falling · usage pct 0.74 · Δ -0.12
  - BABA, 0981.HK, NVDA — _Qwen (Alibaba) inference usage falling — watch for demand softening_
- **gemini3proimagepreview** (Google DeepMind) — ▼ falling · usage pct 0.72 · Δ -0.12
  - GOOGL, AVGO, TSM, AAPL — _Google DeepMind inference usage falling — watch for demand softening_
- **claude45opus** (Anthropic) — ▼ falling · usage pct 0.88 · Δ -0.12
  - AMZN, GOOGL, MSFT, NVDA, AVGO, SPCX — _Anthropic inference usage falling — watch for demand softening_
- **mistral-7b-instruct** (Mistral AI) — ▼ falling · usage pct 0.73 · Δ -0.12
  - ASML, NVDA, STLA, MSFT — _Mistral AI inference usage falling — watch for demand softening_
- **gpt41106preview** (OpenAI) — ▼ falling · usage pct 0.50 · Δ -0.11
  - MSFT, NVDA, AMZN, ORCL, AMD, AVGO — _OpenAI inference usage falling — watch for demand softening_
- **qwenturbo** (Qwen (Alibaba)) — ▼ falling · usage pct 0.59 · Δ -0.11
  - BABA, 0981.HK, NVDA — _Qwen (Alibaba) inference usage falling — watch for demand softening_
- **o4minihigh** (OpenAI) — ▼ falling · usage pct 0.58 · Δ -0.11
  - MSFT, NVDA, AMZN, ORCL, AMD, AVGO — _OpenAI inference usage falling — watch for demand softening_
- **claude3opus** (Anthropic) — ▼ falling · usage pct 0.49 · Δ -0.11
  - AMZN, GOOGL, MSFT, NVDA, AVGO, SPCX — _Anthropic inference usage falling — watch for demand softening_
- **pixtral12b** (Mistral AI) — ▼ falling · usage pct 0.49 · Δ -0.11
  - ASML, NVDA, STLA, MSFT — _Mistral AI inference usage falling — watch for demand softening_
- **gemini25flashimagepreview** (Google DeepMind) — ▼ falling · usage pct 0.57 · Δ -0.11
  - GOOGL, AVGO, TSM, AAPL — _Google DeepMind inference usage falling — watch for demand softening_
- **deepseekproverv2** (DeepSeek) — ▼ falling · usage pct 0.57 · Δ -0.11
  - NVDA, 0981.HK — _DeepSeek inference usage falling — watch for demand softening_
- **grok3minibeta** (xAI) — ▼ falling · usage pct 0.57 · Δ -0.11
  - SPCX, NVDA, TSLA, DELL, SMCI — _xAI inference usage falling — watch for demand softening_
- **llama31405binstruct** (Meta AI / FAIR) — ▼ falling · usage pct 0.59 · Δ -0.11
  - META, NVDA, AMD, AVGO, CRWV, CEG — _Meta AI / FAIR inference usage falling — watch for demand softening_
- **qwen34b** (Qwen (Alibaba)) — ▼ falling · usage pct 0.50 · Δ -0.11
  - BABA, 0981.HK, NVDA — _Qwen (Alibaba) inference usage falling — watch for demand softening_
- **llama3290bvisioninstruct** (Meta AI / FAIR) — ▼ falling · usage pct 0.55 · Δ -0.11
  - META, NVDA, AMD, AVGO, CRWV, CEG — _Meta AI / FAIR inference usage falling — watch for demand softening_
- **llamaguard38b** (Meta AI / FAIR) — ▼ falling · usage pct 0.52 · Δ -0.11
  - META, NVDA, AMD, AVGO, CRWV, CEG — _Meta AI / FAIR inference usage falling — watch for demand softening_
- **qwen2vl7binstruct** (Qwen (Alibaba)) — ▼ falling · usage pct 0.52 · Δ -0.11
  - BABA, 0981.HK, NVDA — _Qwen (Alibaba) inference usage falling — watch for demand softening_
- **deepseekr10528qwen38b** (DeepSeek) — ▼ falling · usage pct 0.57 · Δ -0.11
  - NVDA, 0981.HK — _DeepSeek inference usage falling — watch for demand softening_
- **grok3beta** (xAI) — ▼ falling · usage pct 0.52 · Δ -0.11
  - SPCX, NVDA, TSLA, DELL, SMCI — _xAI inference usage falling — watch for demand softening_
- **gemini25flashlitepreview09** (Google DeepMind) — ▼ falling · usage pct 0.84 · Δ -0.11
  - GOOGL, AVGO, TSM, AAPL — _Google DeepMind inference usage falling — watch for demand softening_
- **deepseekr1zero** (DeepSeek) — ▼ falling · usage pct 0.49 · Δ -0.11
  - NVDA, 0981.HK — _DeepSeek inference usage falling — watch for demand softening_
- **qwenvlmax** (Qwen (Alibaba)) — ▼ falling · usage pct 0.49 · Δ -0.11
  - BABA, 0981.HK, NVDA — _Qwen (Alibaba) inference usage falling — watch for demand softening_
- **mistralmedium31** (Mistral AI) — ▼ falling · usage pct 0.74 · Δ -0.11
  - ASML, NVDA, STLA, MSFT — _Mistral AI inference usage falling — watch for demand softening_
- **qwen330ba3b** (Qwen (Alibaba)) — ▼ falling · usage pct 0.77 · Δ -0.11
  - BABA, 0981.HK, NVDA — _Qwen (Alibaba) inference usage falling — watch for demand softening_
- **claude41opus** (Anthropic) — ▼ falling · usage pct 0.64 · Δ -0.11
  - AMZN, GOOGL, MSFT, NVDA, AVGO, SPCX — _Anthropic inference usage falling — watch for demand softening_
- **qwenmax** (Qwen (Alibaba)) — ▼ falling · usage pct 0.48 · Δ -0.11
  - BABA, 0981.HK, NVDA — _Qwen (Alibaba) inference usage falling — watch for demand softening_
- **gpt35turboinstruct** (OpenAI) — ▲ rising · usage pct 0.44 · Δ +0.11
  - MSFT, NVDA, AMZN, ORCL, AMD, AVGO — _OpenAI inference usage rising — demand tailwind for its compute/proxy exposure_
- **o3minihigh** (OpenAI) — ▼ falling · usage pct 0.49 · Δ -0.11
  - MSFT, NVDA, AMZN, ORCL, AMD, AVGO — _OpenAI inference usage falling — watch for demand softening_
- **gemini25propreview** (Google DeepMind) — ▼ falling · usage pct 0.49 · Δ -0.10
  - GOOGL, AVGO, TSM, AAPL — _Google DeepMind inference usage falling — watch for demand softening_
- **geminiexp** (Google DeepMind) — ▼ falling · usage pct 0.48 · Δ -0.10
  - GOOGL, AVGO, TSM, AAPL — _Google DeepMind inference usage falling — watch for demand softening_
- **qwen25coder7binstruct** (Qwen (Alibaba)) — ▼ falling · usage pct 0.47 · Δ -0.10
  - BABA, 0981.HK, NVDA — _Qwen (Alibaba) inference usage falling — watch for demand softening_
- **claude35haiku** (Anthropic) — ▼ falling · usage pct 0.79 · Δ -0.10
  - AMZN, GOOGL, MSFT, NVDA, AVGO, SPCX — _Anthropic inference usage falling — watch for demand softening_
- **mistralmedium3** (Mistral AI) — ▼ falling · usage pct 0.68 · Δ -0.10
  - ASML, NVDA, STLA, MSFT — _Mistral AI inference usage falling — watch for demand softening_
- **geminipro15** (Google DeepMind) — ▼ falling · usage pct 0.47 · Δ -0.10
  - GOOGL, AVGO, TSM, AAPL — _Google DeepMind inference usage falling — watch for demand softening_
- **geminiflash158b** (Google DeepMind) — ▼ falling · usage pct 0.47 · Δ -0.09
  - GOOGL, AVGO, TSM, AAPL — _Google DeepMind inference usage falling — watch for demand softening_
- **gptoss20b** (OpenAI) — ▼ falling · usage pct 0.86 · Δ -0.09
  - MSFT, NVDA, AMZN, ORCL, AMD, AVGO — _OpenAI inference usage falling — watch for demand softening_
- **grok4fast** (xAI) — ▼ falling · usage pct 0.88 · Δ -0.09
  - SPCX, NVDA, TSLA, DELL, SMCI — _xAI inference usage falling — watch for demand softening_
- **qwen3vl8bthinking** (Qwen (Alibaba)) — ▼ falling · usage pct 0.58 · Δ -0.09
  - BABA, 0981.HK, NVDA — _Qwen (Alibaba) inference usage falling — watch for demand softening_
- **qwenplus** (Qwen (Alibaba)) — ▲ rising · usage pct 0.72 · Δ +0.09
  - BABA, 0981.HK, NVDA — _Qwen (Alibaba) inference usage rising — demand tailwind for its compute/proxy exposure_
- **gpt5pro** (OpenAI) — ▼ falling · usage pct 0.46 · Δ -0.09
  - MSFT, NVDA, AMZN, ORCL, AMD, AVGO — _OpenAI inference usage falling — watch for demand softening_
- **gemini20proexp** (Google DeepMind) — ▼ falling · usage pct 0.46 · Δ -0.09
  - GOOGL, AVGO, TSM, AAPL — _Google DeepMind inference usage falling — watch for demand softening_
- **geminipro** (Google DeepMind) — ▼ falling · usage pct 0.46 · Δ -0.09
  - GOOGL, AVGO, TSM, AAPL — _Google DeepMind inference usage falling — watch for demand softening_
- **qwen3vl235ba22binstruct** (Qwen (Alibaba)) — ▼ falling · usage pct 0.85 · Δ -0.08
  - BABA, 0981.HK, NVDA — _Qwen (Alibaba) inference usage falling — watch for demand softening_
- **deepseekr1distillqwen14b** (DeepSeek) — ▼ falling · usage pct 0.45 · Δ -0.08
  - NVDA, 0981.HK — _DeepSeek inference usage falling — watch for demand softening_
- **codexmini** (OpenAI) — ▼ falling · usage pct 0.45 · Δ -0.08
  - MSFT, NVDA, AMZN, ORCL, AMD, AVGO — _OpenAI inference usage falling — watch for demand softening_
- **geminiflash8b15exp** (Google DeepMind) — ▼ falling · usage pct 0.44 · Δ -0.08
  - GOOGL, AVGO, TSM, AAPL — _Google DeepMind inference usage falling — watch for demand softening_
- **mistralsmall3124binstruct** (Mistral AI) — ▼ falling · usage pct 0.65 · Δ -0.08
  - ASML, NVDA, STLA, MSFT — _Mistral AI inference usage falling — watch for demand softening_
- **gemini20flash001** (Google DeepMind) — ▼ falling · usage pct 0.90 · Δ -0.08
  - GOOGL, AVGO, TSM, AAPL — _Google DeepMind inference usage falling — watch for demand softening_
- **gptosssafeguard20b** (OpenAI) — ▼ falling · usage pct 0.81 · Δ -0.08
  - MSFT, NVDA, AMZN, ORCL, AMD, AVGO — _OpenAI inference usage falling — watch for demand softening_
- **gemini3propreview** (Google DeepMind) — ▼ falling · usage pct 0.91 · Δ -0.08
  - GOOGL, AVGO, TSM, AAPL — _Google DeepMind inference usage falling — watch for demand softening_
- **o3mini** (OpenAI) — ▲ rising · usage pct 0.79 · Δ +0.08
  - MSFT, NVDA, AMZN, ORCL, AMD, AVGO — _OpenAI inference usage rising — demand tailwind for its compute/proxy exposure_
- **mistralsmall24binstruct** (Mistral AI) — ▼ falling · usage pct 0.83 · Δ -0.08
  - ASML, NVDA, STLA, MSFT — _Mistral AI inference usage falling — watch for demand softening_
- **gpt5codex** (OpenAI) — ▼ falling · usage pct 0.71 · Δ -0.07
  - MSFT, NVDA, AMZN, ORCL, AMD, AVGO — _OpenAI inference usage falling — watch for demand softening_
- **qwen2532binstruct** (Qwen (Alibaba)) — ▼ falling · usage pct 0.44 · Δ -0.07
  - BABA, 0981.HK, NVDA — _Qwen (Alibaba) inference usage falling — watch for demand softening_
- **gemma3ne2bit** (Google DeepMind) — ▼ falling · usage pct 0.43 · Δ -0.07
  - GOOGL, AVGO, TSM, AAPL — _Google DeepMind inference usage falling — watch for demand softening_
- **codestralembed** (Mistral AI) — ▲ rising · usage pct 0.73 · Δ +0.07
  - ASML, NVDA, STLA, MSFT — _Mistral AI inference usage rising — demand tailwind for its compute/proxy exposure_
- **claude3sonnet** (Anthropic) — ▼ falling · usage pct 0.42 · Δ -0.07
  - AMZN, GOOGL, MSFT, NVDA, AVGO, SPCX — _Anthropic inference usage falling — watch for demand softening_
- **qvq72bpreview** (Qwen (Alibaba)) — ▼ falling · usage pct 0.43 · Δ -0.07
  - BABA, 0981.HK, NVDA — _Qwen (Alibaba) inference usage falling — watch for demand softening_
- **mistral7binstructv02** (Mistral AI) — ▼ falling · usage pct 0.44 · Δ -0.07
  - ASML, NVDA, STLA, MSFT — _Mistral AI inference usage falling — watch for demand softening_
- **grok2** (xAI) — ▼ falling · usage pct 0.42 · Δ -0.07
  - SPCX, NVDA, TSLA, DELL, SMCI — _xAI inference usage falling — watch for demand softening_
- **grok41fast** (xAI) — ▼ falling · usage pct 0.92 · Δ -0.07
  - SPCX, NVDA, TSLA, DELL, SMCI — _xAI inference usage falling — watch for demand softening_
- **qwenvlplus** (Qwen (Alibaba)) — ▼ falling · usage pct 0.41 · Δ -0.07
  - BABA, 0981.HK, NVDA — _Qwen (Alibaba) inference usage falling — watch for demand softening_
- **deepseek-r1** (DeepSeek) — ▼ falling · usage pct 0.92 · Δ -0.07
  - NVDA, 0981.HK — _DeepSeek inference usage falling — watch for demand softening_
- **gemma-2-27b-it** (Google DeepMind) — ▲ rising · usage pct 0.34 · Δ +0.07
  - GOOGL, AVGO, TSM, AAPL — _Google DeepMind inference usage rising — demand tailwind for its compute/proxy exposure_
- **claude4sonnet** (Anthropic) — ▼ falling · usage pct 0.89 · Δ -0.07
  - AMZN, GOOGL, MSFT, NVDA, AVGO, SPCX — _Anthropic inference usage falling — watch for demand softening_
- **gpt4turbopreview** (OpenAI) — ▼ falling · usage pct 0.40 · Δ -0.07
  - MSFT, NVDA, AMZN, ORCL, AMD, AVGO — _OpenAI inference usage falling — watch for demand softening_
- **pixtrallarge** (Mistral AI) — ▼ falling · usage pct 0.40 · Δ -0.07
  - ASML, NVDA, STLA, MSFT — _Mistral AI inference usage falling — watch for demand softening_
- **gpt35turbo16k** (OpenAI) — ▼ falling · usage pct 0.42 · Δ -0.07
  - MSFT, NVDA, AMZN, ORCL, AMD, AVGO — _OpenAI inference usage falling — watch for demand softening_
- **claude45sonnet** (Anthropic) — ▼ falling · usage pct 0.93 · Δ -0.06
  - AMZN, GOOGL, MSFT, NVDA, AVGO, SPCX — _Anthropic inference usage falling — watch for demand softening_
- **qwen3coderflash** (Qwen (Alibaba)) — ▲ rising · usage pct 0.74 · Δ +0.06
  - BABA, 0981.HK, NVDA — _Qwen (Alibaba) inference usage rising — demand tailwind for its compute/proxy exposure_
- **claudeinstant1** (Anthropic) — ▼ falling · usage pct 0.41 · Δ -0.06
  - AMZN, GOOGL, MSFT, NVDA, AVGO, SPCX — _Anthropic inference usage falling — watch for demand softening_
- **magistralmedium** (Mistral AI) — ▼ falling · usage pct 0.40 · Δ -0.06
  - ASML, NVDA, STLA, MSFT — _Mistral AI inference usage falling — watch for demand softening_
- **devstralmedium** (Mistral AI) — ▼ falling · usage pct 0.41 · Δ -0.06
  - ASML, NVDA, STLA, MSFT — _Mistral AI inference usage falling — watch for demand softening_
- **o4minideepresearch** (OpenAI) — ▼ falling · usage pct 0.51 · Δ -0.06
  - MSFT, NVDA, AMZN, ORCL, AMD, AVGO — _OpenAI inference usage falling — watch for demand softening_
- **grok2vision** (xAI) — ▼ falling · usage pct 0.39 · Δ -0.06
  - SPCX, NVDA, TSLA, DELL, SMCI — _xAI inference usage falling — watch for demand softening_
- **magistralsmall** (Mistral AI) — ▼ falling · usage pct 0.39 · Δ -0.06
  - ASML, NVDA, STLA, MSFT — _Mistral AI inference usage falling — watch for demand softening_
- **textembeddingada002** (OpenAI) — ▼ falling · usage pct 0.71 · Δ -0.06
  - MSFT, NVDA, AMZN, ORCL, AMD, AVGO — _OpenAI inference usage falling — watch for demand softening_
- **grokcodefast1** (xAI) — ▼ falling · usage pct 0.93 · Δ -0.06
  - SPCX, NVDA, TSLA, DELL, SMCI — _xAI inference usage falling — watch for demand softening_
- **voxtralsmall24b** (Mistral AI) — ▲ rising · usage pct 0.58 · Δ +0.06
  - ASML, NVDA, STLA, MSFT — _Mistral AI inference usage rising — demand tailwind for its compute/proxy exposure_
- **deepseekv32exp** (DeepSeek) — ▼ falling · usage pct 0.86 · Δ -0.06
  - NVDA, 0981.HK — _DeepSeek inference usage falling — watch for demand softening_
- **mistral7binstructv01** (Mistral AI) — ▼ falling · usage pct 0.37 · Δ -0.06
  - ASML, NVDA, STLA, MSFT — _Mistral AI inference usage falling — watch for demand softening_
- **llama-3.3-70b-instruct** (Meta AI / FAIR) — ▲ rising · usage pct 0.63 · Δ +0.05
  - META, NVDA, AMD, AVGO, CRWV, CEG — _Meta AI / FAIR inference usage rising — demand tailwind for its compute/proxy exposure_
- **geminiprovision** (Google DeepMind) — ▼ falling · usage pct 0.38 · Δ -0.05
  - GOOGL, AVGO, TSM, AAPL — _Google DeepMind inference usage falling — watch for demand softening_
- **llama4scout17b16einstruct** (Meta AI / FAIR) — ▼ falling · usage pct 0.84 · Δ -0.05
  - META, NVDA, AMD, AVGO, CRWV, CEG — _Meta AI / FAIR inference usage falling — watch for demand softening_
- **llama338binstruct** (Meta AI / FAIR) — ▼ falling · usage pct 0.37 · Δ -0.05
  - META, NVDA, AMD, AVGO, CRWV, CEG — _Meta AI / FAIR inference usage falling — watch for demand softening_
- **textembedding3large** (OpenAI) — ▲ rising · usage pct 0.87 · Δ +0.05
  - MSFT, NVDA, AMZN, ORCL, AMD, AVGO — _OpenAI inference usage rising — demand tailwind for its compute/proxy exposure_
- **qwen2.5-72b-instruct** (Qwen (Alibaba)) — ▼ falling · usage pct 0.51 · Δ -0.05
  - BABA, 0981.HK, NVDA — _Qwen (Alibaba) inference usage falling — watch for demand softening_
- **gpt45preview** (OpenAI) — • flat · usage pct 0.36 · Δ -0.05
  - MSFT, NVDA, AMZN, ORCL, AMD, AVGO — _OpenAI inference usage stable_
- **o1mini** (OpenAI) — • flat · usage pct 0.36 · Δ -0.05
  - MSFT, NVDA, AMZN, ORCL, AMD, AVGO — _OpenAI inference usage stable_
- **grok2mini** (xAI) — • flat · usage pct 0.35 · Δ -0.05
  - SPCX, NVDA, TSLA, DELL, SMCI — _xAI inference usage stable_
- **claudeinstantv1** (Anthropic) — • flat · usage pct 0.34 · Δ -0.05
  - AMZN, GOOGL, MSFT, NVDA, AVGO, SPCX — _Anthropic inference usage stable_

## Appendix — movements (citation-burst detector)

> ⚠️ **Backtest demonstration, not a live feed.** Every movement below was surfaced by replaying the 2023–24 citation record through the detector (channel `s2`). It shows what the system *would* have flagged in-window; the insights are real but historical.

**11 of 27** movements cleared the materiality bar (persona score ≥ 3); the rest are tracked but withheld as noise.

### 1. Autonomous agent frameworks  ·  4/5 · thesis-relevant

_MOVEMENT · 6 papers_

**Why it matters.** Agentic frameworks that emit executable code, compose tools dynamically, and auto-discover workflows multiply tokens consumed per task and shift monetization to the application/execution layer, expanding demand for the compute and platforms that serve those workloads while concentrating value where the workflow surface is owned. The claims strongly support the mechanism (CodeAct outperforming text/JSON actions on 7k trajectories, MCTS-based automatic workflow discovery, Agent-as-a-Judge matching human evaluators), but they are capability demonstrations without token-volume, cost, or adoption figures, and one paper actually flags reliability limits (only 51.5% of sentences fully supported by citations), which caps confidence in near-term monetization.

_What it is._ This research builds LLM agents that plan, act, and reason through unified action spaces—executable code, tool composition, and 3D embodied interfaces—while automating workflow design and using agents themselves to evaluate other agents. It is surging because these frameworks show agents can dynamically adjust to environment feedback, discover their own optimized workflows, and judge peer systems as well as humans, moving agents from hand-crafted prompts toward self-directed, general-purpose operation.

**Market implications** (direction = effect on that layer's demand):
- **applications** — demand tailwind — mega-cap proxies: MSFT, CRM, NOW, GOOGL
  - _Agentic workloads multiply tokens per task by orders of magnitude and move monetization to the application/workflow layer that owns the execution surface._
- **applications** — reallocates value — mega-cap proxies: MDB, ESTC, SNOW, MSFT
  - _Retrieval quality determines enterprise LLM usefulness; value accrues to data platforms that own the corpus and the vector/search layer, not to the model itself._
- **training-compute** — demand tailwind — mega-cap proxies: NVDA, TSM, GOOGL, META
  - _Video/audio tokens dwarf text; multimodal scaling extends the pretraining-compute curve and defends the training-silicon demand thesis._

**Evidence** (verbatim, grounded against source):
- **[result]** Powered by GPT-4, the system achieves 86.54% accuracy on the ScienceQA benchmark, beating the best published few-shot result by 11.37%.
  > achieves an 86.54% overall accuracy on , improving the best published few-shot result by 11.37%.
  — Chameleon: Plug-and-Play Compositional Reasoning with Large Language Models (arXiv:2304.09842)
- **[result]** On the TabMWP benchmark, GPT-4-powered system improves accuracy by 17.0% over the prior best model, reaching a new state of the art of 98.78%.
  > On , GPT-4-powered improves the accuracy by 17.0%, lifting the state of the art to 98.78%.
  — Chameleon: Plug-and-Play Compositional Reasoning with Large Language Models (arXiv:2304.09842)
- **[result]** On the tabular math benchmark, the system improves 7.97% over chain-of-thought prompted GPT-4 alone.
  > achieves an improvement of 7.97% over chain-of-thought (CoT) prompted GPT-4 and a 17.0% increase over the best-published model
  — Chameleon: Plug-and-Play Compositional Reasoning with Large Language Models (arXiv:2304.09842)
- **[result]** The choice of underlying LLM matters: a GPT-4-powered planner shows more consistent and rational tool selection than a ChatGPT-powered planner.
  > the GPT-4-powered planner exhibits more consistent and rational tool selection via inferring potential constraints from instructions, compared to a ChatGPT-powered planner.
  — Chameleon: Plug-and-Play Compositional Reasoning with Large Language Models (arXiv:2304.09842)

### 2. Scaling reasoning at inference time  ·  4/5 · thesis-relevant

_MOVEMENT · 5 papers_

**Why it matters.** Each of these techniques (progressive-hint prompting, long chains of thought, best-of-N/self-consistency sampling, and step-level reward verification) multiplies the number of forward passes per query, shifting the compute bill from one-off training to recurring inference and directly amplifying demand for inference silicon, power, and datacenter capacity — the layer where value is said to accrue. The claims quantify this transmission concretely (64-sample self-consistency lifting a 7B model ~9 points, compute-optimal allocation beating best-of-N by 4x, process reward models hitting 78.2% on MATH), showing durable per-query compute intensity, though the papers measure accuracy and efficiency rather than actual dollar inference spend at named vendors.

_What it is._ This research improves LLM reasoning by spending more compute at inference — iteratively refining answers with self-generated hints, lengthening chain-of-thought steps, sampling many candidates, and training step-level reward models to verify each reasoning step. It is surging because papers now show that adaptively allocating test-time compute can beat scaling model parameters (over 4x more efficient than best-of-N) and lift open models like DeepSeekMath 7B to near GPT-4-level math accuracy.

**Market implications** (direction = effect on that layer's demand):
- **inference-compute** — demand tailwind — mega-cap proxies: NVDA, AVGO, VRT, TSM
  - mid/large-growth exposure: CRWV, NBIS, IREN, BE, MOD
  - _Spending more compute per query (search, long chains of thought) moves the compute bill from one-off training to recurring inference — the strongest structural demand signal for inference silicon, power, and datacenter build-out._
- **training-compute** — demand tailwind — mega-cap proxies: NVDA, TSM, AVGO
  - mid/large-growth exposure: MRVL
  - _RL post-training at scale is a second training-compute wave on top of pretraining; long-horizon rollouts are compute-hungry and favor integrated accelerator + networking stacks._

**Evidence** (verbatim, grounded against source):
- **[result]** With text-davinci-003, PHP improved accuracy on GSM8K by 4.2% over Complex CoT using greedy decoding.
  > with text-davinci-003, we observed a 4.2% improvement on GSM8K with greedy decoding compared to Complex CoT
  — Progressive-Hint Prompting Improves Reasoning in Large Language Models (arXiv:2304.09797)
- **[result]** PHP reduced the number of sampled reasoning paths needed for self-consistency by 46.17%.
  > a 46.17% reduction in sample paths with self-consistency
  — Progressive-Hint Prompting Improves Reasoning in Large Language Models (arXiv:2304.09797)
- **[result]** Using GPT-4 with PHP, the method achieved new state-of-the-art results on four math reasoning benchmarks: SVAMP (91.9%), GSM8K (95.5%), AQuA (79.9%), and MATH (53.9%).
  > With GPT-4 and PHP, we achieve state-of-the-art performances on SVAMP (89.1% 91.9%), GSM8K (92% 95.5%), AQuA (76.4% 79.9%) and MATH (50.3% 53.9%).
  — Progressive-Hint Prompting Improves Reasoning in Large Language Models (arXiv:2304.09797)
- **[result]** The authors validated PHP across seven benchmarks and four different LLMs, including text-davinci-002, text-davinci-003, GPT-3.5-Turbo, and GPT-4.
  > using four LLMs, text-davinci-002 and text-davinci-003, GPT-3.5-Turbo and GPT-4
  — Progressive-Hint Prompting Improves Reasoning in Large Language Models (arXiv:2304.09797)

### 3. LLM inference cost reduction  ·  4/5 · thesis-relevant

_MOVEMENT · 3 papers_

**Why it matters.** These techniques cut inference memory, energy, and latency by 2-2.5x while preserving accuracy, shifting the binding constraint from FLOPs to memory bandwidth and capacity—directly raising the value of HBM economics and enabling edge deployment as flagged in the family thesis. The claims are quantified and multi-paper (2-2.5x speedup on 70B, 4-bit gaps of ~2.9 points, 8-bit activations doubling context length), giving real confidence in the mechanism, though the movement changes the shape of demand (more capacity per chip, cheaper deployment) rather than isolating a single public issuer's revenue line.

_What it is._ This research cuts the latency, memory, and energy cost of running large language models through techniques like speculative sampling with draft models, ternary 1-bit weight formats, and learned-rotation 4-bit quantization that preserve output quality. It is surging because these methods deliver 2-2.5x decoding speedups and near-full-precision accuracy at drastically lower resource use, easing the memory and inter-chip bottlenecks that limit deployment.

**Market implications** (direction = effect on that layer's demand):
- **memory-bandwidth** — deflationary (does more with less) — mega-cap proxies: NVDA, MU, SKHYNIX, ARM
  - mid/large-growth exposure: SNDK
  - _Lower-precision inference shifts the bottleneck from FLOPs to memory bandwidth and capacity; HBM economics and edge deployment are the levered plays._
- **inference-compute** — deflationary (does more with less) — mega-cap proxies: NVDA, AMD
  - _Decoding tricks raise tokens/sec per dollar without new hardware — deflationary for inference pricing, margin-positive for serving platforms, mildly demand-negative for accelerators per token served._

**Evidence** (verbatim, grounded against source):
- **[result]** Speculative sampling achieves a 2-2.5x decoding speedup on the 70B parameter Chinchilla model in a distributed setup without loss of sample quality.
  > We benchmark speculative sampling with Chinchilla, a 70 billion parameter language model, achieving a 2-2.5 decoding speedup in a distributed setup, without compromising the sample quality or making modifications to the model itself.
  — Accelerating Large Language Model Decoding with Speculative Sampling (arXiv:2302.01318)
- **[result]** The observed token generation throughput with speculative sampling can exceed the theoretical maximum speed imposed by memory bandwidth limits on standard autoregressive sampling.
  > Notably, the mean tokens per second with SpS often exceeds the idealised ceiling on auto-regressive sampling speed imposed by the memory bandwidth.
  — Accelerating Large Language Model Decoding with Speculative Sampling (arXiv:2302.01318)
- **[result]** Reducing activations from 16 bits to 8 bits allows the context length to be doubled given the same resources, representing a step toward native long-sequence support.
  > represents a significant step towards native support for long sequences, as it reduces the activations from 16 bits to 8 bits, allowing the context length to be doubled given the same resources.
  — The Era of 1-bit LLMs: All Large Language Models are in 1.58 Bits (arXiv:2402.17764)
- **[result]** With 4-bit weight, activation, and KV-cache quantization, SpinQuant reduces the accuracy gap to full precision to just 2.9 points on LLaMA-2 7B, outperforming LLM-QAT by 19.1 points and SmoothQuant by 25.0 points.
  > With 4-bit quantization of weight, activation, and KV-cache, SpinQuant narrows the accuracy gap on zero-shot reasoning tasks with full precision to merely 2.9 points on the LLaMA-2 7B model, surpassing LLM-QAT by 19.1 points and SmoothQuant by 25.0 points.
  — SpinQuant: LLM quantization with learned rotations (arXiv:2405.16406)

### 4. Post-Transformer efficient architectures  ·  3/5 · thesis-relevant

_MOVEMENT · 9 papers_

**Why it matters.** If sub-quadratic architectures reach quality parity, they cut inference FLOPs per token and shift spend away from peak-FLOPs training silicon toward cheaper/edge inference parts, compressing the inference-compute bill that underpins current AI-infrastructure demand theses. Multiple contribution claims show credible parity (Mamba matching Transformers, RetNet's "impossible triangle," million-token contexts) and real FLOP savings (MoD ~50% faster inference), but a counter-claim that state-space models are fundamentally limited at copying/retrieval limits confidence that substitution is imminent at production scale.

_What it is._ This line of research designs sequence-model architectures that break the Transformer's quadratic-attention bottleneck — via selective state spaces (Mamba), retention networks, spline-based KANs, compressive-memory attention, and recurrent memory — to handle contexts up to millions of tokens with linear or bounded compute. It is surging because these methods claim to match or exceed Transformer accuracy while cutting inference cost and extending context far beyond prior limits, even as counter-work pins down where state-space models still lag Transformers on copying and retrieval.

**Market implications** (direction = effect on that layer's demand):
- **inference-compute** — deflationary (does more with less) — mega-cap proxies: NVDA, AMD, ARM
  - _Sub-quadratic sequence models cut inference FLOPs per token; if they reach quality parity, they compress the inference-compute bill and favor cheaper/edge silicon over peak-FLOPs training parts._
- **memory-bandwidth** — demand tailwind — mega-cap proxies: MU, SKHYNIX, NVDA
  - mid/large-growth exposure: RMBS
  - _KV-cache growth with context length makes serving memory-bound; HBM capacity per accelerator and cache-offload tiers capture the spend._
- **networking** — demand tailwind — mega-cap proxies: AVGO, ANET, NVDA
  - mid/large-growth exposure: ALAB, COHR, FN
  - _MoE decouples parameters from per-token FLOPs but explodes all-to-all communication; expert routing at scale is a networking and interconnect story._

**Evidence** (verbatim, grounded against source):
- **[result]** RMT successfully detected and stored fact-based information across sequences of up to two million tokens.
  > We demonstrate the unparalleled ability of RMT to generalize memory operations, successfully detecting and storing information about facts for up to two million tokens.
  — Scaling Transformer to 1M tokens and beyond with RMT (arXiv:2304.11062)
- **[result]** Language modeling perplexity improves as the number of processed input segments increases.
  > Experiments with language modeling tasks show perplexity improvement as the number of processed input segments increases.
  — Scaling Transformer to 1M tokens and beyond with RMT (arXiv:2304.11062)
- **[result]** Models originally pre-trained on much shorter sequences can be adapted via RMT to handle sequences exceeding 1 million tokens while computational requirements scale linearly.
  > The results obtained showcased the RMT's ability to handle sequences exceeding 1 million tokens. Importantly, the computational requirements scaled linearly, thereby maintaining computational efficiency even as task length drastically increased.
  — Scaling Transformer to 1M tokens and beyond with RMT (arXiv:2304.11062)
- **[result]** For a 7B parameter model with 8k sequence length, RetNet decodes 8.4x faster and saves 70% of memory compared to Transformers using key-value caches.
  > For a 7B model and 8k sequence length, decodes 8.4 faster and saves 70% of memory than Transformers with key-value caches.
  — Retentive Network: A Successor to Transformer for Large Language Models (arXiv:2307.08621)

### 5. Reward modeling and preference alignment  ·  3/5 · thesis-relevant

_MOVEMENT · 5 papers_

**Why it matters.** The transmission runs through model-labs' cost structure: DPO's simple classification loss, ABC's free reward densification, and 80K-pair curated data each cut the compute/infra cost of post-training, eroding the RL-infrastructure moat and shifting advantage toward labs with distribution and proprietary data—affecting relative competitive positioning and open-weight substitution risk. Confidence is limited by the claims being method-level (contributions show techniques work and top a leaderboard) without quantified cost-reduction magnitudes or demand impacts, so the mechanism is real but not yet sized to revenue or margin at any identifiable company.

_What it is._ This research improves how language and vision-language models are aligned to human preferences, spanning direct preference optimization that skips separate reward models, denser reward signals via attention-based credit assignment, self-rewarding methods that calibrate on visual constraints, and data-centric curation of preference datasets. It is surging because teams are finding cheaper and more reliable alternatives to full RLHF—simpler classification losses, free reward densification, and higher-quality curated data—alongside broader sociotechnical frameworks for evaluating whether aligned systems are actually safe in use.

**Market implications** (direction = effect on that layer's demand):
- **model-labs** — reallocates value — mega-cap proxies: MSFT, GOOGL, META
  - _Cheaper post-training collapses a cost/complexity moat; it favors labs with distribution and data over labs with RL-infrastructure advantages, and accelerates open-weight competitiveness._

**Evidence** (verbatim, grounded against source):
- **[result]** DPO outperforms PPO-based RLHF at controlling sentiment of generations and matches or improves response quality in summarization and single-turn dialogue tasks.
  > Notably, fine-tuning with DPO exceeds PPO-based RLHF in ability to control sentiment of generations, and matches or improves response quality in summarization and single-turn dialogue while being substantially simpler to implement and train.
  — Direct Preference Optimization: Your Language Model is Secretly a Reward Model (arXiv:2305.18290)
- **[result]** Experiments demonstrate DPO's effectiveness on language models with up to 6 billion parameters across sentiment modulation, summarization, and dialogue tasks.
  > Our experiments show that is at least as effective as existing methods, including PPO-based RLHF, for learning from preferences in tasks such as sentiment modulation, summarization, and dialogue, using language models with up to 6B parameters.
  — Direct Preference Optimization: Your Language Model is Secretly a Reward Model (arXiv:2305.18290)
- **[result]** With virtually no hyperparameter tuning, DPO performs similarly to or better than existing RLHF algorithms including PPO-based methods.
  > With virtually no tuning of hyperparameters, DPO performs similarly or better than existing RLHF algorithms, including those based on PPO; DPO thus meaningfully reduces the barrier to training more language models from human preferences.
  — Direct Preference Optimization: Your Language Model is Secretly a Reward Model (arXiv:2305.18290)
- **[result]** The authors' survey of existing safety evaluations identified three significant evaluation gaps in the current landscape.
  > Three salient evaluation gaps emerge from this analysis.
  — Sociotechnical Safety Evaluation of Generative AI Systems (arXiv:2310.11986)

### 6. Diffusion models for reasoning  ·  3/5 · thesis-relevant

_SIGNAL · 1 paper_

**Why it matters.** The transmission to inference-compute economics is that a sub-quadratic diffusion architecture reaching quality parity would lower FLOPs per generated token and shift demand from peak-FLOPs training silicon toward cheaper inference/edge parts — but this requires the architecture to generalize beyond toy tasks to broad language workloads. The claims support only narrow, symbolic-puzzle benchmarks (Sudoku, Countdown, SAT) from a single paper with no cost/latency figures and no evidence of general-purpose scaling, so the mechanism is real but far from quantified for equities.

_What it is._ This research replaces autoregressive next-token generation with discrete diffusion models that plan by prioritizing subgoals by difficulty, tackling complex reasoning and planning tasks like Sudoku, Countdown, and Boolean satisfiability. It is surging because these models reportedly beat autoregressive language models by wide margins (e.g., 100% vs. 20.7% on Sudoku) without any inference-time search, positioning diffusion as an alternative architecture for problems where token-by-token generation stalls.

**Market implications** (direction = effect on that layer's demand):
- **inference-compute** — deflationary (does more with less) — mega-cap proxies: NVDA, AMD, ARM
  - _Sub-quadratic sequence models cut inference FLOPs per token; if they reach quality parity, they compress the inference-compute bill and favor cheaper/edge silicon over peak-FLOPs training parts._

**Evidence** (verbatim, grounded against source):
- **[result]** MGDM achieves 91.5% accuracy on Countdown and 100% accuracy on Sudoku, versus 45.8% and 20.7% respectively for autoregressive models.
  > MGDM achieves 91.5\% and 100\% accuracy on Countdown and Sudoku, respectively, compared to 45.8\% and 20.7\% for autoregressive models.
  — Beyond Autoregression: Discrete Diffusion for Complex Reasoning and Planning (arXiv:2410.14157)
- **[result]** The model shows superior performance over autoregressive models on Boolean Satisfiability Problems, especially as the number of variables and constraints increases.
  > Our model exhibits superior performance in solving SAT problems with higher accuracy compared to the autoregressive alternative, particularly when dealing with an increased number of variables and constraints.
  — Beyond Autoregression: Discrete Diffusion for Complex Reasoning and Planning (arXiv:2410.14157)
- **[result]** MGDM performs significantly better than both autoregressive models and previous diffusion models on various sophisticated planning tasks.
  > we propose an improved diffusion model, named , that performs significantly better than AR and previous diffusion models on various sophisticated planning tasks.
  — Beyond Autoregression: Discrete Diffusion for Complex Reasoning and Planning (arXiv:2410.14157)
- **[deployment]** The authors have released all associated code publicly on GitHub.
  > All associated codes are available at \href{https://github.com/HKUNLP/diffusion-vs-ar}{https://github.com/HKUNLP/diffusion-vs-ar}.
  — Beyond Autoregression: Discrete Diffusion for Complex Reasoning and Planning (arXiv:2410.14157)

### 7. Learned context compression memory  ·  3/5 · thesis-relevant

_SIGNAL · 1 paper_

**Why it matters.** The value-chain thesis says serving is memory-bound because KV-cache grows with context length, so HBM capacity and cache-offload tiers capture spend; this technique cuts input from 2,572 characters to 512 tokens (4x compression), which directly shrinks the KV-cache footprint and thus works against the memory-bandwidth demand the thesis relies on. Evidence is a single-paper, small-scale demonstration (Llama up to 13B, ~1% added params, no accuracy loss) with public code, so the demand-reduction mechanism is real and directionally credible but unquantified at scale and against the amplifies-demand thesis.

_What it is._ This research trains a lightweight LoRA-adapted encoder to compress long input contexts into a handful of compact memory slots that the frozen LLM conditions on instead of the raw text, reaching 4x compression with only ~1% added parameters and no loss in response accuracy. It is surging because it sidesteps costly architectural rewrites for long context, instead shrinking the input itself—cutting thousands of characters to hundreds of tokens—using a cheap add-on and publicly released code and models.

**Market implications** (direction = effect on that layer's demand):
- **memory-bandwidth** — demand tailwind — mega-cap proxies: MU, SKHYNIX, NVDA
  - mid/large-growth exposure: RMBS
  - _KV-cache growth with context length makes serving memory-bound; HBM capacity per accelerator and cache-offload tiers capture the spend._

**Evidence** (verbatim, grounded against source):
- **[result]** ICAE adds only about 1% additional parameters relative to the base LLM.
  > introducing about 1% additional parameters
  — In-context Autoencoder for Context Compression in a Large Language Model (arXiv:2307.06945)
- **[result]** Context compression reduces the required context length from 2,572 characters down to 512 tokens without affecting response accuracy, illustrating the compression potential context representation offers.
  > if we use characters to represent the text, it will have a length of 2,572; if we represent it using (sub-)words, we only need a context length of 512 without affecting the response accuracy.
  — In-context Autoencoder for Context Compression in a Large Language Model (arXiv:2307.06945)
- **[deployment]** The authors have released their data, code, and trained models publicly.
  > Our data, code and models are available at .
  — In-context Autoencoder for Context Compression in a Large Language Model (arXiv:2307.06945)
- **[resource]** Due to computational limitations, experiments were only conducted on Llama models up to 13 billion parameters, with expectation of better performance on larger models.
  > Due to computational limitations, our experiments were conducted on Llama models up to 13 billion parameters.
  — In-context Autoencoder for Context Compression in a Large Language Model (arXiv:2307.06945)

### 8. Multimodal LLM recommenders  ·  3/5 · thesis-relevant

_SIGNAL · 1 paper_

**Why it matters.** The claimed transmission runs through training-compute: fine-tuning multimodal LLMs and converting item images to text for recommendation would, if adopted at scale, add inference and SFT workloads that support training-silicon demand. However, the claims describe a single application paper validated only on three public datasets with a novel-but-unquantified method, offering no evidence of production deployment scale, compute intensity, or spend that would move demand or margins for identifiable public companies.

_What it is._ This research fine-tunes multimodal large language models for sequential recommendation, converting item images into text descriptions and using a recurrent LLM summarizer to track how user preferences shift over time. It is gaining traction as the first attempt to adapt multimodal LLMs directly to recommendation tasks, reportedly outperforming existing methods at capturing evolving user preferences across domains.

**Market implications** (direction = effect on that layer's demand):
- **training-compute** — demand tailwind — mega-cap proxies: NVDA, TSM, GOOGL, META
  - _Video/audio tokens dwarf text; multimodal scaling extends the pretraining-compute curve and defends the training-silicon demand thesis._

**Evidence** (verbatim, grounded against source):
- **[result]** Extensive evaluations across multiple datasets show MLLM-MSR outperforms existing methods, especially in adapting to evolving user preferences.
  > Our experimental results validate the outstanding performance of MLLM-MSR compared to existing methods, particularly in its adaptability to evolving preferences.
  — Harnessing Multimodal Large Language Models for Multimodal Sequential Recommendation (arXiv:2408.09698)
- **[deployment]** The authors have publicly released the code for MLLM-MSR on GitHub.
  > The code of our work is publicly available at https://github.com/YuyangYe/MLLM-MSR.
  — Harnessing Multimodal Large Language Models for Multimodal Sequential Recommendation (arXiv:2408.09698)
- **[resource]** The model was validated on three publicly available datasets spanning different domains.
  > we conduct extensive experiments across three publicly available datasets from various domains, which confirm the superior performance of our approach.
  — Harnessing Multimodal Large Language Models for Multimodal Sequential Recommendation (arXiv:2408.09698)
- **[contribution]** The paper proposes MLLM-MSR, a multimodal large language model-enhanced sequential recommendation system that uses a two-stage user preference summarization process and supervised fine-tuning to better capture dynamic user preferences across modalities.
  > we propose the Multimodal Large Language Model-enhanced Multimodal Sequential Recommendation (MLLM-MSR) model.
  — Harnessing Multimodal Large Language Models for Multimodal Sequential Recommendation (arXiv:2408.09698)

### 9. Retrieval-verified chain-of-thought reasoning  ·  3/5 · thesis-relevant

_SIGNAL · 1 paper_

**Why it matters.** The transmission runs through the applications/data-platform layer: if verifying reasoning traces against retrieved facts materially improves LLM accuracy, then demand shifts toward the retrieval/vector-search and corpus-owning layer that supplies the grounding, strengthening a thesis that value accrues to data platforms rather than the base model. The claims support a real mechanism—concrete accuracy gains (8.0% and 5.1% Hit@1) and a feedback-trained retriever beating baselines—but this is a single paper on academic QA benchmarks with no direct evidence tying it to any public company's revenue, margin, or deployment scale.

_What it is._ This research grounds LLM chain-of-thought reasoning in external knowledge by restructuring it as a multi-round QA loop where a retriever-reader-verifier system checks and corrects each reasoning step, cutting hallucinations on knowledge-intensive questions. It is surging because verifying reasoning traces against retrieved facts delivers measurable accuracy gains over vanilla chain-of-thought (8.0% and 5.1% on WebQSP and ComplexWebQuestions) and yields a feedback-trained retriever that beats prior retrieval baselines.

**Market implications** (direction = effect on that layer's demand):
- **applications** — reallocates value — mega-cap proxies: MDB, ESTC, SNOW, MSFT
  - _Retrieval quality determines enterprise LLM usefulness; value accrues to data platforms that own the corpus and the vector/search layer, not to the model itself._

**Evidence** (verbatim, grounded against source):
- **[result]** KD-CoT improves task success rate over vanilla CoT in-context learning by 8.0% on WebQSP and 5.1% on ComplexWebQuestions.
  > which outperforms the vanilla CoT ICL with an absolute success rate of 8.0% and 5.1%
  — Knowledge-Driven CoT: Exploring Faithful Reasoning in LLMs for Knowledge-intensive Question Answering (arXiv:2308.13259)
- **[result]** The feedback-augmented retriever trained using the KBQA CoT collection outperforms state-of-the-art retrieval baselines, achieving significant improvements in Hit and recall metrics.
  > our proposed feedback-augmented retriever outperforms the state-of-the-art baselines for retrieving knowledge, achieving significant improvement in Hit and recall performance
  — Knowledge-Driven CoT: Exploring Faithful Reasoning in LLMs for Knowledge-intensive Question Answering (arXiv:2308.13259)
- **[result]** KD-CoT achieves 8.0 and 5.1 Hit@1 point improvements on WebQSP and CWQ respectively compared to vanilla in-context learning.
  > achieving 8.0 and 5.1 Hit@1 improvement on WebQSP and CWQ compared to the vanilla ICL method
  — Knowledge-Driven CoT: Exploring Faithful Reasoning in LLMs for Knowledge-intensive Question Answering (arXiv:2308.13259)
- **[deployment]** The authors have publicly released their code and data for KD-CoT.
  > Our code and data are released on https://github.com/AdelWang/KD-CoT/tree/main.
  — Knowledge-Driven CoT: Exploring Faithful Reasoning in LLMs for Knowledge-intensive Question Answering (arXiv:2308.13259)

### 10. Robust RLHF across data groups  ·  3/5 · thesis-relevant

_SIGNAL · 1 paper_

**Why it matters.** If automatic data grouping and adaptive KL penalties reduce the manual annotation and RL-infrastructure burden of RLHF, post-training cost/complexity falls, shifting value toward labs with distribution and data rather than those with RL-tuning advantages and boosting open-weight competitiveness. However, the evidence is a single paper with qualitative gains in generalization and stability on two task types, with no cost quantification or scaling data, so the transmission to any identifiable public company's revenue or margin remains a real but unproven mechanism.

_What it is._ This research improves RLHF alignment by automatically clustering training data into groups and optimizing the policy to reduce performance variance across them, using an adaptive KL penalty that scales with each group's difficulty rather than a fixed uniform constraint. It is surging because it removes the need for manual group or domain annotations while delivering better generalization and training stability than standard PPO-based RLHF on assistant and summarization tasks.

**Market implications** (direction = effect on that layer's demand):
- **model-labs** — reallocates value — mega-cap proxies: MSFT, GOOGL, META
  - _Cheaper post-training collapses a cost/complexity moat; it favors labs with distribution and data over labs with RL-infrastructure advantages, and accelerates open-weight competitiveness._

**Evidence** (verbatim, grounded against source):
- **[result]** Empirical results show the proposed method outperforms standard PPO-based RLHF in both general AI assistant and summarization tasks, with notable gains in generalization and stability.
  > We empirically demonstrate that our proposed method outperforms the traditional PPO algorithm in the context of a general AI assistant and summarization settings.
  — Improving Generalization of Alignment with Human Preferences through Group Invariant Learning (arXiv:2310.11971)
- **[contribution]** The paper proposes a distributionally robust RLHF method that automatically groups training data and optimizes policy across groups to improve generalization and training stability compared to standard RL alignment.
  > In this work, we propose a novel approach that can learn a consistent policy via RL across various data groups or domains.
  — Improving Generalization of Alignment with Human Preferences through Group Invariant Learning (arXiv:2310.11971)
- **[novelty]** Unlike prior alignment approaches that only maximize overall expected reward, this method also explicitly reduces performance variance across automatically discovered data groups without manual annotation.
  > Unlike existing approaches, our technique not only focuses on maximizing overall expected rewards but also on reducing variance among data groups.
  — Improving Generalization of Alignment with Human Preferences through Group Invariant Learning (arXiv:2310.11971)
- **[method]** The method removes the need for manual group/domain annotations by automatically classifying training data into groups that maximize performance variance.
  > our method automatically classifies data into different groups, deliberately maximizing performance variance
  — Improving Generalization of Alignment with Human Preferences through Group Invariant Learning (arXiv:2310.11971)

### 11. Single-pass GAN text-to-image  ·  3/5 · thesis-relevant

_SIGNAL · 1 paper_

**Why it matters.** The transmission channel runs through inference-compute: a single-pass GAN that matches distilled diffusion on quality/speed would cut tokens-per-image compute cost, benefiting serving-platform margins and mildly reducing per-image accelerator demand, consistent with the deflationary family thesis. But the claims are thin and heavily caveated — advantages hold only at 64x64, the model still trails diffusion at 256x256, and no economic or throughput-per-dollar figures are given, so the mechanism is real but unquantified.

_What it is._ This research redesigns GAN architectures to generate images from text in a single forward pass, avoiding the iterative evaluation that diffusion and autoregressive models require. It is surging because the resulting models now match or beat distilled diffusion systems on sample quality and speed at low resolutions, reopening GANs as a fast alternative for large-scale text-to-image synthesis.

**Market implications** (direction = effect on that layer's demand):
- **inference-compute** — deflationary (does more with less) — mega-cap proxies: NVDA, AMD
  - _Decoding tricks raise tokens/sec per dollar without new hardware — deflationary for inference pricing, margin-positive for serving platforms, mildly demand-negative for accelerators per token served._

**Evidence** (verbatim, grounded against source):
- **[result]** StyleGAN-T achieves a better zero-shot FID than current state-of-the-art diffusion models at 64x64 resolution.
  > Our StyleGAN-T achieves a better zero-shot MS COCO FID than current state-of-the-art diffusion models at a resolution of 64 64.
  — StyleGAN-T: Unlocking the Power of GANs for Fast Large-Scale Text-to-Image Synthesis (arXiv:2301.09515)
- **[result]** At 256x256 resolution, StyleGAN-T halves the zero-shot FID previously achieved by a GAN, though it still trails state-of-the-art diffusion models.
  > At 256 256, StyleGAN-T halves the zero-shot FID previously achieved by a GAN but continues to trail SOTA diffusion models.
  — StyleGAN-T: Unlocking the Power of GANs for Fast Large-Scale Text-to-Image Synthesis (arXiv:2301.09515)
- **[deployment]** The authors plan to publicly release their implementation.
  > We will make our implementation publicly available.
  — StyleGAN-T: Unlocking the Power of GANs for Fast Large-Scale Text-to-Image Synthesis (arXiv:2301.09515)
- **[resource]** The final model was trained under a fixed budget of 4 weeks using 64 NVIDIA A100 GPUs.
  > We have a fixed training budget of 4 weeks on 64 NVIDIA A100s available for training our final model at scale.
  — StyleGAN-T: Unlocking the Power of GANs for Fast Large-Scale Text-to-Image Synthesis (arXiv:2301.09515)

---

### Provenance

- Generated: `2026-07-23T06:07:29Z` · code `e3fd465`
- Clustering run: `2026-07-13T05:55:18Z` · channel `s2`
- Version pin: materiality `v2` · claims `v2` · techniques `v1`
- Tickers are illustrative, derived deterministically from `config/value_chain.yaml`; the LLM never emits a ticker.
