# Backtest v1 — S2-reconstructed citation streams

Generated 2026-07-12 06:31 UTC · git `125e01a` · command `uv run python scripts/run_backtest.py`

**Read this first:** every number here is the S2-BASED VARIANT (cohort-relative counts; the live system computes share-of-attention — protocol.yaml: cohort.statistic_variant). Results are 5 pre-registered case studies plus a false-alarm calibration on the random cohort — NOT a validated recall claim. The 0-day availability-lag column is an optimistic bound. GRPO is the acceleration detector's design case and is excluded from its recall (footnoted where it fires).

Cohort: 996 random papers (frozen sample, eval/labels/cohort_ids.txt); curves from strictly-prior year-cohorts; papers whose prior-cohort is empty are excluded from that column (effective n varies and is shown).

## Sensitivity surface (headline result)

| config | lag | cohort flag rate (52wk) | within budget (<=5%)? | labels fired | controls fired |
|---|---|---|---|---|---|
| accel-q0.95-s3.0 | 0d | 32/884 (3.6%) | YES | mamba-ssm, dpo, speculative-decoding, test-time-compute, grpo-r1* | retnet, kan, bitnet-158, mixture-of-depths, infini-attention |
| accel-q0.95-s3.0 | 7d | 30/884 (3.4%) | YES | mamba-ssm, dpo, speculative-decoding, test-time-compute, grpo-r1* | retnet, kan, bitnet-158, mixture-of-depths, infini-attention |
| accel-q0.95-s3.0 | 14d | 30/884 (3.4%) | YES | mamba-ssm, dpo, speculative-decoding, test-time-compute, grpo-r1* | retnet, kan, bitnet-158, mixture-of-depths, infini-attention |
| accel-q0.95-s4.0 | 0d | 28/884 (3.2%) | YES | dpo, test-time-compute, grpo-r1* | retnet, kan, bitnet-158, mixture-of-depths, infini-attention |
| accel-q0.95-s4.0 | 7d | 27/884 (3.1%) | YES | dpo, test-time-compute, grpo-r1* | retnet, kan, bitnet-158, mixture-of-depths, infini-attention |
| accel-q0.95-s4.0 | 14d | 27/884 (3.1%) | YES | mamba-ssm, dpo, test-time-compute, grpo-r1* | retnet, kan, bitnet-158, mixture-of-depths, infini-attention |
| accel-q0.95-s6.0 | 0d | 21/884 (2.4%) | YES | test-time-compute | kan, mixture-of-depths, infini-attention |
| accel-q0.95-s6.0 | 7d | 19/884 (2.1%) | YES | test-time-compute | kan, mixture-of-depths, infini-attention |
| accel-q0.95-s6.0 | 14d | 19/884 (2.1%) | YES | dpo, test-time-compute | kan, mixture-of-depths, infini-attention |
| accel-q0.99-s3.0 | 0d | 32/884 (3.6%) | YES | mamba-ssm, dpo, speculative-decoding, test-time-compute, grpo-r1* | retnet, kan, bitnet-158, mixture-of-depths, infini-attention |
| accel-q0.99-s3.0 | 7d | 30/884 (3.4%) | YES | mamba-ssm, dpo, speculative-decoding, test-time-compute, grpo-r1* | retnet, kan, bitnet-158, mixture-of-depths, infini-attention |
| accel-q0.99-s3.0 | 14d | 30/884 (3.4%) | YES | mamba-ssm, dpo, speculative-decoding, test-time-compute, grpo-r1* | retnet, kan, bitnet-158, mixture-of-depths, infini-attention |
| accel-q0.99-s4.0 | 0d | 28/884 (3.2%) | YES | dpo, test-time-compute, grpo-r1* | retnet, kan, bitnet-158, mixture-of-depths, infini-attention |
| accel-q0.99-s4.0 | 7d | 27/884 (3.1%) | YES | dpo, test-time-compute, grpo-r1* | retnet, kan, bitnet-158, mixture-of-depths, infini-attention |
| accel-q0.99-s4.0 | 14d | 27/884 (3.1%) | YES | mamba-ssm, dpo, test-time-compute, grpo-r1* | retnet, kan, bitnet-158, mixture-of-depths, infini-attention |
| accel-q0.99-s6.0 | 0d | 21/884 (2.4%) | YES | test-time-compute | kan, mixture-of-depths, infini-attention |
| accel-q0.99-s6.0 | 7d | 19/884 (2.1%) | YES | test-time-compute | kan, mixture-of-depths, infini-attention |
| accel-q0.99-s6.0 | 14d | 19/884 (2.1%) | YES | dpo, test-time-compute | kan, mixture-of-depths, infini-attention |
| escape-q0.9 | 0d | 203/884 (23.0%) | no | mamba-ssm, dpo, speculative-decoding, test-time-compute, grpo-r1 | retnet, kan, bitnet-158, mixture-of-depths, infini-attention |
| escape-q0.9 | 7d | 204/884 (23.1%) | no | mamba-ssm, dpo, speculative-decoding, test-time-compute, grpo-r1 | retnet, kan, bitnet-158, mixture-of-depths, infini-attention |
| escape-q0.9 | 14d | 201/884 (22.7%) | no | mamba-ssm, dpo, speculative-decoding, test-time-compute, grpo-r1 | retnet, kan, bitnet-158, mixture-of-depths, infini-attention |
| escape-q0.95 | 0d | 121/884 (13.7%) | no | mamba-ssm, dpo, speculative-decoding, test-time-compute, grpo-r1 | retnet, kan, bitnet-158, mixture-of-depths, infini-attention |
| escape-q0.95 | 7d | 121/884 (13.7%) | no | mamba-ssm, dpo, speculative-decoding, test-time-compute, grpo-r1 | retnet, kan, bitnet-158, mixture-of-depths, infini-attention |
| escape-q0.95 | 14d | 130/884 (14.7%) | no | mamba-ssm, dpo, speculative-decoding, test-time-compute, grpo-r1 | retnet, kan, bitnet-158, mixture-of-depths, infini-attention |
| windowed-q0.9 | 0d | 315/884 (35.6%) | no | mamba-ssm, dpo, speculative-decoding, test-time-compute, grpo-r1 | retnet, kan, bitnet-158, mixture-of-depths, infini-attention |
| windowed-q0.9 | 7d | 316/884 (35.7%) | no | mamba-ssm, dpo, speculative-decoding, test-time-compute, grpo-r1 | retnet, kan, bitnet-158, mixture-of-depths, infini-attention |
| windowed-q0.9 | 14d | 318/884 (36.0%) | no | mamba-ssm, dpo, speculative-decoding, test-time-compute, grpo-r1 | retnet, kan, bitnet-158, mixture-of-depths, infini-attention |
| windowed-q0.95 | 0d | 192/884 (21.7%) | no | mamba-ssm, dpo, speculative-decoding, test-time-compute, grpo-r1 | retnet, kan, bitnet-158, mixture-of-depths, infini-attention |
| windowed-q0.95 | 7d | 188/884 (21.3%) | no | mamba-ssm, dpo, speculative-decoding, test-time-compute, grpo-r1 | retnet, kan, bitnet-158, mixture-of-depths, infini-attention |
| windowed-q0.95 | 14d | 196/884 (22.2%) | no | mamba-ssm, dpo, speculative-decoding, test-time-compute, grpo-r1 | retnet, kan, bitnet-158, mixture-of-depths, infini-attention |

`*` = GRPO under an acceleration config: design case, excluded from recall.

## Case studies (budget-eligible configs only, lag=7d)

### accel-q0.95-s3.0 (lag 7d)

| label | fire date | anchor | age (wk) | lead vs earliest | lead vs registered | lead vs latest |
|---|---|---|---|---|---|---|
| mamba-ssm | 2024-01-12 | 2312.00752 | 6 | 3d | 76d | 140d |
| dpo | 2023-08-21 | 2305.18290 | 12 | 50d | 65d | 112d |
| speculative-decoding | 2023-10-19 | 2302.01318 | 37 | -48d | 27d | 133d |
| test-time-compute | 2023-08-09 | 2305.20050 | 10 | 338d | 400d | 400d |
| grpo-r1* | 2024-10-07 | 2402.03300 | 35 | 44d | 105d | 112d |

### accel-q0.95-s4.0 (lag 7d)

| label | fire date | anchor | age (wk) | lead vs earliest | lead vs registered | lead vs latest |
|---|---|---|---|---|---|---|
| mamba-ssm | — no fire — | | | | | |
| dpo | 2023-08-21 | 2305.18290 | 12 | 50d | 65d | 112d |
| speculative-decoding | — no fire — | | | | | |
| test-time-compute | 2024-02-07 | 2305.20050 | 36 | 156d | 218d | 218d |
| grpo-r1* | 2025-05-26 | 2402.03300 | 68 | -187d | -126d | -119d |

### accel-q0.95-s6.0 (lag 7d)

| label | fire date | anchor | age (wk) | lead vs earliest | lead vs registered | lead vs latest |
|---|---|---|---|---|---|---|
| mamba-ssm | — no fire — | | | | | |
| dpo | — no fire — | | | | | |
| speculative-decoding | — no fire — | | | | | |
| test-time-compute | 2024-10-08 | 2408.03314 | 9 | -88d | -26d | -26d |
| grpo-r1 | — no fire — | | | | | |

### accel-q0.99-s3.0 (lag 7d)

| label | fire date | anchor | age (wk) | lead vs earliest | lead vs registered | lead vs latest |
|---|---|---|---|---|---|---|
| mamba-ssm | 2024-01-12 | 2312.00752 | 6 | 3d | 76d | 140d |
| dpo | 2023-08-21 | 2305.18290 | 12 | 50d | 65d | 112d |
| speculative-decoding | 2023-10-19 | 2302.01318 | 37 | -48d | 27d | 133d |
| test-time-compute | 2023-08-09 | 2305.20050 | 10 | 338d | 400d | 400d |
| grpo-r1* | 2024-10-07 | 2402.03300 | 35 | 44d | 105d | 112d |

### accel-q0.99-s4.0 (lag 7d)

| label | fire date | anchor | age (wk) | lead vs earliest | lead vs registered | lead vs latest |
|---|---|---|---|---|---|---|
| mamba-ssm | — no fire — | | | | | |
| dpo | 2023-08-21 | 2305.18290 | 12 | 50d | 65d | 112d |
| speculative-decoding | — no fire — | | | | | |
| test-time-compute | 2024-02-07 | 2305.20050 | 36 | 156d | 218d | 218d |
| grpo-r1* | 2025-05-26 | 2402.03300 | 68 | -187d | -126d | -119d |

### accel-q0.99-s6.0 (lag 7d)

| label | fire date | anchor | age (wk) | lead vs earliest | lead vs registered | lead vs latest |
|---|---|---|---|---|---|---|
| mamba-ssm | — no fire — | | | | | |
| dpo | — no fire — | | | | | |
| speculative-decoding | — no fire — | | | | | |
| test-time-compute | 2024-10-08 | 2408.03314 | 9 | -88d | -26d | -26d |
| grpo-r1 | — no fire — | | | | | |


## Caveats (pre-registered; protocol.yaml)

- S2 graph is today's vintage replayed into the past: optimistic bias, direction known, magnitude bounded by the recall bridge (separate doc).
- Citing-paper v1 dates: citations are not knowable at v1 (indexing lag) — hence the lag columns; 0d is the bound, 7d/14d the honest rows.
- arXiv-only citers everywhere: S2 headline citation counts are ~2x the series used here.
- Curated non-winners measure alert allocation, not correctness — several of them genuinely burst (that's why they were chosen).
- n=5 labels: a 5/5 recall has a Clopper-Pearson 95% lower bound of ~48%. These are case studies, not a recall estimate.
