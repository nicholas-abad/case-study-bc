"""Sensitivity + ablation analysis for the contributor score's weights.

The weights are a hand-set prior (the functional forms were AUC-selected; the six
weights were reasoned, not fitted — fitting 6 weights on ~18 gold labels would
overfit). This asks the defensible question instead: **does the ranking depend on
the exact weights?** If the top tiers and the role-separation AUC are stable across
a wide range of weightings, the conclusions don't hinge on hand-tuned constants.

  (1) Perturbation sweep  — jitter every weight +-50%, renormalize, re-rank; report
                            top-N overlap with the default ranking + the AUC spread.
  (2) Leave-one-out       — zero each signal, renormalize; the AUC drop is that
                            signal's marginal value (does it earn its place?).

Pure computation, no LLM, no spend.  uv run python scripts/scoring_sensitivity.py
"""

from __future__ import annotations

import os
import random
import sys
from pathlib import Path

import yaml

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from frontier_intel.registry import discover, scoring  # noqa: E402
from frontier_intel.registry.resolution import normalize_person  # noqa: E402
from frontier_intel.storage import connect  # noqa: E402

SEED = 1
N_DRAWS = 2000
JITTER = 0.5  # +-50% multiplicative jitter per weight


def _gold_roles() -> dict[str, str]:
    g = yaml.safe_load(Path("eval/labels/register_gold.yaml").read_text())
    return {
        normalize_person(p["name"]): p["role"]
        for p in g.get("held_out_people", [])
        if p.get("role") in ("lead", "layer_below")
    }


def _auc(ranked: list[scoring.Scored], roles: dict[str, str]) -> float:
    scores = {normalize_person(z.name): z.score for z in ranked}
    return scoring.role_separation_auc(scores, roles)[0]


def _rank_with(signals, weights) -> list[scoring.Scored]:
    saved = dict(scoring.WEIGHTS)
    scoring.WEIGHTS.clear()
    scoring.WEIGHTS.update(weights)
    try:
        return scoring.rank(signals)
    finally:
        scoring.WEIGHTS.clear()
        scoring.WEIGHTS.update(saved)


def _norm(w: dict[str, float]) -> dict[str, float]:
    total = sum(w.values())
    return {k: v / total for k, v in w.items()}


def _overlap(a: list[scoring.Scored], b: list[scoring.Scored], k: int) -> int:
    return len({z.name for z in a[:k]} & {z.name for z in b[:k]})


def main() -> None:
    conn = connect()
    signals = discover.load_contributor_signals(conn)
    roles = _gold_roles()
    default = dict(scoring.WEIGHTS)

    base = scoring.rank(signals)
    base_auc = _auc(base, roles)
    base_rank = {z.name: i for i, z in enumerate(base)}
    print(f"people scored: {len(base)}  |  default AUC: {base_auc:.3f}  "
          f"(n_lead+layer = {sum(1 for _ in roles)})\n")

    # (1) perturbation sweep
    rng = random.Random(SEED)
    ov10, ov25, ov50, aucs, shifts = [], [], [], [], []
    for _ in range(N_DRAWS):
        w = _norm({k: v * (1 + rng.uniform(-JITTER, JITTER)) for k, v in default.items()})
        r = _rank_with(signals, w)
        ov10.append(_overlap(base, r, 10))
        ov25.append(_overlap(base, r, 25))
        ov50.append(_overlap(base, r, 50))
        aucs.append(_auc(r, roles))
        rr = {z.name: i for i, z in enumerate(r)}
        shifts.append(sorted(abs(base_rank[n] - rr[n]) for n in base_rank)[len(base_rank) // 2])

    def pct(xs, p):
        return sorted(xs)[int(p * (len(xs) - 1))]

    print(f"(1) PERTURBATION SWEEP — {N_DRAWS} random weightings, each weight +-{int(JITTER*100)}%")
    print(f"    top-10 overlap:  median {pct(ov10,.5)}/10   worst {min(ov10)}/10")
    print(f"    top-25 overlap:  median {pct(ov25,.5)}/25   worst {min(ov25)}/25")
    print(f"    top-50 overlap:  median {pct(ov50,.5)}/50   worst {min(ov50)}/50")
    print(f"    median rank shift (of {len(base)}): median {pct(shifts,.5)}   worst {max(shifts)}")
    print(f"    role-separation AUC: median {pct(aucs,.5):.3f}   "
          f"range [{min(aucs):.3f}, {max(aucs):.3f}]")
    print(f"    (default AUC {base_auc:.3f} sits inside that band)\n")

    # (2) leave-one-signal-out
    print("(2) LEAVE-ONE-SIGNAL-OUT — zero each weight, renormalize the rest")
    print(f"    full model AUC: {base_auc:.3f}")
    for sig in default:
        w = _norm({k: (0.0 if k == sig else v) for k, v in default.items()})
        a = _auc(_rank_with(signals, w), roles)
        print(f"    drop {sig:13} -> AUC {a:.3f}  ({a - base_auc:+.3f})")


if __name__ == "__main__":
    main()
