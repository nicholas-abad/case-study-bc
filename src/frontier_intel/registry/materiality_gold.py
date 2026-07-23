"""[PURE] Scoring the Phase-1 filter against the frozen recent-materiality gold.

The single definition of the confusion math, shared by the CLI scorer
(scripts/score_recent_gold.py) and the dashboard export — one place computes
precision/recall/noise-rejection, everything else displays it.

  material  = gold investment OR ai_team == yes (any persona-material content)
  surfaced  = the item's url produced >=1 grounded insight (extraction + the
              verbatim-quote gate kept it)

Directional (small n) — counts, not a validated rate; callers must carry that
caveat forward.
"""

from __future__ import annotations

from pathlib import Path

import yaml

GOLD_PATH = Path("eval/labels/recent_materiality_gold.yaml")


def load_gold(path: Path = GOLD_PATH) -> dict:
    with open(path) as f:
        return yaml.safe_load(f)


def confusion(items: list[dict], kept: set[str]) -> dict:
    """Confusion counts + rates for one lane tier vs the surfaced-url set."""
    tp = fp = fn = tn = 0
    for i in items:
        material = bool(i["investment"]) or bool(i["ai_team"])
        surfaced = i["url"] in kept
        if material and surfaced:
            tp += 1
        elif not material and surfaced:
            fp += 1
        elif material and not surfaced:
            fn += 1
        else:
            tn += 1
    prec = tp / (tp + fp) if (tp + fp) else float("nan")
    rec = tp / (tp + fn) if (tp + fn) else float("nan")
    noise_rej = tn / (tn + fp) if (tn + fp) else float("nan")
    return {"n": len(items), "tp": tp, "fp": fp, "fn": fn, "tn": tn,
            "precision": prec, "recall": rec, "noise_rejection": noise_rej}
