# AI Team Report

*What should we adopt or investigate?*

_The sections below lead with the live window — dated, quote-grounded items from lab channels, people moves, and adoption shifts. The citation-burst movement analysis is preserved as a methodology appendix at the end._

## Recent developments — last 90 days

_8 shown of 363 quality-gated developments (dated, in-window, above the score floor) — selected by persona-ordered kind priority and score, with per-kind and per-lab diversity caps; every item carries its verbatim source span._

- **[capability] Mistral AI** · 2026-04-27 · score 0.59 (blog)
  Workflows implements human-in-the-loop approval with a single line of code that pauses execution without compute consumption and resumes exactly where it stopped.
  > With Workflows, the human approval step is a single line of code: wait_for_input(). The workflow pauses, waits for as long as it takes with no compute consumption, notifies the reviewer, and resumes exactly where it left off.
  — https://mistral.ai/news/workflows/
  What to do — asked: _Is this actionable for a small applied-AI team over 6-12 months? (1-5 → ignore / investigate / adopt)_
    · openai: **adopt** (4/5) — The team could integrate the Mistral AI Workflows Python SDK v3.0 to enhance their workflow management for LLM-based research and data tooling by utilizing features like retry policies and human-in-the-loop capabilities. The availability of the SDK for installation supports immediate usability, providing an actionable resource for improving team efficiency.
    · sonnet: **adopt** (4/5) — A publicly released, installable Python SDK with decorators for retry policies, tracing, timeouts, rate limiting, and human-in-the-loop is directly usable infrastructure for building more robust extraction/research pipelines, and could be trialed within a week to replace ad-hoc orchestration code. However, it's an orchestration/tooling layer rather than a model improvement, so its value depends on integration effort and whether it fits existing pipeline architecture; deployment evidence (public availability, single-command install) supports testing but not an immediate clear win over current tooling.
    ✓ Both judges agree: **adopt**.
- **[capability] Mistral AI** · 2026-04-27 · score 0.59 (blog)
  Workflows provides durability, observability, and fault tolerance features including state tracking, human-in-the-loop approvals, and full execution history.
  > It brings the durability, observability, and fault tolerance required to move AI-powered processes from proof of concept to production reliably.
  — https://mistral.ai/news/workflows/
  What to do — asked: _Is this actionable for a small applied-AI team over 6-12 months? (1-5 → ignore / investigate / adopt)_
    · openai: **adopt** (4/5) — The team could integrate the Mistral AI Workflows Python SDK v3.0 to enhance their workflow management for LLM-based research and data tooling by utilizing features like retry policies and human-in-the-loop capabilities. The availability of the SDK for installation supports immediate usability, providing an actionable resource for improving team efficiency.
    · sonnet: **adopt** (4/5) — A publicly released, installable Python SDK with decorators for retry policies, tracing, timeouts, rate limiting, and human-in-the-loop is directly usable infrastructure for building more robust extraction/research pipelines, and could be trialed within a week to replace ad-hoc orchestration code. However, it's an orchestration/tooling layer rather than a model improvement, so its value depends on integration effort and whether it fits existing pipeline architecture; deployment evidence (public availability, single-command install) supports testing but not an immediate clear win over current tooling.
    ✓ Both judges agree: **adopt**.
- **[release] Google DeepMind** · 2026-05-05 · 2 sources · score 0.55 (x_person)
  Google DeepMind released Gemma 4 Drafters, achieving up to 3x speedup while maintaining quality across multiple model sizes.
  > Up to a 3x speed up with guaranteed same quality for all model checkpoints (E2B, E4B, 31B, 26B A4B)
  — https://x.com/maartengr/status/2051698910943408261
  What to do — asked: _Is this actionable for a small applied-AI team over 6-12 months? (1-5 → ignore / investigate / adopt)_
    · openai: **adopt** (5/5) — The team could adopt Gemma 4 Drafters to enhance their existing processes or pipelines, achieving faster outputs without compromising quality. The commitment to maintaining quality across various model sizes suggests reliability and effectiveness, supporting its immediate application in production workflows.
    · sonnet: **adopt** (4/5) — A small applied team could plug in Gemma 4 Drafters as speculative-decoding draft models to cut inference latency/cost on existing Gemma checkpoints without touching output quality, which is a concrete, low-risk win for research assistants and extraction pipelines that need faster throughput. This is a named release with specific checkpoints (E2B, E4B, 31B, 26B A4B) and quantified speedup claims, indicating it's likely available now via Google's model hub/API rather than just a paper.
    ✓ Both judges agree: **adopt**.
- **[efficiency] Google DeepMind** · 2026-05-05 · score 0.51 (x_person)
  Gemma 4 Drafters provides efficiency improvements across five model checkpoint sizes.
  > all model checkpoints (E2B, E4B, 31B, 26B A4B)
  — https://x.com/maartengr/status/2051698910943408261
  What to do — asked: _Is this actionable for a small applied-AI team over 6-12 months? (1-5 → ignore / investigate / adopt)_
    · openai: **adopt** (5/5) — The team could adopt Gemma 4 Drafters to enhance their existing processes or pipelines, achieving faster outputs without compromising quality. The commitment to maintaining quality across various model sizes suggests reliability and effectiveness, supporting its immediate application in production workflows.
    · sonnet: **adopt** (4/5) — A small applied team could plug in Gemma 4 Drafters as speculative-decoding draft models to cut inference latency/cost on existing Gemma checkpoints without touching output quality, which is a concrete, low-risk win for research assistants and extraction pipelines that need faster throughput. This is a named release with specific checkpoints (E2B, E4B, 31B, 26B A4B) and quantified speedup claims, indicating it's likely available now via Google's model hub/API rather than just a paper.
    ✓ Both judges agree: **adopt**.
- **[capability] OpenAI** · 2026-07-11 · 2 sources · score 0.65 (x_person)
  Multi-agent feature support added to Agents SDKs
  > It's now supported in our Agents SDKs as well
  — https://x.com/seratch/status/2075760707870794157
  What to do — asked: _Is this actionable for a small applied-AI team over 6-12 months? (1-5 → ignore / investigate / adopt)_
    · openai: **investigate** (3/5) — The multi-agent feature in the Responses API could allow the team to enhance their data extraction capabilities by utilizing collaborative agent interactions, potentially improving the efficacy of their current systems. However, there are no specific details on released weights or performance benchmarks to confirm a clear win for deployment.
    · sonnet: **investigate** (3/5) — A small applied team could test the beta multi-agent feature in the Responses API to prototype orchestration for research assistants or extraction pipelines, but it's a beta with GPT-5.6 (an unreleased/unverified model name) and no benchmarks or migration details are given. The quote is a single-line announcement with no code samples, performance data, or named adopters, so deployment evidence is thin, capping this at immature/testable-with-caution status.
    ✓ Both judges agree: **investigate**.
- **[release] Qwen (Alibaba)** · 2026-07-20 · score 0.80 (x_org)
  Qwen3.8 preview version released with broad performance gains and improved web frontend
  > Latest version is live now, with broad gains and a big step up on web frontend
  — https://x.com/alibaba_qwen/status/2079172722161299801
  What to do — asked: _Is this actionable for a small applied-AI team over 6-12 months? (1-5 → ignore / investigate / adopt)_
    · openai: **investigate** (3/5) — The release of Qwen3.8 could potentially enhance the team's research tooling through its performance improvements and updated web frontend, allowing for better user interaction and data handling. However, as the quote mentions it is a preview version, further evaluation and testing are necessary to establish its suitability and performance benefits, which means deployment evidence is not conclusively established.
    · sonnet: **investigate** (3/5) — The team could quickly test this preview model as a drop-in candidate for extraction/ranking tasks or research assistant use since it's reportedly live now, but the quote is vague hype without benchmarks, model size, licensing, or API/weight availability details, making it hard to verify a concrete win. Lack of specific deployment evidence (no named benchmarks, no confirmed open weights or API endpoint details) caps this as immature and worth only a quick investigative test rather than adoption.
    ✓ Both judges agree: **investigate**.
- **[release] Qwen (Alibaba)** · 2026-07-20 · score 0.80 (x_org)
  Qwen3.8-Max-Preview variant showed strong community reception
  > the response to Qwen3.8-Max-Preview blew us away
  — https://x.com/alibaba_qwen/status/2079172722161299801
  What to do — asked: _Is this actionable for a small applied-AI team over 6-12 months? (1-5 → ignore / investigate / adopt)_
    · openai: **investigate** (3/5) — The release of Qwen3.8 could potentially enhance the team's research tooling through its performance improvements and updated web frontend, allowing for better user interaction and data handling. However, as the quote mentions it is a preview version, further evaluation and testing are necessary to establish its suitability and performance benefits, which means deployment evidence is not conclusively established.
    · sonnet: **investigate** (3/5) — The team could quickly test this preview model as a drop-in candidate for extraction/ranking tasks or research assistant use since it's reportedly live now, but the quote is vague hype without benchmarks, model size, licensing, or API/weight availability details, making it hard to verify a concrete win. Lack of specific deployment evidence (no named benchmarks, no confirmed open weights or API endpoint details) caps this as immature and worth only a quick investigative test rather than adoption.
    ✓ Both judges agree: **investigate**.
- **[benchmark] DeepSeek** · 2026-04-24 · score 0.59 (blog)
  V4 models outperform all current open-source models and rival top closed-source models in math, STEM, and coding reasoning tasks.
  > World-Class Reasoning: Beats all current open models in Math/STEM/Coding, rivaling top closed-source models.
  — https://api-docs.deepseek.com/news/news260424
  What to do — asked: _Is this actionable for a small applied-AI team over 6-12 months? (1-5 → ignore / investigate / adopt)_
    · openai: **investigate** (3/5) — The team could explore incorporating the dual thinking and non-thinking modes of the new models to enhance their LLM-based research tools, potentially improving the effectiveness of data extraction and ranking systems. However, there is no released code or performance benchmarks to support immediate implementation, indicating that this development is still immature without tangible evidence of its applicability.
    · sonnet: **investigate** (3/5) — If DeepSeek V4 weights or API are actually available with OpenAI/Anthropic-compatible endpoints, a small team could trivially swap it into existing extraction/research pipelines to test 1M context and thinking-mode reasoning, since compatibility with existing SDKs removes integration friction; however, the quote gives no benchmark evidence, pricing, or confirmation of general availability versus limited preview, only a feature description. Absent concrete deployment evidence (public weights, live endpoint details, or performance numbers versus current models), this should be capped at investigate rather than adopt.
    ✓ Both judges agree: **investigate**.

## People moves

_8 verified moves (citation-gated)._

- **baptiste roziere** Meta AI / FAIR → Mistral AI · 2024-08 · contributor 0.29
  - _who to watch: baptiste roziere → Mistral AI_
  - source: https://vercel.hyper.ai/en/stories/4fd7af88858f657bce30ee29ae79fd16
- **christopher choquette-choo** Google DeepMind → OpenAI · 2025-08
  - _who to watch: christopher choquette-choo → OpenAI_
  - source: https://christopherchoquette.com
- **jaehoon lee** Google DeepMind → Anthropic · 2025-01
  - _who to watch: jaehoon lee → Anthropic_
  - source: https://github.com/jaehlee
- **katherine lee** Google DeepMind → OpenAI · 2025 · contributor 0.03
  - _who to watch: katherine lee → OpenAI_
  - source: https://katelee168.github.io/
- **matthew jagielski** Google DeepMind → Anthropic · 2025-09
  - _who to watch: matthew jagielski → Anthropic_
  - source: https://jagielski.github.io/
- **milad nasr** Google DeepMind → OpenAI · 2025-07
  - _who to watch: milad nasr → OpenAI_
  - source: https://arxiv.org/abs/2510.09023
- **milad nasr** OpenAI → Anthropic · 2026-02
  - _who to watch: milad nasr → Anthropic_
  - source: https://scholar.google.com/citations?user=k6-nvDAAAAAJ&hl=en
- **jeff clune** Google DeepMind → recursive · 2026-01
  - _who to watch: jeff clune → recursive (private/unknown destination — watch)_
  - source: https://jeffclune.com/why-work-on-self-improving-ai-given-the-risks.html

### ⚠️ Unconfirmed signals (rumor tier)

_5 of 26 unverified leads shown (top 5 of 26 — full watch-list in the dashboard), ranked by MATERIALITY (the subject's contributor score blended with crowd-attention) — so a top-contributor's departure surfaces even with no web buzz, not just the loudest name. These become moves only after the citation gate confirms a primary source — act as WATCH items, not facts._

- **daya guo** DeepSeek → departed · 2026-03-21 · contributor 0.43
  - _who to watch: daya guo → departed (private/unknown destination — watch)_
  - source: https://www.reddit.com/r/LocalLLaMA/comments/1rzu7rc/deepseek_core_researcher_daya_guo_rumored_to_have/
- **jared kaplan** Anthropic → departed · 2020-03-26 · contributor 0.41
  - _who to watch: jared kaplan → departed (private/unknown destination — watch)_
  - source: https://www.linkedin.com/in/jared-kaplan-683412
  - ⚠ **NEEDS MANUAL REVIEW** — LinkedIn source — we can't verify it (no scraping) and it's namesake-prone; confirm the person and the move by hand before trusting.
- **ilya sutskever** → new_venture · 2024-06-19 · attention 11 · contributor 0.36
  - also reported → OpenAI, ssi (unconfirmed)
  - _who to watch: ilya sutskever → new_venture (private/unknown destination — watch)_
  - source: https://news.ycombinator.com/item?id=40730198
- **devendra singh chaplot** → xAI · Sat, 14 Ma · 2 sources · contributor 0.31
  - _who to watch: devendra singh chaplot → xAI_
  - source: https://news.google.com/rss/articles/CBMisgFBVV95cUxQcW1tb0sxNzBRbHB3Y1A2Z0ZEWkRCLXdONmFDY0p4TlNNR3UzNi1zXy1QUVF2bmY2VkFZWUMtTW5CZjFIYWJrZjI2R1otUlJEQXd5QXUzc1l1enI3a1RFWEt0eFlFOGVyYy12UDl0Z0ZCcmhxX3JfckhzbU44UXlkSTM0cW9FZUhNaUZ0ZDlYWlJNZUhqR1RCMHZPaWI3MnN0QXpIbFZJZjcwT3l1VWtJODVn0gG6AUFVX3lxTE1SZ3AyOXNRbG16Q1o4bmRYWDkzZmtDa1ZrU0c2cDE5aW1qUjJMVUJmWEpNTkU3cWhMclVLbVpwX2t4cnd4dWM4X0U4QWZhek5UY2VQNk9uZHJKSXJiOFhtSk9tMkJMdFoxMkxCejVaRWxGNm5UU1lCemplNU9KdnZ0dVBqRnZxTEZSMVNZbVMzMDRDY2NKWUxlc2N2RU1vM08xemprNmNFbl9FZjg3V2x3d3g1RWttZ0JuZw?oc=5
- **demis hassabis** → Anthropic · Fri, 19 Ju · contributor 0.30
  - also reported → Google DeepMind (unconfirmed)
  - _who to watch: demis hassabis → Anthropic_
  - source: https://news.google.com/rss/articles/CBMitAFBVV95cUxPeVp0TFo1UlZJZXB5TkxJRGt4azJMM0lwTVA2OW4tdlU2N0pXRGRGOUhoLUxETURIRkx4cTREVU9KN3NMN3g4dVhHbl9odWZYTUx0YjlBdG9VcFNFeTRwMUt4R0ZWeVpPVEZZQzVFNGI1ZG9UY0tLUlF2S3pjcXNNQ2J2alRTME1uQWdJTE04bWJqcTdLSzhabUtadVpQek1RYXdlS01GUmZGMGZ6VExLNDFVdXM?oc=5

## Adoption movers

_Real-world usage rank moves (OpenRouter + HuggingFace), as of `2026-07-21` — a separate vintage from the movements above. 145 of 370 tracked models moved past the noise floor._

- **qwen3next80ba3binstruct** (Qwen (Alibaba)) — ▲ rising · usage pct 0.90 · Δ +0.55
  - _qwen3next80ba3binstruct adoption rising — evaluate for adoption_
- **devstralsmall** (Mistral AI) — ▼ falling · usage pct 0.36 · Δ -0.34
  - _devstralsmall adoption falling — deprioritize / monitor_
- **mistralsmall** (Mistral AI) — ▲ rising · usage pct 0.87 · Δ +0.32
  - _mistralsmall adoption rising — evaluate for adoption_
- **gpt52pro** (OpenAI) — ▼ falling · usage pct 0.51 · Δ -0.28
  - _gpt52pro adoption falling — deprioritize / monitor_
- **gemma34bit** (Google DeepMind) — ▲ rising · usage pct 0.80 · Δ +0.27
  - _gemma34bit adoption rising — evaluate for adoption_
- **devstral** (Mistral AI) — ▼ falling · usage pct 0.75 · Δ -0.23
  - _devstral adoption falling — deprioritize / monitor_
- **qwen3vl32binstruct** (Qwen (Alibaba)) — ▲ rising · usage pct 0.85 · Δ +0.21
  - _qwen3vl32binstruct adoption rising — evaluate for adoption_
- **gpt51codexmax** (OpenAI) — ▼ falling · usage pct 0.65 · Δ -0.20
  - _gpt51codexmax adoption falling — deprioritize / monitor_
- **llama323binstruct** (Meta AI / FAIR) — ▼ falling · usage pct 0.69 · Δ -0.20
  - _llama323binstruct adoption falling — deprioritize / monitor_
- **qwen25coder32binstruct** (Qwen (Alibaba)) — ▼ falling · usage pct 0.52 · Δ -0.20
  - _qwen25coder32binstruct adoption falling — deprioritize / monitor_
- **deepseekr1distillllama70b** (DeepSeek) — ▼ falling · usage pct 0.57 · Δ -0.18
  - _deepseekr1distillllama70b adoption falling — deprioritize / monitor_
- **qwen3vl235ba22bthinking** (Qwen (Alibaba)) — ▼ falling · usage pct 0.67 · Δ -0.18
  - _qwen3vl235ba22bthinking adoption falling — deprioritize / monitor_
- **codestral** (Mistral AI) — ▼ falling · usage pct 0.67 · Δ -0.18
  - _codestral adoption falling — deprioritize / monitor_
- **gpt5chat** (OpenAI) — ▼ falling · usage pct 0.72 · Δ -0.18
  - _gpt5chat adoption falling — deprioritize / monitor_
- **qwen3next80ba3bthinking** (Qwen (Alibaba)) — ▼ falling · usage pct 0.65 · Δ -0.18
  - _qwen3next80ba3bthinking adoption falling — deprioritize / monitor_
- **grok4** (xAI) — ▼ falling · usage pct 0.70 · Δ -0.17
  - _grok4 adoption falling — deprioritize / monitor_
- **mistralembed** (Mistral AI) — ▲ rising · usage pct 0.85 · Δ +0.17
  - _mistralembed adoption rising — evaluate for adoption_
- **claude35sonnet** (Anthropic) — ▼ falling · usage pct 0.69 · Δ -0.17
  - _claude35sonnet adoption falling — deprioritize / monitor_
- **mixtral-8x7b-instruct** (Mistral AI) — ▼ falling · usage pct 0.59 · Δ -0.17
  - _mixtral-8x7b-instruct adoption falling — deprioritize / monitor_
- **gpt51codex** (OpenAI) — ▼ falling · usage pct 0.70 · Δ -0.17
  - _gpt51codex adoption falling — deprioritize / monitor_
- **mistralsmallcreative** (Mistral AI) — ▼ falling · usage pct 0.67 · Δ -0.17
  - _mistralsmallcreative adoption falling — deprioritize / monitor_
- **gpt52codex** (OpenAI) — ▼ falling · usage pct 0.71 · Δ -0.16
  - _gpt52codex adoption falling — deprioritize / monitor_
- **llama38binstruct** (Meta AI / FAIR) — ▼ falling · usage pct 0.62 · Δ -0.16
  - _llama38binstruct adoption falling — deprioritize / monitor_
- **llama3211bvisioninstruct** (Meta AI / FAIR) — ▼ falling · usage pct 0.65 · Δ -0.16
  - _llama3211bvisioninstruct adoption falling — deprioritize / monitor_
- **gemini20flashthinkingexp** (Google DeepMind) — ▼ falling · usage pct 0.66 · Δ -0.15
  - _gemini20flashthinkingexp adoption falling — deprioritize / monitor_
- **claude37sonnet** (Anthropic) — ▼ falling · usage pct 0.66 · Δ -0.15
  - _claude37sonnet adoption falling — deprioritize / monitor_
- **grok3mini** (xAI) — ▼ falling · usage pct 0.74 · Δ -0.15
  - _grok3mini adoption falling — deprioritize / monitor_
- **gemini20flashlitepreview** (Google DeepMind) — ▼ falling · usage pct 0.66 · Δ -0.15
  - _gemini20flashlitepreview adoption falling — deprioritize / monitor_
- **gemini25proexp** (Google DeepMind) — ▼ falling · usage pct 0.76 · Δ -0.15
  - _gemini25proexp adoption falling — deprioritize / monitor_
- **gemini25flashlitepreview** (Google DeepMind) — ▼ falling · usage pct 0.66 · Δ -0.15
  - _gemini25flashlitepreview adoption falling — deprioritize / monitor_
- **o3pro** (OpenAI) — ▲ rising · usage pct 0.43 · Δ +0.14
  - _o3pro adoption rising — evaluate for adoption_
- **llama370binstruct** (Meta AI / FAIR) — ▼ falling · usage pct 0.53 · Δ -0.14
  - _llama370binstruct adoption falling — deprioritize / monitor_
- **ministral3b** (Mistral AI) — ▼ falling · usage pct 0.73 · Δ -0.14
  - _ministral3b adoption falling — deprioritize / monitor_
- **deepseekv32speciale** (DeepSeek) — ▼ falling · usage pct 0.64 · Δ -0.14
  - _deepseekv32speciale adoption falling — deprioritize / monitor_
- **tongyideepresearch30ba3b** (Qwen (Alibaba)) — ▼ falling · usage pct 0.64 · Δ -0.14
  - _tongyideepresearch30ba3b adoption falling — deprioritize / monitor_
- **gpt4turbo** (OpenAI) — ▼ falling · usage pct 0.54 · Δ -0.14
  - _gpt4turbo adoption falling — deprioritize / monitor_
- **o4mini** (OpenAI) — ▲ rising · usage pct 0.87 · Δ +0.14
  - _o4mini adoption rising — evaluate for adoption_
- **gemini25flashpreview** (Google DeepMind) — ▼ falling · usage pct 0.63 · Δ -0.14
  - _gemini25flashpreview adoption falling — deprioritize / monitor_
- **gemma29bit** (Google DeepMind) — ▼ falling · usage pct 0.62 · Δ -0.14
  - _gemma29bit adoption falling — deprioritize / monitor_
- **deepseekr1distillqwen32b** (DeepSeek) — ▼ falling · usage pct 0.51 · Δ -0.14
  - _deepseekr1distillqwen32b adoption falling — deprioritize / monitor_
- **mistraltiny** (Mistral AI) — ▼ falling · usage pct 0.63 · Δ -0.14
  - _mistraltiny adoption falling — deprioritize / monitor_
- **chatgpt4olatest** (OpenAI) — ▼ falling · usage pct 0.62 · Δ -0.13
  - _chatgpt4olatest adoption falling — deprioritize / monitor_
- **qwen25vl32binstruct** (Qwen (Alibaba)) — ▼ falling · usage pct 0.62 · Δ -0.13
  - _qwen25vl32binstruct adoption falling — deprioritize / monitor_
- **gemini25flashpreview09** (Google DeepMind) — ▼ falling · usage pct 0.81 · Δ -0.13
  - _gemini25flashpreview09 adoption falling — deprioritize / monitor_
- **grok3** (xAI) — ▼ falling · usage pct 0.61 · Δ -0.13
  - _grok3 adoption falling — deprioritize / monitor_
- **gemini20flashlite001** (Google DeepMind) — ▼ falling · usage pct 0.82 · Δ -0.13
  - _gemini20flashlite001 adoption falling — deprioritize / monitor_
- **gemini20flashexp** (Google DeepMind) — ▼ falling · usage pct 0.62 · Δ -0.13
  - _gemini20flashexp adoption falling — deprioritize / monitor_
- **geminiflash15** (Google DeepMind) — ▼ falling · usage pct 0.61 · Δ -0.12
  - _geminiflash15 adoption falling — deprioritize / monitor_
- **o1pro** (OpenAI) — ▲ rising · usage pct 0.34 · Δ +0.12
  - _o1pro adoption rising — evaluate for adoption_
- **gpt52chat** (OpenAI) — ▼ falling · usage pct 0.76 · Δ -0.12
  - _gpt52chat adoption falling — deprioritize / monitor_
- **mistralsaba** (Mistral AI) — ▲ rising · usage pct 0.50 · Δ +0.12
  - _mistralsaba adoption rising — evaluate for adoption_
- **qwen2vl72binstruct** (Qwen (Alibaba)) — ▼ falling · usage pct 0.60 · Δ -0.12
  - _qwen2vl72binstruct adoption falling — deprioritize / monitor_
- **qwen330ba3bthinking** (Qwen (Alibaba)) — ▼ falling · usage pct 0.72 · Δ -0.12
  - _qwen330ba3bthinking adoption falling — deprioritize / monitor_
- **qwq32b** (Qwen (Alibaba)) — ▼ falling · usage pct 0.60 · Δ -0.12
  - _qwq32b adoption falling — deprioritize / monitor_
- **qwen314b** (Qwen (Alibaba)) — ▼ falling · usage pct 0.74 · Δ -0.12
  - _qwen314b adoption falling — deprioritize / monitor_
- **gemini3proimagepreview** (Google DeepMind) — ▼ falling · usage pct 0.72 · Δ -0.12
  - _gemini3proimagepreview adoption falling — deprioritize / monitor_
- **claude45opus** (Anthropic) — ▼ falling · usage pct 0.88 · Δ -0.12
  - _claude45opus adoption falling — deprioritize / monitor_
- **mistral-7b-instruct** (Mistral AI) — ▼ falling · usage pct 0.73 · Δ -0.12
  - _mistral-7b-instruct adoption falling — deprioritize / monitor_
- **gpt41106preview** (OpenAI) — ▼ falling · usage pct 0.50 · Δ -0.11
  - _gpt41106preview adoption falling — deprioritize / monitor_
- **qwenturbo** (Qwen (Alibaba)) — ▼ falling · usage pct 0.59 · Δ -0.11
  - _qwenturbo adoption falling — deprioritize / monitor_
- **o4minihigh** (OpenAI) — ▼ falling · usage pct 0.58 · Δ -0.11
  - _o4minihigh adoption falling — deprioritize / monitor_
- **claude3opus** (Anthropic) — ▼ falling · usage pct 0.49 · Δ -0.11
  - _claude3opus adoption falling — deprioritize / monitor_
- **pixtral12b** (Mistral AI) — ▼ falling · usage pct 0.49 · Δ -0.11
  - _pixtral12b adoption falling — deprioritize / monitor_
- **gemini25flashimagepreview** (Google DeepMind) — ▼ falling · usage pct 0.57 · Δ -0.11
  - _gemini25flashimagepreview adoption falling — deprioritize / monitor_
- **deepseekproverv2** (DeepSeek) — ▼ falling · usage pct 0.57 · Δ -0.11
  - _deepseekproverv2 adoption falling — deprioritize / monitor_
- **grok3minibeta** (xAI) — ▼ falling · usage pct 0.57 · Δ -0.11
  - _grok3minibeta adoption falling — deprioritize / monitor_
- **llama31405binstruct** (Meta AI / FAIR) — ▼ falling · usage pct 0.59 · Δ -0.11
  - _llama31405binstruct adoption falling — deprioritize / monitor_
- **qwen34b** (Qwen (Alibaba)) — ▼ falling · usage pct 0.50 · Δ -0.11
  - _qwen34b adoption falling — deprioritize / monitor_
- **llama3290bvisioninstruct** (Meta AI / FAIR) — ▼ falling · usage pct 0.55 · Δ -0.11
  - _llama3290bvisioninstruct adoption falling — deprioritize / monitor_
- **llamaguard38b** (Meta AI / FAIR) — ▼ falling · usage pct 0.52 · Δ -0.11
  - _llamaguard38b adoption falling — deprioritize / monitor_
- **qwen2vl7binstruct** (Qwen (Alibaba)) — ▼ falling · usage pct 0.52 · Δ -0.11
  - _qwen2vl7binstruct adoption falling — deprioritize / monitor_
- **deepseekr10528qwen38b** (DeepSeek) — ▼ falling · usage pct 0.57 · Δ -0.11
  - _deepseekr10528qwen38b adoption falling — deprioritize / monitor_
- **grok3beta** (xAI) — ▼ falling · usage pct 0.52 · Δ -0.11
  - _grok3beta adoption falling — deprioritize / monitor_
- **gemini25flashlitepreview09** (Google DeepMind) — ▼ falling · usage pct 0.84 · Δ -0.11
  - _gemini25flashlitepreview09 adoption falling — deprioritize / monitor_
- **deepseekr1zero** (DeepSeek) — ▼ falling · usage pct 0.49 · Δ -0.11
  - _deepseekr1zero adoption falling — deprioritize / monitor_
- **qwenvlmax** (Qwen (Alibaba)) — ▼ falling · usage pct 0.49 · Δ -0.11
  - _qwenvlmax adoption falling — deprioritize / monitor_
- **mistralmedium31** (Mistral AI) — ▼ falling · usage pct 0.74 · Δ -0.11
  - _mistralmedium31 adoption falling — deprioritize / monitor_
- **qwen330ba3b** (Qwen (Alibaba)) — ▼ falling · usage pct 0.77 · Δ -0.11
  - _qwen330ba3b adoption falling — deprioritize / monitor_
- **claude41opus** (Anthropic) — ▼ falling · usage pct 0.64 · Δ -0.11
  - _claude41opus adoption falling — deprioritize / monitor_
- **qwenmax** (Qwen (Alibaba)) — ▼ falling · usage pct 0.48 · Δ -0.11
  - _qwenmax adoption falling — deprioritize / monitor_
- **gpt35turboinstruct** (OpenAI) — ▲ rising · usage pct 0.44 · Δ +0.11
  - _gpt35turboinstruct adoption rising — evaluate for adoption_
- **o3minihigh** (OpenAI) — ▼ falling · usage pct 0.49 · Δ -0.11
  - _o3minihigh adoption falling — deprioritize / monitor_
- **gemini25propreview** (Google DeepMind) — ▼ falling · usage pct 0.49 · Δ -0.10
  - _gemini25propreview adoption falling — deprioritize / monitor_
- **geminiexp** (Google DeepMind) — ▼ falling · usage pct 0.48 · Δ -0.10
  - _geminiexp adoption falling — deprioritize / monitor_
- **qwen25coder7binstruct** (Qwen (Alibaba)) — ▼ falling · usage pct 0.47 · Δ -0.10
  - _qwen25coder7binstruct adoption falling — deprioritize / monitor_
- **claude35haiku** (Anthropic) — ▼ falling · usage pct 0.79 · Δ -0.10
  - _claude35haiku adoption falling — deprioritize / monitor_
- **mistralmedium3** (Mistral AI) — ▼ falling · usage pct 0.68 · Δ -0.10
  - _mistralmedium3 adoption falling — deprioritize / monitor_
- **geminipro15** (Google DeepMind) — ▼ falling · usage pct 0.47 · Δ -0.10
  - _geminipro15 adoption falling — deprioritize / monitor_
- **geminiflash158b** (Google DeepMind) — ▼ falling · usage pct 0.47 · Δ -0.09
  - _geminiflash158b adoption falling — deprioritize / monitor_
- **gptoss20b** (OpenAI) — ▼ falling · usage pct 0.86 · Δ -0.09
  - _gptoss20b adoption falling — deprioritize / monitor_
- **grok4fast** (xAI) — ▼ falling · usage pct 0.88 · Δ -0.09
  - _grok4fast adoption falling — deprioritize / monitor_
- **qwen3vl8bthinking** (Qwen (Alibaba)) — ▼ falling · usage pct 0.58 · Δ -0.09
  - _qwen3vl8bthinking adoption falling — deprioritize / monitor_
- **qwenplus** (Qwen (Alibaba)) — ▲ rising · usage pct 0.72 · Δ +0.09
  - _qwenplus adoption rising — evaluate for adoption_
- **gpt5pro** (OpenAI) — ▼ falling · usage pct 0.46 · Δ -0.09
  - _gpt5pro adoption falling — deprioritize / monitor_
- **gemini20proexp** (Google DeepMind) — ▼ falling · usage pct 0.46 · Δ -0.09
  - _gemini20proexp adoption falling — deprioritize / monitor_
- **geminipro** (Google DeepMind) — ▼ falling · usage pct 0.46 · Δ -0.09
  - _geminipro adoption falling — deprioritize / monitor_
- **qwen3vl235ba22binstruct** (Qwen (Alibaba)) — ▼ falling · usage pct 0.85 · Δ -0.08
  - _qwen3vl235ba22binstruct adoption falling — deprioritize / monitor_
- **deepseekr1distillqwen14b** (DeepSeek) — ▼ falling · usage pct 0.45 · Δ -0.08
  - _deepseekr1distillqwen14b adoption falling — deprioritize / monitor_
- **codexmini** (OpenAI) — ▼ falling · usage pct 0.45 · Δ -0.08
  - _codexmini adoption falling — deprioritize / monitor_
- **geminiflash8b15exp** (Google DeepMind) — ▼ falling · usage pct 0.44 · Δ -0.08
  - _geminiflash8b15exp adoption falling — deprioritize / monitor_
- **mistralsmall3124binstruct** (Mistral AI) — ▼ falling · usage pct 0.65 · Δ -0.08
  - _mistralsmall3124binstruct adoption falling — deprioritize / monitor_
- **gemini20flash001** (Google DeepMind) — ▼ falling · usage pct 0.90 · Δ -0.08
  - _gemini20flash001 adoption falling — deprioritize / monitor_
- **gptosssafeguard20b** (OpenAI) — ▼ falling · usage pct 0.81 · Δ -0.08
  - _gptosssafeguard20b adoption falling — deprioritize / monitor_
- **gemini3propreview** (Google DeepMind) — ▼ falling · usage pct 0.91 · Δ -0.08
  - _gemini3propreview adoption falling — deprioritize / monitor_
- **o3mini** (OpenAI) — ▲ rising · usage pct 0.79 · Δ +0.08
  - _o3mini adoption rising — evaluate for adoption_
- **mistralsmall24binstruct** (Mistral AI) — ▼ falling · usage pct 0.83 · Δ -0.08
  - _mistralsmall24binstruct adoption falling — deprioritize / monitor_
- **gpt5codex** (OpenAI) — ▼ falling · usage pct 0.71 · Δ -0.07
  - _gpt5codex adoption falling — deprioritize / monitor_
- **qwen2532binstruct** (Qwen (Alibaba)) — ▼ falling · usage pct 0.44 · Δ -0.07
  - _qwen2532binstruct adoption falling — deprioritize / monitor_
- **gemma3ne2bit** (Google DeepMind) — ▼ falling · usage pct 0.43 · Δ -0.07
  - _gemma3ne2bit adoption falling — deprioritize / monitor_
- **codestralembed** (Mistral AI) — ▲ rising · usage pct 0.73 · Δ +0.07
  - _codestralembed adoption rising — evaluate for adoption_
- **claude3sonnet** (Anthropic) — ▼ falling · usage pct 0.42 · Δ -0.07
  - _claude3sonnet adoption falling — deprioritize / monitor_
- **qvq72bpreview** (Qwen (Alibaba)) — ▼ falling · usage pct 0.43 · Δ -0.07
  - _qvq72bpreview adoption falling — deprioritize / monitor_
- **mistral7binstructv02** (Mistral AI) — ▼ falling · usage pct 0.44 · Δ -0.07
  - _mistral7binstructv02 adoption falling — deprioritize / monitor_
- **grok2** (xAI) — ▼ falling · usage pct 0.42 · Δ -0.07
  - _grok2 adoption falling — deprioritize / monitor_
- **grok41fast** (xAI) — ▼ falling · usage pct 0.92 · Δ -0.07
  - _grok41fast adoption falling — deprioritize / monitor_
- **qwenvlplus** (Qwen (Alibaba)) — ▼ falling · usage pct 0.41 · Δ -0.07
  - _qwenvlplus adoption falling — deprioritize / monitor_
- **deepseek-r1** (DeepSeek) — ▼ falling · usage pct 0.92 · Δ -0.07
  - _deepseek-r1 adoption falling — deprioritize / monitor_
- **gemma-2-27b-it** (Google DeepMind) — ▲ rising · usage pct 0.34 · Δ +0.07
  - _gemma-2-27b-it adoption rising — evaluate for adoption_
- **claude4sonnet** (Anthropic) — ▼ falling · usage pct 0.89 · Δ -0.07
  - _claude4sonnet adoption falling — deprioritize / monitor_
- **gpt4turbopreview** (OpenAI) — ▼ falling · usage pct 0.40 · Δ -0.07
  - _gpt4turbopreview adoption falling — deprioritize / monitor_
- **pixtrallarge** (Mistral AI) — ▼ falling · usage pct 0.40 · Δ -0.07
  - _pixtrallarge adoption falling — deprioritize / monitor_
- **gpt35turbo16k** (OpenAI) — ▼ falling · usage pct 0.42 · Δ -0.07
  - _gpt35turbo16k adoption falling — deprioritize / monitor_
- **claude45sonnet** (Anthropic) — ▼ falling · usage pct 0.93 · Δ -0.06
  - _claude45sonnet adoption falling — deprioritize / monitor_
- **qwen3coderflash** (Qwen (Alibaba)) — ▲ rising · usage pct 0.74 · Δ +0.06
  - _qwen3coderflash adoption rising — evaluate for adoption_
- **claudeinstant1** (Anthropic) — ▼ falling · usage pct 0.41 · Δ -0.06
  - _claudeinstant1 adoption falling — deprioritize / monitor_
- **magistralmedium** (Mistral AI) — ▼ falling · usage pct 0.40 · Δ -0.06
  - _magistralmedium adoption falling — deprioritize / monitor_
- **devstralmedium** (Mistral AI) — ▼ falling · usage pct 0.41 · Δ -0.06
  - _devstralmedium adoption falling — deprioritize / monitor_
- **o4minideepresearch** (OpenAI) — ▼ falling · usage pct 0.51 · Δ -0.06
  - _o4minideepresearch adoption falling — deprioritize / monitor_
- **grok2vision** (xAI) — ▼ falling · usage pct 0.39 · Δ -0.06
  - _grok2vision adoption falling — deprioritize / monitor_
- **magistralsmall** (Mistral AI) — ▼ falling · usage pct 0.39 · Δ -0.06
  - _magistralsmall adoption falling — deprioritize / monitor_
- **textembeddingada002** (OpenAI) — ▼ falling · usage pct 0.71 · Δ -0.06
  - _textembeddingada002 adoption falling — deprioritize / monitor_
- **grokcodefast1** (xAI) — ▼ falling · usage pct 0.93 · Δ -0.06
  - _grokcodefast1 adoption falling — deprioritize / monitor_
- **voxtralsmall24b** (Mistral AI) — ▲ rising · usage pct 0.58 · Δ +0.06
  - _voxtralsmall24b adoption rising — evaluate for adoption_
- **deepseekv32exp** (DeepSeek) — ▼ falling · usage pct 0.86 · Δ -0.06
  - _deepseekv32exp adoption falling — deprioritize / monitor_
- **mistral7binstructv01** (Mistral AI) — ▼ falling · usage pct 0.37 · Δ -0.06
  - _mistral7binstructv01 adoption falling — deprioritize / monitor_
- **llama-3.3-70b-instruct** (Meta AI / FAIR) — ▲ rising · usage pct 0.63 · Δ +0.05
  - _llama-3.3-70b-instruct adoption rising — evaluate for adoption_
- **geminiprovision** (Google DeepMind) — ▼ falling · usage pct 0.38 · Δ -0.05
  - _geminiprovision adoption falling — deprioritize / monitor_
- **llama4scout17b16einstruct** (Meta AI / FAIR) — ▼ falling · usage pct 0.84 · Δ -0.05
  - _llama4scout17b16einstruct adoption falling — deprioritize / monitor_
- **llama338binstruct** (Meta AI / FAIR) — ▼ falling · usage pct 0.37 · Δ -0.05
  - _llama338binstruct adoption falling — deprioritize / monitor_
- **textembedding3large** (OpenAI) — ▲ rising · usage pct 0.87 · Δ +0.05
  - _textembedding3large adoption rising — evaluate for adoption_
- **qwen2.5-72b-instruct** (Qwen (Alibaba)) — ▼ falling · usage pct 0.51 · Δ -0.05
  - _qwen2.5-72b-instruct adoption falling — deprioritize / monitor_
- **gpt45preview** (OpenAI) — • flat · usage pct 0.36 · Δ -0.05
  - _gpt45preview adoption steady_
- **o1mini** (OpenAI) — • flat · usage pct 0.36 · Δ -0.05
  - _o1mini adoption steady_
- **grok2mini** (xAI) — • flat · usage pct 0.35 · Δ -0.05
  - _grok2mini adoption steady_
- **claudeinstantv1** (Anthropic) — • flat · usage pct 0.34 · Δ -0.05
  - _claudeinstantv1 adoption steady_

## Appendix — movements (citation-burst detector)

> ⚠️ **Backtest demonstration, not a live feed.** Every movement below was surfaced by replaying the 2023–24 citation record through the detector (channel `s2`). It shows what the system *would* have flagged in-window; the insights are real but historical.

**15 of 27** movements cleared the materiality bar (persona score ≥ 3); the rest are tracked but withheld as noise.

### 1. Autonomous agent frameworks  ·  4/5 · adopt

_MOVEMENT · 6 papers_

**Why it matters.** The team could adopt CodeAct's executable-code action space via its open-source CodeActAgent (trained on 7k trajectories) to build more reliable tool-composing research assistants, and use the Agent-as-a-Judge framework to evaluate their own agent pipelines against LLM-as-a-Judge baselines. The CodeAct contribution explicitly cites an open-source agent and released training trajectories, and the Agent-as-a-Judge claim provides a directly usable evaluation method, while the generative-search-engine audit (51.5% citation support) offers concrete guidance for extraction/citation tooling.

_What it is._ This research builds LLM agents that plan, act, and reason through unified action spaces—executable code, tool composition, and 3D embodied interfaces—while automating workflow design and using agents themselves to evaluate other agents. It is surging because these frameworks show agents can dynamically adjust to environment feedback, discover their own optimized workflows, and judge peer systems as well as humans, moving agents from hand-crafted prompts toward self-directed, general-purpose operation.

**Evidence** (verbatim, grounded against source):
- **[contribution]** The paper introduces a plug-and-play compositional reasoning framework that augments LLMs with a diverse set of tools via an LLM-based planner that synthesizes natural-language-like programs to solve complex multi-modal reasoning tasks.
  > we introduce , a plug-and-play compositional reasoning framework that leverages LLMs to synthesize programs and compose various tools for a wide range of tasks.
  — Chameleon: Plug-and-Play Compositional Reasoning with Large Language Models (arXiv:2304.09842)
- **[contribution]** A human evaluation audit of four popular generative search engines finds they frequently produce unsupported statements and inaccurate citations, with only 51.5% of sentences fully supported by citations and 74.5% of citations actually supporting their statements.
  > on average, a mere 51.5% of generated sentences are fully supported by citations and only 74.5% of citations support their associated sentence
  — Evaluating Verifiability in Generative Search Engines (arXiv:2304.09848)
- **[contribution]** The paper introduces an embodied multi-modal generalist agent that can perceive, ground, reason, plan, and act in the 3D world using a unified task interface, model architecture, and objective.
  > an embodied multi-modal generalist agent that excels in perceiving, grounding, reasoning, planning, and acting in the 3D world
  — An Embodied Generalist Agent in 3D World (arXiv:2311.12871)
- **[contribution]** The paper proposes CodeAct, a framework where LLM agents produce executable Python code as a unified action space, and shows this outperforms text/JSON action formats, motivating the creation of an open-source CodeActAgent trained on 7k multi-turn interaction trajectories.
  > This work proposes to use executable Python code to consolidate LLM agents' actions into a unified action space (CodeAct).
  — Executable Code Actions Elicit Better LLM Agents (arXiv:2402.01030)

### 2. Reward modeling and preference alignment  ·  4/5 · adopt

_MOVEMENT · 5 papers_

**Why it matters.** The team could adopt DPO as a simpler classification-loss alternative to full RLHF for aligning their in-house research assistants, and drop in the released Skywork-Reward-Gemma-27B model (top RewardBench) for scoring or ranking outputs. These are supported by the DPO contribution/method claims (no reward model, no sampling, minimal tuning) and the Skywork-Reward claim naming a released, benchmark-leading model with a curated 80K dataset.

_What it is._ This research improves how language and vision-language models are aligned to human preferences, spanning direct preference optimization that skips separate reward models, denser reward signals via attention-based credit assignment, self-rewarding methods that calibrate on visual constraints, and data-centric curation of preference datasets. It is surging because teams are finding cheaper and more reliable alternatives to full RLHF—simpler classification losses, free reward densification, and higher-quality curated data—alongside broader sociotechnical frameworks for evaluating whether aligned systems are actually safe in use.

**Evidence** (verbatim, grounded against source):
- **[contribution]** The paper introduces Direct Preference Optimization (DPO), a method that optimizes the standard RLHF objective exactly using a simple classification loss, avoiding reward modeling and reinforcement learning.
  > we leverage a mapping between reward functions and optimal policies to show that this constrained reward maximization problem can be optimized exactly with a single stage of policy training, essentially solving a classification problem on the human preference data.
  — Direct Preference Optimization: Your Language Model is Secretly a Reward Model (arXiv:2305.18290)
- **[contribution]** The paper proposes a three-layered sociotechnical framework for evaluating the safety of generative AI systems, extending beyond capability evaluation to include human interaction and systemic impact layers, and pairs this with an empirical survey of the current safety evaluation landscape.
  > In this paper, we make two main contributions: a sociotechnical framework for safety evaluation and an empirical assessment of the current safety evaluation landscape.
  — Sociotechnical Safety Evaluation of Generative AI Systems (arXiv:2310.11986)
- **[contribution]** The paper introduces Attention Based Credit (ABC), a method that uses the reward model's attention map to redistribute its scalar reward across all tokens of an LLM completion, densifying the reward signal for RLHF training at no extra computational cost.
  > We use these attention weights to redistribute the reward along the whole completion, effectively densifying the signal and highlighting the most important tokens, all without incurring extra computational cost or requiring any additional modelling.
  — Dense Reward for Free in Reinforcement Learning from Human Feedback (arXiv:2402.00782)
- **[contribution]** The paper proposes Calibrated Self-Rewarding (CSR), a self-improvement approach for vision-language models that incorporates visual constraints into the self-rewarding preference optimization process to improve modality alignment and reduce hallucination.
  > The primary contribution of this paper is , a novel calibrated self-rewarding paradigm for improving modality alignment in LVLMs.
  — Calibrated Self-Rewarding Vision Language Models (arXiv:2405.14622)

### 3. Scaling reasoning at inference time  ·  4/5 · adopt

_MOVEMENT · 5 papers_

**Why it matters.** The team can immediately apply prompt-level techniques—Progressive-Hint Prompting, lengthened chain-of-thought steps, and compute-optimal test-time sampling—to their research assistant and extraction pipelines without training, and can run the openly available DeepSeekMath 7B weights for verification-heavy tasks. The PHP claim shows a 4.2% GSM8K gain with an API model, the compute-optimal claim reports over 4x efficiency versus best-of-N, and DeepSeekMath 7B is a released open model reaching 51.7% on MATH, all deployable now.

_What it is._ This research improves LLM reasoning by spending more compute at inference — iteratively refining answers with self-generated hints, lengthening chain-of-thought steps, sampling many candidates, and training step-level reward models to verify each reasoning step. It is surging because papers now show that adaptively allocating test-time compute can beat scaling model parameters (over 4x more efficient than best-of-N) and lift open models like DeepSeekMath 7B to near GPT-4-level math accuracy.

**Evidence** (verbatim, grounded against source):
- **[contribution]** The paper introduces Progressive-Hint Prompting (PHP), a method that uses previously generated LLM answers as hints in repeated interactions to progressively guide the model toward correct answers, improving reasoning performance.
  > This paper proposes a new prompting method, named Progressive-Hint Prompting (PHP), that enables automatic multiple interactions between users and LLMs by using previously generated answers as hints to progressively guide toward the correct answers.
  — Progressive-Hint Prompting Improves Reasoning in Large Language Models (arXiv:2304.09797)
- **[contribution]** Process supervision (step-level feedback) trains significantly more reliable reward models than outcome supervision, achieving a state-of-the-art 78.2% solve rate on a representative subset of the MATH test set.
  > We show that process supervision can train much more reliable reward models than outcome supervision. We use our state-of-the-art PRM to solve 78.2% of problems from a representative subset of the MATH test set.
  — Let's Verify Step by Step (arXiv:2305.20050)
- **[contribution]** The paper shows that lengthening the reasoning steps in Chain-of-Thought prompts, without adding new information, substantially improves LLMs' reasoning performance, while shortening steps degrades it.
  > lengthening the reasoning steps in prompts, even without adding new information into the prompt, considerably enhances LLMs' reasoning abilities across multiple datasets
  — The Impact of Reasoning Step Length on Large Language Models (arXiv:2401.04925)
- **[contribution]** DeepSeekMath 7B, continued-pretrained from DeepSeek-Coder-Base-v1.5 7B on 120B math-related tokens, achieves 51.7% on the competition-level MATH benchmark without external tools or voting, approaching the performance of Gemini-Ultra and GPT-4.
  > 7B has achieved an impressive score of 51.7% on the competition-level MATH benchmark without relying on external toolkits and voting techniques, approaching the performance level of Gemini-Ultra and GPT-4.
  — DeepSeekMath: Pushing the Limits of Mathematical Reasoning in Open Language Models (arXiv:2402.03300)

### 4. LLM inference cost reduction  ·  4/5 · adopt

_MOVEMENT · 3 papers_

**Why it matters.** The team could deploy speculative sampling to get 2-2.5x decoding speedups on their research assistants and extraction pipelines without retraining or altering output distributions, and apply SpinQuant 4-bit quantization to shrink serving costs while preserving near-full-precision accuracy. These are supported by the speculative sampling contribution (2-2.5x speedup on 70B Chinchilla with no quality loss, no target model changes) and SpinQuant's contribution (2.9-point gap on LLaMA-2 7B, beating LLM-QAT and SmoothQuant), both directly usable inference-time methods rather than training-scale efforts like BitNet.

_What it is._ This research cuts the latency, memory, and energy cost of running large language models through techniques like speculative sampling with draft models, ternary 1-bit weight formats, and learned-rotation 4-bit quantization that preserve output quality. It is surging because these methods deliver 2-2.5x decoding speedups and near-full-precision accuracy at drastically lower resource use, easing the memory and inter-chip bottlenecks that limit deployment.

**Evidence** (verbatim, grounded against source):
- **[contribution]** The paper introduces speculative sampling, an algorithm that accelerates transformer decoding by generating multiple tokens per target model call using a draft model and modified rejection sampling, without altering the target model or its output distribution.
  > We present speculative sampling, an algorithm for accelerating transformer decoding by enabling the generation of multiple tokens from each transformer call.
  — Accelerating Large Language Model Decoding with Speculative Sampling (arXiv:2302.01318)
- **[contribution]** The paper introduces BitNet b1.58, a 1-bit LLM variant where every weight is ternary (-1, 0, 1), which matches full-precision Transformer LLMs of the same size and training tokens in perplexity and task performance while being far more cost-effective in latency, memory, throughput, and energy.
  > It matches the full-precision (i.e., FP16 or BF16) Transformer LLM with the same model size and training tokens in terms of both perplexity and end-task performance, while being significantly more cost-effective in terms of latency, memory, throughput, and energy consumption.
  — The Era of 1-bit LLMs: All Large Language Models are in 1.58 Bits (arXiv:2402.17764)
- **[contribution]** SpinQuant is a new quantization method that uses learned rotation matrices to remove outliers in LLM weights and activations, substantially closing the accuracy gap between 4-bit quantized and full-precision models.
  > we propose SpinQuant, a novel approach that incorporates learned rotation matrices for optimal quantized network accuracy.
  — SpinQuant: LLM quantization with learned rotations (arXiv:2405.16406)
- **[novelty]** The authors claim this defines a new scaling law and training recipe for LLMs, and enables a fundamentally new computation paradigm requiring specialized hardware.
  > More profoundly, the 1.58-bit LLM defines a new scaling law and recipe for training new generations of LLMs that are both high-performance and cost-effective. Furthermore, it enables a new computation paradigm and opens the door for designing specific hardware optimized for 1-bit LLMs.
  — The Era of 1-bit LLMs: All Large Language Models are in 1.58 Bits (arXiv:2402.17764)

### 5. Benchmarking LLM knowledge conflicts  ·  4/5 · adopt

_SIGNAL · 1 paper_

**Why it matters.** The team could pip-install the released benchmark package to evaluate their RAG and research-assistant models against knowledge-conflict failures (misinformation, temporal, semantic), directly probing how retrieved-versus-embedded knowledge conflicts degrade extraction and QA reliability. The [deployment] claim confirms a released Python package automating data loading and evaluation, and the [resource] claims (7.4M claim-evidence, 553K QA pairs) plus [result] (twelve models across four families) show it is immediately runnable on typical LLM tooling.

_What it is._ This research builds large-scale benchmarks that systematically test how LLMs handle conflicts between retrieved knowledge, embedded knowledge, and their interaction, spanning millions of claim-evidence and QA pairs across misinformation, temporal, and semantic conflict types. It is gaining traction because prior datasets only examined embedded-versus-retrieved conflicts, and a packaged, automated benchmark now lets teams evaluate many model families on this failure mode at scale.

**Evidence** (verbatim, grounded against source):
- **[contribution]** The paper introduces ConflictBank, the first comprehensive benchmark for systematically evaluating knowledge conflicts in LLMs across retrieved knowledge, embedded knowledge, and their interplay.
  > we present ConflictBank, the first comprehensive benchmark developed to systematically evaluate knowledge conflicts from three aspects: (i) conflicts encountered in retrieved knowledge, (ii) conflicts within the models' encoded knowledge, and (iii) the interplay between these conflict forms.
  — ConflictBank: A Benchmark for Evaluating the Influence of Knowledge Conflicts in LLM (arXiv:2408.12076)
- **[novelty]** Unlike prior datasets that only studied conflicts between embedded and retrieved knowledge, ConflictBank uniquely enables systematic evaluation of retrieved, embedded, and interacting conflicts.
  > Unlike the previous datasets, ConflictBank can be employed to systematically evaluate the effects of knowledge conflict in retrieved knowledge, embedded knowledge, and their interactions.
  — ConflictBank: A Benchmark for Evaluating the Influence of Knowledge Conflicts in LLM (arXiv:2408.12076)
- **[method]** The benchmark categorizes knowledge conflicts into three causes: misinformation, temporal, and semantic conflicts.
  > This benchmark covers three main conflict causes, including inaccurate information (misinformation conflict) , knowledge changes over time (temporal conflict) , and the polysemic nature of language (semantic conflict)
  — ConflictBank: A Benchmark for Evaluating the Influence of Knowledge Conflicts in LLM (arXiv:2408.12076)
- **[result]** The authors evaluated twelve LLM instances across four different model families/series using the benchmark.
  > we conduct pilot experiments on twelve LLMs across four model series and provide insights into their behaviors under different conflict scenarios
  — ConflictBank: A Benchmark for Evaluating the Influence of Knowledge Conflicts in LLM (arXiv:2408.12076)

### 6. Detecting knowledge conflicts in context  ·  4/5 · adopt

_SIGNAL · 1 paper_

**Why it matters.** The team could adopt the prompting techniques (task decomposition, context passage breakdown, localization) directly into extraction and RAG pipelines to flag self-contradictory retrieved context, and reuse the released code/data to evaluate their own models on conflict detection. The [deployment] claim confirms public release of code and data, and the [method] claim shows weight-free prompting gains on gpt-3.5-turbo, though the [result] claim caps expectations since pinpointing conflicts remains unsolved.

_What it is._ This research builds evaluation frameworks and prompting methods that test whether LLMs can spot when a provided context contradicts itself, locate the conflicting passage, and produce distinct answers for each side—all without retraining the model. It is gaining traction because it exposes a concrete reliability gap: models reliably detect that a conflict exists but still fail to pinpoint exactly where it occurs, and new instruction-based techniques like task decomposition offer a weight-free path to improvement.

**Evidence** (verbatim, grounded against source):
- **[contribution]** The paper introduces an evaluation framework that simulates contextual knowledge conflicts and quantitatively measures whether LLMs can identify conflicts, pinpoint conflicting segments, and generate distinct answers.
  > we introduce an evaluation framework for simulating contextual knowledge conflicts and quantitatively evaluating to what extent LLMs achieve these goals
  — Resolving Knowledge Conflicts in Large Language Models (arXiv:2310.00935)
- **[method]** The authors propose new instruction-based prompting approaches (e.g., task decomposition, context passage breakdown, localization) that improve LLM performance on conflict detection and distinct-answer generation tasks without modifying model weights.
  > we propose new instruction-based approaches that augment LLMs to better achieve the three goals
  — Resolving Knowledge Conflicts in Large Language Models (arXiv:2310.00935)
- **[result]** LLMs perform well above random at detecting that a knowledge conflict exists, but perform much worse at pinpointing the exact conflicting information and generating distinct answers.
  > while LLMs perform well in identifying the existence of knowledge conflicts, they struggle to determine the specific conflicting knowledge and produce a response with distinct answers amidst conflicting information
  — Resolving Knowledge Conflicts in Large Language Models (arXiv:2310.00935)
- **[result]** The proposed instruction-based approaches successfully improved gpt-3.5-turbo's performance on identifying knowledge conflicts (Task 1) and generating distinct answers (Task 3).
  > Through these approaches, we successfully enhance the performance of gpt-3.5-turbo on Task 1 and Task 3, improving LLM's abilities to acknowledge knowledge conflicts and generate distinct answers amidst conflicting information
  — Resolving Knowledge Conflicts in Large Language Models (arXiv:2310.00935)

### 7. Fast data influence for fine-tuning  ·  4/5 · adopt

_SIGNAL · 1 paper_

**Why it matters.** The team could run DataInf on their LoRA fine-tuned extraction/ranking models to flag mislabeled training examples and trace which fine-tuning data drives specific model behaviors, a data-quality win testable within a week. The released Python implementation ([deployment]), the closed-form method avoiding inverse-Hessian costs ([method], [novelty]), the order-of-magnitude speedup ([result]), and demonstrated fit with LoRA on Llama-2-13B-chat ([method], [result]) support this being fast and practical rather than training-scale.

_What it is._ This research computes closed-form influence-function approximations that trace which fine-tuning examples most affect an LLM or diffusion model's behavior, and can flag mislabeled training data. It is surging because the method sidesteps the expensive inverse-Hessian and iterative computations that made influence estimation impractical, running orders of magnitude faster and fitting naturally with parameter-efficient tuning like LoRA.

**Evidence** (verbatim, grounded against source):
- **[contribution]** The paper proposes DataInf, an efficient closed-form influence function approximation method that is practical for large-scale generative AI models like LLMs and diffusion models.
  > we propose DataInf, an efficient influence approximation method that is practical for large-scale generative AI models
  — DataInf: Efficiently Estimating Data Influence in LoRA-tuned LLMs and Diffusion Models (arXiv:2310.00902)
- **[novelty]** Unlike prior influence approximation methods that require iterative algorithms, multiple eigenvalue decompositions, or training numerous models, DataInf avoids these costly procedures.
  > most existing methods still require an iterative algorithm , multiple eigenvalue decompositions or the training of numerous models to obtain accurate influence estimates
  — DataInf: Efficiently Estimating Data Influence in LoRA-tuned LLMs and Diffusion Models (arXiv:2310.00902)
- **[method]** DataInf uses an easy-to-compute closed-form expression, avoiding the expensive inverse Hessian computations required by traditional influence function methods.
  > Leveraging an easy-to-compute closed-form expression, DataInf outperforms existing influence computation algorithms in terms of computational and memory efficiency
  — DataInf: Efficiently Estimating Data Influence in LoRA-tuned LLMs and Diffusion Models (arXiv:2310.00902)
- **[method]** Theoretical analysis shows DataInf is particularly well-suited for parameter-efficient fine-tuning techniques such as LoRA.
  > Our theoretical analysis shows that DataInf is particularly well-suited for parameter-efficient fine-tuning techniques such as LoRA
  — DataInf: Efficiently Estimating Data Influence in LoRA-tuned LLMs and Diffusion Models (arXiv:2310.00902)

### 8. Learned context compression memory  ·  4/5 · adopt

_SIGNAL · 1 paper_

**Why it matters.** The team could fine-tune the released ICAE LoRA encoder on their own long-context research documents to compress inputs 4x into memory slots, cutting token costs for extraction pipelines and research assistants that repeatedly process long sources. The [deployment] claim confirms data, code, and trained models are public, and [contribution]/[result] show 4x compression with ~1% added params and no accuracy loss, though it needs a training/fine-tuning step to adapt to the team's own base model.

_What it is._ This research trains a lightweight LoRA-adapted encoder to compress long input contexts into a handful of compact memory slots that the frozen LLM conditions on instead of the raw text, reaching 4x compression with only ~1% added parameters and no loss in response accuracy. It is surging because it sidesteps costly architectural rewrites for long context, instead shrinking the input itself—cutting thousands of characters to hundreds of tokens—using a cheap add-on and publicly released code and models.

**Evidence** (verbatim, grounded against source):
- **[contribution]** The paper proposes the In-context Autoencoder (ICAE), which compresses long contexts into compact memory slots that an LLM can condition on, achieving 4x context compression with minimal added parameters.
  > Experiments demonstrate that our lightweight ICAE, introducing about 1% additional parameters, effectively achieves 4 context compression based on Llama, offering advantages in both improved latency and GPU memory cost during inference, and showing an interesting insight in memorization as well as potential for scalability.
  — In-context Autoencoder for Context Compression in a Large Language Model (arXiv:2307.06945)
- **[novelty]** Unlike prior long-context research that focuses on architectural changes to reduce computation/memory complexity but sacrifices performance, this paper approaches the problem via context compression instead.
  > In contrast to these efforts, we approach the long context problem from a novel angle - context compression.
  — In-context Autoencoder for Context Compression in a Large Language Model (arXiv:2307.06945)
- **[method]** ICAE consists of a learnable LoRA-adapted encoder that compresses context into memory slots, and a fixed decoder (the LLM itself) that conditions on these slots instead of the full raw context.
  > The ICAE consists of 2 modules: a learnable encoder adapted from the LLM with LoRA for encoding a long context into a small number of memory slots, and a fixed decoder, which is the LLM itself where the memory slots representing the original context are conditioned on to interact with prompts to accomplish various goals, as illustrated in Figure .
  — In-context Autoencoder for Context Compression in a Large Language Model (arXiv:2307.06945)
- **[method]** ICAE is trained in two stages: pretraining with autoencoding and language modeling objectives on massive text data, followed by instruction fine-tuning to make the memory slots useful for producing desirable responses to prompts.
  > ICAE is first pretrained using both autoencoding and language modeling objectives on massive text data, enabling it to generate memory slots that accurately and comprehensively represent the original context. Then, it is fine-tuned on instruction data for producing desirable responses to various prompts.
  — In-context Autoencoder for Context Compression in a Large Language Model (arXiv:2307.06945)

### 9. Retrieval-verified chain-of-thought reasoning  ·  4/5 · adopt

_SIGNAL · 1 paper_

**Why it matters.** The team could stand up KD-CoT's retriever-reader-verifier loop to ground a research assistant's chain-of-thought against their own corpus, using the released code and KBQA CoT collection to reproduce and adapt the pattern to internal QA tooling. The [deployment] claim confirms public code and data release, and the [result] claims (8.0% and 5.1% Hit@1 gains over vanilla CoT) plus the feedback-trained retriever beating baselines support a concrete hallucination-reduction win.

_What it is._ This research grounds LLM chain-of-thought reasoning in external knowledge by restructuring it as a multi-round QA loop where a retriever-reader-verifier system checks and corrects each reasoning step, cutting hallucinations on knowledge-intensive questions. It is surging because verifying reasoning traces against retrieved facts delivers measurable accuracy gains over vanilla chain-of-thought (8.0% and 5.1% on WebQSP and ComplexWebQuestions) and yields a feedback-trained retriever that beats prior retrieval baselines.

**Evidence** (verbatim, grounded against source):
- **[contribution]** The paper introduces KD-CoT, a Knowledge-Driven Chain-of-Thought framework that verifies and corrects LLM reasoning traces by interacting with an external knowledge QA system, reducing hallucinations in knowledge-intensive QA.
  > we propose a framework called Knowledge-Driven Chain-of-Thought (KD-CoT) to verify and modify reasoning traces in CoT via interaction with external knowledge, and thus overcome the hallucinations and error propagation
  — Knowledge-Driven CoT: Exploring Faithful Reasoning in LLMs for Knowledge-intensive Question Answering (arXiv:2308.13259)
- **[method]** The framework formulates CoT reasoning as a structured multi-round QA process where LLMs interact with a retriever-reader-verifier QA system rather than relying solely on internal model knowledge.
  > We propose a retriever-reader-verifier QA system to access external knowledge and interact with LLM.
  — Knowledge-Driven CoT: Exploring Faithful Reasoning in LLMs for Knowledge-intensive Question Answering (arXiv:2308.13259)
- **[result]** KD-CoT improves task success rate over vanilla CoT in-context learning by 8.0% on WebQSP and 5.1% on ComplexWebQuestions.
  > which outperforms the vanilla CoT ICL with an absolute success rate of 8.0% and 5.1%
  — Knowledge-Driven CoT: Exploring Faithful Reasoning in LLMs for Knowledge-intensive Question Answering (arXiv:2308.13259)
- **[result]** The feedback-augmented retriever trained using the KBQA CoT collection outperforms state-of-the-art retrieval baselines, achieving significant improvements in Hit and recall metrics.
  > our proposed feedback-augmented retriever outperforms the state-of-the-art baselines for retrieving knowledge, achieving significant improvement in Hit and recall performance
  — Knowledge-Driven CoT: Exploring Faithful Reasoning in LLMs for Knowledge-intensive Question Answering (arXiv:2308.13259)

### 10. Post-Transformer efficient architectures  ·  3/5 · investigate

_MOVEMENT · 9 papers_

**Why it matters.** The team could benchmark Mamba and RetNet-style sub-quadratic models against Transformers for long-context extraction and retrieval pipelines, testing whether inference-cost savings hold on their workloads. However, the claims describe architectural contributions and benchmark parity without any released weights, code, or named adopters, and one contribution explicitly warns GSSMs are fundamentally limited at copying and retrieval—the core of extraction tooling.

_What it is._ This line of research designs sequence-model architectures that break the Transformer's quadratic-attention bottleneck — via selective state spaces (Mamba), retention networks, spline-based KANs, compressive-memory attention, and recurrent memory — to handle contexts up to millions of tokens with linear or bounded compute. It is surging because these methods claim to match or exceed Transformer accuracy while cutting inference cost and extending context far beyond prior limits, even as counter-work pins down where state-space models still lag Transformers on copying and retrieval.

**Evidence** (verbatim, grounded against source):
- **[contribution]** The paper introduces the Recurrent Memory Transformer (RMT), a memory-augmentation method that extends pre-trained transformers to process sequences of up to two million tokens while maintaining high retrieval accuracy and linear compute scaling.
  > Our approach demonstrates the capability to store information in memory for sequences of up to an unprecedented two million tokens while maintaining high retrieval accuracy.
  — Scaling Transformer to 1M tokens and beyond with RMT (arXiv:2304.11062)
- **[contribution]** The paper proposes Retentive Network (RetNet), a new foundation architecture for large language models that simultaneously achieves training parallelism, low-cost inference, and strong performance, breaking the previously 'impossible triangle' of these three properties.
  > we propose Retentive Network (RetNet) as a foundation architecture for large language models, simultaneously achieving training parallelism, low-cost inference, and good performance
  — Retentive Network: A Successor to Transformer for Large Language Models (arXiv:2307.08621)
- **[contribution]** The paper introduces Mamba, a selective state space model architecture that matches or exceeds Transformer performance across language, audio, and genomics while scaling linearly in sequence length.
  > We integrate these selective SSMs into a simplified end-to-end neural network architecture without attention or even MLP blocks (Mamba). Mamba enjoys fast inference (5$\times$ higher throughput than Transformers) and linear scaling in sequence length, and its performance improves on real data up to million-length sequences.
  — Mamba: Linear-Time Sequence Modeling with Selective State Spaces (arXiv:2312.00752)
- **[contribution]** The paper introduces Graph-Mamba, the first method to integrate a Mamba selective state space model with input-dependent node selection to improve long-range context modeling in graph networks while reducing computational cost.
  > we introduce Graph-Mamba, the first attempt to enhance long-range context modeling in graph networks by integrating a Mamba block with the input-dependent node selection mechanism.
  — Graph-Mamba: Towards Long-Range Graph Sequence Modeling with Selective State Spaces (arXiv:2402.00789)

### 11. Understanding LLM behavior and impact  ·  3/5 · investigate

_MOVEMENT · 4 papers_

**Why it matters.** This movement is a grab-bag of analysis papers—mechanistic interpretability of grokking, a practical LLM usage survey, a participatory-AI critique, and a privacy-inference study—none of which ships code, weights, or an API the team could integrate into extraction or ranking pipelines. The privacy-inference contribution (85% top-1 attribute inference) is the most operationally relevant as a risk to flag in research-assistant outputs, but no deployment artifacts or named adopters are claimed, capping actionability at watch-level.

_What it is._ This research examines what large language models actually do internally and externally—reverse-engineering the circuits behind sudden "grokking" learning transitions, cataloging practical deployment tradeoffs across NLP tasks, and documenting emergent privacy risks where models infer personal attributes from text. It is gaining traction because teams now need concrete guidance on when and how to use LLMs, and because new evidence shows both interpretable structure inside these models and unaddressed harms—like inference-time privacy leakage—that go beyond familiar concerns such as memorization.

**Evidence** (verbatim, grounded against source):
- **[contribution]** The paper fully reverse-engineers the algorithm learned by small transformers trained on modular addition, showing grokking arises from gradual amplification of structured circuits followed by removal of memorization, rather than a sudden shift.
  > Our results show that grokking, rather than being a sudden shift, arises from the gradual amplification of structured mechanisms encoded in the weights, followed by the later removal of memorizing components.
  — Progress measures for grokking via mechanistic interpretability (arXiv:2301.05217)
- **[contribution]** The paper is a practical guide summarizing when and how to use large language models across NLP tasks, covering models, data, and downstream task considerations.
  > This paper presents a comprehensive and practical guide for practitioners and end-users working with Large Language Models (LLMs) in their downstream natural language processing (NLP) tasks.
  — Harnessing the Power of LLMs in Practice: A Survey on ChatGPT and Beyond (arXiv:2304.13712)
- **[contribution]** The paper develops a conceptual framework for evaluating participatory AI approaches and uses it, together with an analysis of 80 research papers and interviews with 12 practitioners, to show that current participatory AI practice mostly consults stakeholders rather than granting them real design agency.
  > We find that most current participatory AI efforts consult stakeholders for input on discrete implementation parameters, rather than empower them to make key AI design decisions.
  — The Participatory Turn in AI Design: Theoretical Foundations and the Current State of Practice (arXiv:2310.00907)
- **[contribution]** The paper presents the first comprehensive study showing pretrained LLMs can infer personal attributes (e.g., location, income, sex) from unstructured text at inference time, posing a privacy threat beyond memorization.
  > In this work, we present the first comprehensive study on the capabilities of pretrained LLMs to infer personal attributes from text.
  — Beyond Memorization: Violating Privacy Via Inference with Large Language Models (arXiv:2310.07298)

### 12. Diffusion models for reasoning  ·  3/5 · investigate

_SIGNAL · 1 paper_

**Why it matters.** The team could clone the released GitHub code and benchmark MGDM on toy planning tasks, but the results are confined to synthetic puzzles (Sudoku, Countdown, SAT) rather than the text extraction, ranking, or research-assistant workloads the team actually builds. Public code release supports testability, but the claims show no natural-language tooling application or named adopters, so it stays a research-stage watch rather than something deployable in production LLM pipelines.

_What it is._ This research replaces autoregressive next-token generation with discrete diffusion models that plan by prioritizing subgoals by difficulty, tackling complex reasoning and planning tasks like Sudoku, Countdown, and Boolean satisfiability. It is surging because these models reportedly beat autoregressive language models by wide margins (e.g., 100% vs. 20.7% on Sudoku) without any inference-time search, positioning diffusion as an alternative architecture for problems where token-by-token generation stalls.

**Evidence** (verbatim, grounded against source):
- **[contribution]** The paper proposes Multi-Granularity Diffusion Modeling (MGDM), a discrete diffusion model approach that prioritizes subgoals by difficulty, and shows it significantly outperforms autoregressive language models on complex planning and reasoning tasks without using search techniques.
  > We propose Multi-Granularity Diffusion Modeling (MGDM), which prioritizes subgoals based on difficulty during learning. On complex tasks like Countdown, Sudoku, and Boolean Satisfiability Problems, MGDM significantly outperforms autoregressive models without using search techniques.
  — Beyond Autoregression: Discrete Diffusion for Complex Reasoning and Planning (arXiv:2410.14157)
- **[novelty]** The authors frame discrete diffusion models as a novel solution to complex reasoning and planning challenges that autoregressive models struggle with.
  > We introduce discrete diffusion models as a novel solution to these challenges.
  — Beyond Autoregression: Discrete Diffusion for Complex Reasoning and Planning (arXiv:2410.14157)
- **[method]** MGDM achieves its performance gains without relying on inference-time search techniques, unlike some prior approaches to improving autoregressive planning.
  > significantly outperforms autoregressive models without using search techniques
  — Beyond Autoregression: Discrete Diffusion for Complex Reasoning and Planning (arXiv:2410.14157)
- **[result]** MGDM achieves 91.5% accuracy on Countdown and 100% accuracy on Sudoku, versus 45.8% and 20.7% respectively for autoregressive models.
  > MGDM achieves 91.5\% and 100\% accuracy on Countdown and Sudoku, respectively, compared to 45.8\% and 20.7\% for autoregressive models.
  — Beyond Autoregression: Discrete Diffusion for Complex Reasoning and Planning (arXiv:2410.14157)

### 13. Explaining attention sinks  ·  3/5 · investigate

_SIGNAL · 1 paper_

**Why it matters.** The team could read the analysis to understand attention-sink behavior relevant to KV-cache and streaming/context handling, and experiment with the released GitHub code, but the contribution is an explanatory study whose sigmoid-attention remedy requires pre-training models from scratch rather than being applicable to off-the-shelf LLMs the team uses. The contribution and result claims establish this is a mechanistic study validated only up to 1B-parameter models via architectural changes at training time, and the sole deployment evidence is released experiment code, not usable weights or adopters.

_What it is._ This research systematically dissects why language models fixate excessive attention on the first token, tracing the "attention sink" to optimization choices, data distribution, loss function, and architecture, and shows it disappears when softmax attention is swapped for non-normalizing alternatives like sigmoid attention. It is gaining traction because it moves past merely observing the phenomenon to explaining and controlling it, revealing the sink acts as a non-informative key bias that can be eliminated by architectural changes in models up to a billion parameters.

**Evidence** (verbatim, grounded against source):
- **[contribution]** The paper provides a systematic study of why attention sink (excessive attention to the first token) emerges in language models during pre-training, showing it depends on optimization, data distribution, loss function, and architecture, and that it can be eliminated by replacing softmax attention with non-normalizing alternatives like sigmoid attention.
  > In this work, we first demonstrate that attention sinks exist universally in LMs with various inputs, even in small models.
  — When Attention Sink Emerges in Language Models: An Empirical View (arXiv:2410.10781)
- **[novelty]** Unlike prior work that only observed attention sink phenomena, this paper is the first to provide a deep understanding of when and why attention sink emerges in LMs.
  > Despite its widespread use, a deep understanding of attention sink in LMs is still lacking.
  — When Attention Sink Emerges in Language Models: An Empirical View (arXiv:2410.10781)
- **[method]** The study finds attention sink functions like a key bias that stores extra, potentially non-informative attention scores without contributing to the actual value computation.
  > attention sink acts more like key biases, storing extra attention scores, which could be non-informative and not contribute to the value computation.
  — When Attention Sink Emerges in Language Models: An Empirical View (arXiv:2410.10781)
- **[method]** The position of the attention sink is not fixed to the first token but is highly correlated with the loss function and data distribution, and can shift to other positions.
  > The sink position is highly related to the loss function and data distribution and can be shifted to other positions rather than the first token.
  — When Attention Sink Emerges in Language Models: An Empirical View (arXiv:2410.10781)

### 14. Multimodal LLM recommenders  ·  3/5 · investigate

_SIGNAL · 1 paper_

**Why it matters.** The team could study the released code to prototype an image-to-text summarization plus recurrent LLM preference-tracking pipeline, techniques transferable to ranking or research-assistant tooling, but this is a recommendation-specific system requiring supervised fine-tuning rather than a drop-in tool. The [deployment] claim confirms public GitHub code and [resource] confirms three public datasets, yet the [contribution] and [method] claims tie it to sequential recommendation and fine-tuning effort that a small team lacks clear compute and task alignment for.

_What it is._ This research fine-tunes multimodal large language models for sequential recommendation, converting item images into text descriptions and using a recurrent LLM summarizer to track how user preferences shift over time. It is gaining traction as the first attempt to adapt multimodal LLMs directly to recommendation tasks, reportedly outperforming existing methods at capturing evolving user preferences across domains.

**Evidence** (verbatim, grounded against source):
- **[contribution]** The paper proposes MLLM-MSR, a multimodal large language model-enhanced sequential recommendation system that uses a two-stage user preference summarization process and supervised fine-tuning to better capture dynamic user preferences across modalities.
  > we propose the Multimodal Large Language Model-enhanced Multimodal Sequential Recommendation (MLLM-MSR) model.
  — Harnessing Multimodal Large Language Models for Multimodal Sequential Recommendation (arXiv:2408.09698)
- **[novelty]** The authors claim this is the first work to fine-tune multimodal large models specifically to address sequential multimodal recommendation challenges.
  > To best of our knowledge, our work is the first attempt to fine-tune multimodal large models to address the challenges of sequential multimodal recommendation, where our fine-tune strategies achieving significant improvements in recommendation performance.
  — Harnessing Multimodal Large Language Models for Multimodal Sequential Recommendation (arXiv:2408.09698)
- **[method]** The method converts item images into text descriptions using an MLLM-based item-summarizer, avoiding the need to directly process complex sequential image inputs.
  > we first utilize an MLLM-based item-summarizer to extract image feature given an item and convert the image into text.
  — Harnessing Multimodal Large Language Models for Multimodal Sequential Recommendation (arXiv:2408.09698)
- **[method]** A recurrent LLM-based user-summarizer is used to generate user preference summaries that capture temporal changes, replacing traditional representation-based sequential modeling approaches.
  > we employ a recurrent user preference summarization generation paradigm to capture the dynamic changes in user preferences based on an LLM-based user-summarizer.
  — Harnessing Multimodal Large Language Models for Multimodal Sequential Recommendation (arXiv:2408.09698)

### 15. Testing explanation faithfulness  ·  3/5 · investigate

_SIGNAL · 1 paper_

**Why it matters.** The team could run the released counterfactual-edit test to check whether their LLM research assistant's plain-language justifications actually track its predictions, a relevant faithfulness check for tooling that surfaces reasoning. However, the reconstruction test depends on hand-crafted per-dataset heuristics that couldn't even generalize to the third dataset, so adapting it to the team's tasks is nontrivial despite the publicly released code.

_What it is._ This research builds tests that check whether a model's natural-language explanations actually reflect its reasoning, using counterfactual input edits and input reconstruction to expose cases where the stated reasons don't match the prediction. It is gaining traction because deployed models increasingly justify their outputs in plain language, and these methods give a concrete way to verify those justifications are real rather than plausible-sounding.

**Evidence** (verbatim, grounded against source):
- **[contribution]** The paper proposes two novel tests for evaluating the faithfulness of natural language explanations (NLEs) generated by neural models.
  > we present two tests. First, we propose a counterfactual input editor for inserting reasons that lead to counterfactual predictions but are not reflected by the NLEs. Second, we reconstruct inputs from the reasons stated in the generated NLEs and check how often they lead to the same predictions.
  — Faithfulness Tests for Natural Language Explanations (arXiv:2305.18029)
- **[method]** The first test introduces a counterfactual input editor that creates new inputs where the model's prediction changes but the generated NLE fails to reflect the intervention causing that change.
  > We introduce a counterfactual input editor that makes counterfactual interventions resulting in new instances on which the model prediction changes but the NLE does not reflect the intervention leading to the change.
  — Faithfulness Tests for Natural Language Explanations (arXiv:2305.18029)
- **[method]** The second test reconstructs inputs from the stated reasons in an NLE and checks whether the reconstructed input leads to a different prediction, revealing unfaithfulness.
  > Our second test recon\-structs an input from the reasons stated in a generated NLE, and checks whether the new input leads to a different prediction.
  — Faithfulness Tests for Natural Language Explanations (arXiv:2305.18029)
- **[result]** The tests were applied to four different NLE models across three datasets.
  > We apply our tests to four NLE models over three datasets.
  — Faithfulness Tests for Natural Language Explanations (arXiv:2305.18029)

---

### Provenance

- Generated: `2026-07-23T06:07:29Z` · code `e3fd465`
- Clustering run: `2026-07-13T05:55:18Z` · channel `s2`
- Version pin: materiality `v2` · claims `v2` · techniques `v1`
- Tickers are illustrative, derived deterministically from `config/value_chain.yaml`; the LLM never emits a ticker.
