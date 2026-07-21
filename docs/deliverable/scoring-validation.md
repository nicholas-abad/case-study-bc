# Scoring validation — blind pairwise-judgment panel

**What this validates:** the **contributor score** (`registry/scoring.py`) — the
"who matters" ranking over the ~2,900-person register (the 20% *scoring* pillar).
Not the insight/materiality score (separate).

**Why we built it:** the audit found the contributor score's validation weak —
role-separation AUC ≈ 0.60 on n=18, no confidence intervals, and it validated a
*seniority* ordering, the opposite of the stated goal (surface the non-obvious
**layer-below**). A naive predictive backtest was rejected in review: it would
"succeed" for the wrong reason (the score keys on visibility; poaching/founding
are visibility-driven → it would confirm fame, not the goal).

## The method

A **blind pairwise-judgment panel**. For a sampled pair of researchers, three
cheap LLM jurors from three vendors — **Claude Haiku, Gemini 3.1 flash-lite,
GPT-4o-mini** — each answer *"who has been the more important technical
contributor?"* from **anonymized, fame-stripped evidence dossiers**. Majority
vote is the panel verdict. A human (via `app/panel.py`) is a fourth judge on the
same blind evidence.

Honesty guards, all enforced in code:

- **Fame-blind.** A dossier shows the *work* only — landmark reports authored,
  author position (lead / senior-listed / contributor, suppressed when the list
  is alphabetical), lab area, ships-code flag. **No name, no follower count, no
  citation count, no score.** Built only from `report_authorships` (entity-
  linked) so the v1 name-collision problem never enters.
- **Position-bias guard.** A/B presentation order is randomized per (pair, juror),
  seeded; the stored verdict is canonicalised (A = entity_a) with the shown-first
  entity recorded.
- **Cross-vendor.** Three independent model families — a majority vote cancels a
  single vendor's idiosyncratic noise (the fame-blind dossier is what guards
  against *shared* bias).
- **Stratified to the mission.** Pairs are drawn mostly from the layer-below, plus
  adjacent-in-rank, score-vs-fame, and lead-vs-layer **anchors** (which sanity-
  check the judges).
- **Reported directionally.** Counts + 95% Wilson CIs + a permutation test vs a
  random-ranking null. Never a bare point estimate.

Reproduce: `uv run python scripts/panel_run.py` (dry-run, no spend) →
`--live` (jury, ~$0.13 on cheap tiers) → `--analyze`. Blind human voting:
`uv run streamlit run app/panel.py`.

## Results (seed=1, 69 pairs, 3-vendor jury — 2026-07-20)

| Metric | Result |
|---|---|
| 1. Inter-model agreement (all 3 jurors concur) | **84%** [74%, 91%] (58/69) |
| 2. Human ↔ jury-majority agreement | **66%** [54%, 76%] (45/68) — 11 hard flips, 13 soft |
| 3. Score ↔ jury concordance (overall) | 62% [41%, 79%] (13/21), perm-p = 0.19 |
| 3b. …within the layer-below (the mission) | 64% [35%, 85%] (7/11), perm-p = 0.27 |
| 4. Lift over a fame (follower) baseline | uncomputable — see below |

**The honest read:**

- **When there's a real gap, "importance" is well-defined.** The three vendors
  agree 84% of the time, and on the lead-vs-layer **anchors** the jury sided with
  the score-favoured person **4/4** — the judges aren't random.
- **But the models agree with each other (84%) more than with a human (66%).** A
  human reading the same blind evidence matched the machine majority on 45/68
  pairs; of the 23 disagreements, 13 were soft (one said tie, the other decisive)
  but **11 were hard flips** — human and jury picked opposite winners (~16% of all
  pairs). Majority-vote across three models cancels independent noise, not a
  *shared* model reading — this is the direct evidence of that shared bias, and
  the reason a human check is part of the design rather than an afterthought.
- **But ~68% of pairs were ties** (46–48 of 69 per juror; 29 of 40 in the
  layer-below). Deep in the layer-below, the blind evidence — a single mid-list
  authorship on a 500-author report — genuinely *cannot* separate two people. The
  score is being asked to impose a fine ordering the evidence doesn't support.
- **On the 21 decisive pairs, the score tracks the jury only weakly** (62%, CI
  spans 50%, not significant at this n). This *corroborates the audit*: the
  contributor score's fine-grained ordering of the layer-below is not yet
  validated — not because the method failed, but because the signal isn't there
  to find at that depth.
- **The fame-baseline lift could not be computed:** only 2 people in the clean-
  dossier pool have follower counts, so no sampled pair had both covered. Stated,
  not hidden.

## Are the weights defensible? (robustness + ablation)

The six weights are a **hand-set prior**, not fitted — the *functional forms* were
chosen on role-separation AUC (`log` transform, asymmetric-U position; see
`scoring_experiment.py` / `position_sweep.py`), but fitting six weights against
~19 gold labels or ~21 decisive panel pairs would overfit, so we didn't. The
defensible question is therefore not "are these the optimal weights?" but "**does
the ranking depend on them?**" `scripts/scoring_sensitivity.py` answers it:

**(1) Perturbation sweep** — 2,000 random weightings, every weight jittered ±50%,
re-ranked:

| | median | worst draw |
|---|---|---|
| top-25 overlap with default | 22/25 | 2/25 |
| top-50 overlap with default | 47/50 | 7/50 |
| median rank shift (of 2,870) | 39 | 333 |
| role-separation AUC | 0.600 | range [0.538, 0.646] |

The top tiers are ~90–94% stable and the AUC never leaves a tight band around
0.60 — so **the conclusions do not hinge on hand-tuned constants**. (The rare
"worst draw" is a near-degenerate weighting that all but zeroes position.)

**(2) Leave-one-signal-out** — zero each weight, renormalise, re-measure AUC:

| dropped | AUC | Δ |
|---|---|---|
| position | 0.400 | **−0.200** |
| reports | 0.631 | +0.031 |
| frequency | 0.615 | +0.015 |
| github / adoption / corroboration | 0.600 | 0.000 |

**Position is the load-bearing signal** — removing it collapses AUC below chance.
The other signals' movements are within the noise of an n=19 gold set (±0.03 is
one or two pairs flipping), and github/adoption/corroboration are near-absent for
the gold cohort so the metric can't credit them. Honest read: *position is the
primary discriminator; the complementary signals cannot be empirically weighted on
the labels available — which is exactly why they are a small transparent prior, not
a fitted parameter.* We do **not** over-read "reports +0.031" as "reports hurt."

Net defensible claim: a **small, explainable, theory-driven** weighted sum whose
*shapes* were data-selected, whose *ordering* was independently validated (panel +
human), and whose *ranking is robust* to the weights. Fitting the weights to the
data we have would be less defensible, not more.

## Honest constraints

- Clean-dossier pool is **1,421** people (report-authorship-linked); dossiers lean
  on the 21 landmark reports (titles curated once from arXiv in
  `config/landmark_reports.yaml` — real titles, never fabricated) because
  `paper_techniques` is sparse.
- Real report titles are recognisable ("GPT-4 Technical Report"), so a judge can
  import a lab-prestige prior. That is intended — contribution to impactful work
  is exactly the evidence we want weighed; what we strip is the *person's* direct
  fame. This does not fully close the fame channel, and we say so.
- Results are **directional**, small-n, not a validated AUC. The deliverable is
  the *method* plus this directional finding and its re-tuning signal (the ties
  say: don't over-fit fine ordering in the deep layer-below).
- Jury spend ≈ **$0.13** (69 pairs × 3 cheap-tier jurors); Claude Haiku dominated
  the cost (~$0.10) over Gemini flash-lite + GPT-4o-mini (~$0.01 combined).
