# Verifier model comparison — move_leads A/B

_Run: 2026-07-17 06:58 UTC · 2 models x 9 leads · both arms saw the identical unverified queue; neither flipped status (`apply=False`). Costs from the llm_runs ledger (NB: Google bills grounded search queries separately server-side; token costs only here)._

## Verdict matrix

| lead | person | claim | claude-opus-4-8 | gemini-3.1-pro-preview |
|---|---|---|---|---|
| 2 | christopher choquette-choo | google_deepmind → openai | unsupported | confirmed ✓cited |
| 3 | daniel jiang | anthropic → meta_fair | unsupported | unsupported |
| 4 | hao zhou | google_deepmind → qwen | unsupported | unsupported |
| 5 | jaehoon lee | google_deepmind → anthropic | confirmed ✓cited | confirmed ✓cited |
| 6 | jeff clune | openai → google_deepmind | confirmed ✓cited | unsupported |
| 7 | katherine lee | google_deepmind → openai | confirmed ✓cited | confirmed ✓cited |
| 8 | lei zhang | google_deepmind → openai | unsupported | unsupported |
| 9 | matthew jagielski | google_deepmind → anthropic | unsupported | confirmed ✓cited |
| 10 | milad nasr | google_deepmind → openai | unsupported | confirmed ✓cited |

## Agreement

- **5/9 leads with unanimous verdicts** (56%)

## Cost / tokens (this task, cumulative per model)

| model | turns | input tok | output tok | cost |
|---|---|---|---|---|
| anthropic/claude-opus-4-8 | 15 | 497,113 | 12,869 | $2.807 |
| gemini/gemini-3.1-pro-preview | 9 | 9,707 | 22,930 | $0.296 |

_Total run spend: $2.064 · budget after: $8.32/12.00_

## Method

- Anthropic arm: bounded tool-loop with server-side `web_search` + terminal `submit_verdict` (function tool).
- Gemini arm: single grounded turn (`googleSearch`) with JSON-in-text verdict, validated client-side against the same schema.
- Both arms pass the SAME downstream gates: cite-or-drop (confirmed/refuted require a URL) and corroboration (the cited page must fetch and mention the person, accent-folded).
- `--apply-agreement` confirms only leads where ALL models independently said confirmed: no single model family both asserts and confirms a fact.
