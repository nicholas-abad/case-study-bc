"""Which value transform ranks contributors best? Measure, don't assert.

The signals are heavy-tailed, so the question is whether a distribution-aware
transform (log / percentile) separates gold leads from the layer-below better
than the linear saturation cap. This scores the ALREADY-materialized
contributor_signals (populate them via scripts/register_eval_live.py) under each
transform and reports role-separation AUC — the data picks the winner.

Usage: uv run python scripts/scoring_experiment.py
"""

from __future__ import annotations

import os
import sys

import yaml

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from frontier_intel.registry import discover, scoring  # noqa: E402
from frontier_intel.registry.resolution import normalize_person  # noqa: E402
from frontier_intel.storage import connect  # noqa: E402

TRANSFORMS: list[scoring.Transform] = ["linear", "log", "percentile"]


def main() -> None:
    gold = yaml.safe_load(open("eval/labels/register_gold.yaml"))
    roles = {
        normalize_person(p["name"]): p["role"]
        for p in gold.get("held_out_people", [])
        if p.get("role") in ("lead", "layer_below")
    }
    signals = discover.load_contributor_signals(connect())
    if not signals:
        print("no contributor_signals — run scripts/register_eval_live.py first.")
        return

    print(f"{len(signals)} people scored; {len(roles)} gold role labels\n")
    print(f"{'transform':11} {'AUC':>6}  {'leads':>5} {'lower':>5}   top-5 by score")
    for t in TRANSFORMS:
        ranked = scoring.rank(signals, transform=t)
        scores = {z.name: z.score for z in ranked}
        auc, n_lead, n_low = scoring.role_separation_auc(scores, roles)
        top5 = ", ".join(z.name for z in ranked[:5])
        print(f"{t:11} {auc:6.3f}  {n_lead:5d} {n_low:5d}   {top5}")


if __name__ == "__main__":
    main()
