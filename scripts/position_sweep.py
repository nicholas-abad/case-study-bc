"""Which author-position model ranks contributors best? Measure, don't assert.

Re-derives position_credit under each candidate model (flat first/last, U-shapes,
front-only) from the RETAINED per-report positions (report_authorships) — no
re-discovery needed — holds every other signal + the log transform fixed, and
reports gold role-separation AUC. The data picks the position model.

Usage: uv run python scripts/position_sweep.py
"""

from __future__ import annotations

import dataclasses
import os
import sys

import yaml

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from frontier_intel.registry import discover, scoring  # noqa: E402
from frontier_intel.registry.resolution import normalize_person  # noqa: E402
from frontier_intel.storage import connect  # noqa: E402


def main() -> None:
    gold = yaml.safe_load(open("eval/labels/register_gold.yaml"))
    roles = {
        normalize_person(p["name"]): p["role"]
        for p in gold.get("held_out_people", [])
        if p.get("role") in ("lead", "layer_below")
    }
    conn = connect()
    signals = discover.load_contributor_signals(conn)
    authorships = discover.load_report_authorships(conn)
    if not signals:
        print("no contributor_signals — run scripts/register_eval_live.py first.")
        return
    if not authorships:
        print("no report_authorships — re-run scripts/register_eval_live.py to populate them.")
        return

    print(f"{len(signals)} people; {len(authorships)} with report positions; "
          f"{len(roles)} gold roles\n")
    print(f"{'position model':12} {'AUC':>6}  top-5 by score")
    for name, fn in scoring.POSITION_MODELS.items():
        # re-derive position_credit for each person from the retained raw positions
        rescored = [
            dataclasses.replace(
                s,
                position_credit=sum(
                    fn(pos, n) for (pos, n, alpha) in authorships.get(s.name, []) if not alpha
                ),
            )
            for s in signals
        ]
        ranked = scoring.rank(rescored, transform="log")
        scores = {z.name: z.score for z in ranked}
        auc, _n_lead, _n_low = scoring.role_separation_auc(scores, roles)
        top5 = ", ".join(z.name for z in ranked[:5])
        flag = "  <- default" if name == scoring.DEFAULT_POSITION_MODEL else ""
        print(f"{name:12} {auc:6.3f}  {top5}{flag}")


if __name__ == "__main__":
    main()
