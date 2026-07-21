"""Score the Phase-1 signal-vs-noise filter against the FROZEN recent-materiality
gold (eval/labels/recent_materiality_gold.yaml). Free, deterministic, no LLM.

The gold labels each sampled item material/not per persona. The Phase-1 filter's
"surface" decision for an item = it kept >=1 grounded insight from it (extraction +
the verbatim-quote grounding gate). So we ask, per lane tier: did the filter keep
the items with material content and drop the pure-noise (PR/dupe) ones?

  material  = gold investment OR ai_team == yes (has ANY persona-material content)
  noise     = neither (PR, awards, dupes — should be dropped)
  surfaced  = the item's url appears in `insights` (a grounded insight survived)

Reported per tier because papers are the SECONDARY (corroboration) lane and must
not be mixed into the primary number. Directional (small n) — counts, not a
validated rate.

  uv run python scripts/score_recent_gold.py
"""

from __future__ import annotations

import os
import sys

import yaml

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from frontier_intel.storage import connect  # noqa: E402

GOLD = "eval/labels/recent_materiality_gold.yaml"


def _confusion(items: list[dict], kept: set[str]) -> dict:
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


def _fmt(c: dict) -> str:
    def pct(x):
        return f"{x:.0%}" if x == x else "n/a"
    return (f"n={c['n']:2}  surfaced-material {c['tp']}  leaked-noise {c['fp']}  "
            f"missed-material {c['fn']}  rejected-noise {c['tn']}  |  "
            f"precision {pct(c['precision'])}  recall {pct(c['recall'])}  "
            f"noise-rejection {pct(c['noise_rejection'])}")


def main() -> None:
    conn = connect()
    with open(GOLD) as f:
        g = yaml.safe_load(f)
    if not g.get("frozen_at"):
        print("WARNING: gold not frozen — this score is not pre-registered.")
    kept = {r["source_url"] for r in conn.execute("SELECT DISTINCT source_url FROM insights")}

    primary = list(g["primary_lanes"])
    secondary = list(g["secondary_lanes"])
    print(f"scored against frozen gold ({g.get('frozen_at')}) · {len(kept)} distinct "
          f"insight source_urls in the DB\n")
    print("PRIMARY lanes (X + blogs) — the headline signal-vs-noise:")
    print("  " + _fmt(_confusion(primary, kept)))
    for lane in ("x_post", "blog"):
        rows = [i for i in primary if i["lane"] == lane]
        if rows:
            print(f"    {lane:9} " + _fmt(_confusion(rows, kept)))
    print("\nSECONDARY lane (papers — corroboration, scored SEPARATELY):")
    print("  " + _fmt(_confusion(secondary, kept)))
    print("\n(material = investment OR ai_team; surfaced = a grounded insight survived. "
          "'leaked-noise' = a pure-PR/dupe item that still produced an insight — the "
          "residual the materiality SCORING floor, not extraction, must catch.)")


if __name__ == "__main__":
    main()
