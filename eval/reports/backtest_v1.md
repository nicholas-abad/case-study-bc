# Backtest v1 — S2-reconstructed citation streams

Generated 2026-07-12 14:33 UTC · git `5f39a5e` · command `uv run python scripts/run_backtest.py`

**Read this first:** every number is the S2-BASED VARIANT (cohort-relative counts; live computes share-of-attention). These are 5 pre-registered case studies plus a false-alarm calibration — NOT a validated recall claim. Fire dates use the END-OF-WEEK convention (the day after the triggering week's bin closes — no post-t evidence inside any lead time). The 0-day lag column is an optimistic bound. GRPO is the acceleration detector's design case, excluded from its recall. 'fired (win)' applies the pre-registered win condition: fire on or before the latest-defensible breakout; later fires are listed as late, i.e. misses.

Data: 47254 citation edges (324 undated, excluded). Cohort: 996 papers (frozen sample); curves from strictly-prior year-cohorts. Effective curve n by scored year: 2022→0, 2023→112, 2024→560. Papers with an empty prior cohort are excluded (2022 cohort scores nothing).

## Sensitivity surface (headline result)

| config | lag | cohort flag rate (52wk) | budget (<=5%)? | E[null fires] | wins (in-window) | late fires | controls fired |
|---|---|---|---|---|---|---|---|
| accel-q0.95-s3.0 | 0d | 32/884 (3.6%) | YES | 3.0 | mamba-ssm, dpo, speculative-decoding, test-time-compute, grpo-r1* | — | retnet, kan, bitnet-158, mixture-of-depths, infini-attention |
| accel-q0.95-s3.0 | 7d | 30/884 (3.4%) | YES | 2.9 | mamba-ssm, dpo, speculative-decoding, test-time-compute, grpo-r1* | — | retnet, kan, bitnet-158, mixture-of-depths, infini-attention |
| accel-q0.95-s3.0 | 14d | 30/884 (3.4%) | YES | 2.8 | mamba-ssm, dpo, speculative-decoding, test-time-compute, grpo-r1* | — | retnet, kan, bitnet-158, mixture-of-depths, infini-attention |
| accel-q0.95-s3.0-gated | 0d | 3/884 (0.3%) | YES | 3.0 | dpo | — | kan |
| accel-q0.95-s3.0-gated | 7d | 4/884 (0.5%) | YES | 2.9 | — | — | kan |
| accel-q0.95-s3.0-gated | 14d | 1/884 (0.1%) | YES | 2.8 | dpo | — | bitnet-158 |
| accel-q0.95-s4.0 | 0d | 28/884 (3.2%) | YES | 2.1 | dpo, test-time-compute | grpo-r1 | retnet, kan, bitnet-158, mixture-of-depths, infini-attention |
| accel-q0.95-s4.0 | 7d | 27/884 (3.1%) | YES | 2.0 | dpo, test-time-compute | grpo-r1 | retnet, kan, bitnet-158, mixture-of-depths, infini-attention |
| accel-q0.95-s4.0 | 14d | 27/884 (3.1%) | YES | 2.1 | mamba-ssm, dpo, test-time-compute | grpo-r1 | retnet, kan, bitnet-158, mixture-of-depths, infini-attention |
| accel-q0.95-s4.0-gated | 0d | 2/884 (0.2%) | YES | 2.1 | dpo | — | kan |
| accel-q0.95-s4.0-gated | 7d | 3/884 (0.3%) | YES | 2.0 | — | — | kan |
| accel-q0.95-s4.0-gated | 14d | 1/884 (0.1%) | YES | 2.1 | dpo | — | bitnet-158 |
| accel-q0.95-s6.0 | 0d | 21/884 (2.4%) | YES | 1.2 | — | test-time-compute | kan, mixture-of-depths, infini-attention |
| accel-q0.95-s6.0 | 7d | 19/884 (2.1%) | YES | 1.1 | — | test-time-compute | kan, mixture-of-depths, infini-attention |
| accel-q0.95-s6.0 | 14d | 19/884 (2.1%) | YES | 1.1 | dpo | test-time-compute | kan, mixture-of-depths, infini-attention |
| accel-q0.95-s6.0-gated | 0d | 2/884 (0.2%) | YES | 1.2 | — | — | kan |
| accel-q0.95-s6.0-gated | 7d | 3/884 (0.3%) | YES | 1.1 | — | — | kan |
| accel-q0.95-s6.0-gated | 14d | 1/884 (0.1%) | YES | 1.1 | dpo | — | — |
| accel-q0.99-s3.0 | 0d | 32/884 (3.6%) | YES | 0.6 | mamba-ssm, dpo, speculative-decoding, test-time-compute, grpo-r1* | — | retnet, kan, bitnet-158, mixture-of-depths, infini-attention |
| accel-q0.99-s3.0 | 7d | 30/884 (3.4%) | YES | 0.6 | mamba-ssm, dpo, speculative-decoding, test-time-compute, grpo-r1* | — | retnet, kan, bitnet-158, mixture-of-depths, infini-attention |
| accel-q0.99-s3.0 | 14d | 30/884 (3.4%) | YES | 0.6 | mamba-ssm, dpo, speculative-decoding, test-time-compute, grpo-r1* | — | retnet, kan, bitnet-158, mixture-of-depths, infini-attention |
| accel-q0.99-s3.0-gated | 0d | 3/884 (0.3%) | YES | 0.6 | dpo | — | kan |
| accel-q0.99-s3.0-gated | 7d | 4/884 (0.5%) | YES | 0.6 | — | — | kan |
| accel-q0.99-s3.0-gated | 14d | 1/884 (0.1%) | YES | 0.6 | dpo | — | bitnet-158 |
| accel-q0.99-s4.0 | 0d | 28/884 (3.2%) | YES | 0.4 | dpo, test-time-compute | grpo-r1 | retnet, kan, bitnet-158, mixture-of-depths, infini-attention |
| accel-q0.99-s4.0 | 7d | 27/884 (3.1%) | YES | 0.4 | dpo, test-time-compute | grpo-r1 | retnet, kan, bitnet-158, mixture-of-depths, infini-attention |
| accel-q0.99-s4.0 | 14d | 27/884 (3.1%) | YES | 0.4 | mamba-ssm, dpo, test-time-compute | grpo-r1 | retnet, kan, bitnet-158, mixture-of-depths, infini-attention |
| accel-q0.99-s4.0-gated | 0d | 2/884 (0.2%) | YES | 0.4 | dpo | — | kan |
| accel-q0.99-s4.0-gated | 7d | 3/884 (0.3%) | YES | 0.4 | — | — | kan |
| accel-q0.99-s4.0-gated | 14d | 1/884 (0.1%) | YES | 0.4 | dpo | — | bitnet-158 |
| accel-q0.99-s6.0 | 0d | 21/884 (2.4%) | YES | 0.2 | — | test-time-compute | kan, mixture-of-depths, infini-attention |
| accel-q0.99-s6.0 | 7d | 19/884 (2.1%) | YES | 0.2 | — | test-time-compute | kan, mixture-of-depths, infini-attention |
| accel-q0.99-s6.0 | 14d | 19/884 (2.1%) | YES | 0.2 | dpo | test-time-compute | kan, mixture-of-depths, infini-attention |
| accel-q0.99-s6.0-gated | 0d | 2/884 (0.2%) | YES | 0.2 | — | — | kan |
| accel-q0.99-s6.0-gated | 7d | 3/884 (0.3%) | YES | 0.2 | — | — | kan |
| accel-q0.99-s6.0-gated | 14d | 1/884 (0.1%) | YES | 0.2 | dpo | — | — |
| escape-q0.9 | 0d | 197/884 (22.3%) | no | — | mamba-ssm, dpo, speculative-decoding, test-time-compute, grpo-r1 | — | retnet, kan, bitnet-158, mixture-of-depths, infini-attention |
| escape-q0.9 | 7d | 192/884 (21.7%) | no | — | mamba-ssm, dpo, speculative-decoding, test-time-compute, grpo-r1 | — | retnet, kan, bitnet-158, mixture-of-depths, infini-attention |
| escape-q0.9 | 14d | 195/884 (22.1%) | no | — | mamba-ssm, dpo, speculative-decoding, test-time-compute, grpo-r1 | — | retnet, kan, bitnet-158, mixture-of-depths, infini-attention |
| escape-q0.95 | 0d | 119/884 (13.5%) | no | — | mamba-ssm, dpo, speculative-decoding, test-time-compute, grpo-r1 | — | retnet, kan, bitnet-158, mixture-of-depths, infini-attention |
| escape-q0.95 | 7d | 118/884 (13.3%) | no | — | mamba-ssm, dpo, speculative-decoding, test-time-compute, grpo-r1 | — | retnet, kan, bitnet-158, mixture-of-depths, infini-attention |
| escape-q0.95 | 14d | 122/884 (13.8%) | no | — | mamba-ssm, dpo, speculative-decoding, test-time-compute, grpo-r1 | — | retnet, kan, bitnet-158, mixture-of-depths, infini-attention |
| windowed-q0.9 | 0d | 340/884 (38.5%) | no | — | mamba-ssm, dpo, speculative-decoding, test-time-compute, grpo-r1 | — | retnet, kan, bitnet-158, mixture-of-depths, infini-attention |
| windowed-q0.9 | 7d | 338/884 (38.2%) | no | — | mamba-ssm, dpo, speculative-decoding, test-time-compute, grpo-r1 | — | retnet, kan, bitnet-158, mixture-of-depths, infini-attention |
| windowed-q0.9 | 14d | 339/884 (38.3%) | no | — | mamba-ssm, dpo, speculative-decoding, test-time-compute, grpo-r1 | — | retnet, kan, bitnet-158, mixture-of-depths, infini-attention |
| windowed-q0.95 | 0d | 235/884 (26.6%) | no | — | mamba-ssm, dpo, speculative-decoding, test-time-compute, grpo-r1 | — | retnet, kan, bitnet-158, mixture-of-depths, infini-attention |
| windowed-q0.95 | 7d | 232/884 (26.2%) | no | — | mamba-ssm, dpo, speculative-decoding, test-time-compute, grpo-r1 | — | retnet, kan, bitnet-158, mixture-of-depths, infini-attention |
| windowed-q0.95 | 14d | 234/884 (26.5%) | no | — | mamba-ssm, dpo, speculative-decoding, test-time-compute, grpo-r1 | — | retnet, kan, bitnet-158, mixture-of-depths, infini-attention |

`*` = GRPO under an acceleration config: design case, excluded from recall. Gated rows apply the backward-only HN gate at the first statistical fire (the mandated 2x2 is gated-vs-ungated per config).

## Leave-one-out recall (protocol threshold_selection.reporting)

**LOO recall: 5/5** — per fold (config chosen on the other 4):

| held-out label | config selected | in-window hit? |
|---|---|---|
| mamba-ssm | accel-q0.95-s3.0 | YES |
| dpo | accel-q0.95-s3.0 | YES |
| speculative-decoding | accel-q0.95-s3.0 | YES |
| test-time-compute | accel-q0.95-s3.0 | YES |
| grpo-r1 | accel-q0.95-s3.0 | YES |

## Case studies (budget-eligible ungated configs, lag=7d)

### accel-q0.95-s3.0 (lag 7d)

| label | fire date | anchor | age (wk) | in window? | lead vs earliest | lead vs registered | lead vs latest |
|---|---|---|---|---|---|---|---|
| mamba-ssm | 2024-01-19 | 2312.00752 | 6 | YES | -4d | 69d | 133d |
| dpo | 2023-08-28 | 2305.18290 | 12 | YES | 43d | 58d | 105d |
| speculative-decoding | 2023-10-26 | 2302.01318 | 37 | YES | -55d | 20d | 126d |
| test-time-compute | 2023-08-16 | 2305.20050 | 10 | YES | 331d | 393d | 393d |
| grpo-r1* | 2024-10-14 | 2402.03300 | 35 | YES | 37d | 98d | 105d |

### accel-q0.95-s4.0 (lag 7d)

| label | fire date | anchor | age (wk) | in window? | lead vs earliest | lead vs registered | lead vs latest |
|---|---|---|---|---|---|---|---|
| mamba-ssm | — no fire — | | | | | | |
| dpo | 2023-08-28 | 2305.18290 | 12 | YES | 43d | 58d | 105d |
| speculative-decoding | — no fire — | | | | | | |
| test-time-compute | 2024-02-14 | 2305.20050 | 36 | YES | 149d | 211d | 211d |
| grpo-r1* | 2025-06-02 | 2402.03300 | 68 | NO (late = miss) | -194d | -133d | -126d |

### accel-q0.95-s6.0 (lag 7d)

| label | fire date | anchor | age (wk) | in window? | lead vs earliest | lead vs registered | lead vs latest |
|---|---|---|---|---|---|---|---|
| mamba-ssm | — no fire — | | | | | | |
| dpo | — no fire — | | | | | | |
| speculative-decoding | — no fire — | | | | | | |
| test-time-compute | 2024-10-15 | 2408.03314 | 9 | NO (late = miss) | -95d | -33d | -33d |
| grpo-r1 | — no fire — | | | | | | |

### accel-q0.99-s3.0 (lag 7d)

| label | fire date | anchor | age (wk) | in window? | lead vs earliest | lead vs registered | lead vs latest |
|---|---|---|---|---|---|---|---|
| mamba-ssm | 2024-01-19 | 2312.00752 | 6 | YES | -4d | 69d | 133d |
| dpo | 2023-08-28 | 2305.18290 | 12 | YES | 43d | 58d | 105d |
| speculative-decoding | 2023-10-26 | 2302.01318 | 37 | YES | -55d | 20d | 126d |
| test-time-compute | 2023-08-16 | 2305.20050 | 10 | YES | 331d | 393d | 393d |
| grpo-r1* | 2024-10-14 | 2402.03300 | 35 | YES | 37d | 98d | 105d |

### accel-q0.99-s4.0 (lag 7d)

| label | fire date | anchor | age (wk) | in window? | lead vs earliest | lead vs registered | lead vs latest |
|---|---|---|---|---|---|---|---|
| mamba-ssm | — no fire — | | | | | | |
| dpo | 2023-08-28 | 2305.18290 | 12 | YES | 43d | 58d | 105d |
| speculative-decoding | — no fire — | | | | | | |
| test-time-compute | 2024-02-14 | 2305.20050 | 36 | YES | 149d | 211d | 211d |
| grpo-r1* | 2025-06-02 | 2402.03300 | 68 | NO (late = miss) | -194d | -133d | -126d |

### accel-q0.99-s6.0 (lag 7d)

| label | fire date | anchor | age (wk) | in window? | lead vs earliest | lead vs registered | lead vs latest |
|---|---|---|---|---|---|---|---|
| mamba-ssm | — no fire — | | | | | | |
| dpo | — no fire — | | | | | | |
| speculative-decoding | — no fire — | | | | | | |
| test-time-compute | 2024-10-15 | 2408.03314 | 9 | NO (late = miss) | -95d | -33d | -33d |
| grpo-r1 | — no fire — | | | | | | |


## Caveats (pre-registered; protocol.yaml + dated amendments)

- S2 graph is today's vintage replayed into the past: optimistic bias, magnitude bounded by the recall bridge (separate doc). This includes citations added only in later paper versions being dated at the citing paper's v1.
- Citing-paper v1 dates: citations are not knowable at v1 (indexing lag) — hence the lag columns; 0d is the bound, 7d/14d the honest rows.
- arXiv-only citers everywhere: S2 headline citation counts are ~2x the series used here.
- The acceleration rank quantile is NON-BINDING at these cohort sizes: q0.95 and q0.99 rows are identical because the count floor (>3) and surge conditions dominate — the rank check passes whenever they do. The floor+surge pair is the real operating threshold; the duplicate rows are kept to show it.
- Curated non-winners measure alert allocation, not correctness — several genuinely burst (that's why they were chosen).
- Cohort sampling is chunked (20-paper runs at random offsets), so the sample is clustered rather than iid, and overdrawn quarters truncate deterministically; disclosed rather than resampled.
- n=5 labels: even 5/5 in-window has a Clopper-Pearson 95% lower bound of ~48%. Case studies, not a recall estimate.
