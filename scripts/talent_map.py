"""The contribution × visibility talent map — surface the hidden gems, honestly.

Combines the two axes for the top-N contribution-ranked people and classifies each
into a quadrant. A person with NO visibility signal is 'unmeasured' (a data gap),
NOT a false 'hidden gem' — the map never brands an unmeasured person as alpha.

  uv run python scripts/talent_map.py [--top 40] [--c-hi 0.40] [--v-hi 0.25]
"""

from __future__ import annotations

import argparse
import os
import sys
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from frontier_intel.registry import discover, scoring, visibility  # noqa: E402
from frontier_intel.storage import connect  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--top", type=int, default=40)
    ap.add_argument("--c-hi", type=float, default=0.40)
    ap.add_argument("--v-hi", type=float, default=0.25)
    args = ap.parse_args()

    conn = connect()
    ranked = scoring.rank(discover.load_contributor_signals(conn))
    vis = {s.name: visibility.score(s).score for s in visibility.load_visibility_signals(conn)}

    rows = []
    for z in ranked[: args.top]:
        v = vis.get(z.name)  # None if unmeasured
        q = visibility.classify(z.score, v, c_hi=args.c_hi, v_hi=args.v_hi)
        rows.append((z.name, z.score, v, q))

    counts = Counter(q for *_, q in rows)
    print(f"top {args.top} by contribution · thresholds c>={args.c_hi} v>={args.v_hi}")
    print(f"quadrants: {dict(counts)}\n")
    print(f"{'person':26} {'contrib':>7} {'visibility':>11}  quadrant")
    for name, c, v, q in rows:
        vs = f"{v:.3f}" if v is not None else "  —  (no data)"
        mark = "  ◀ HIDDEN GEM" if q == "hidden_gem" else ""
        print(f"{name:26} {c:>7.3f} {vs:>11}  {q}{mark}")

    gems = [r for r in rows if r[3] == "hidden_gem"]
    unmeasured = [r for r in rows if r[3] == "unmeasured"]
    print(f"\nHIDDEN GEMS (high contribution, measured-low visibility): {len(gems)}")
    print(f"UNMEASURED (high contribution, no visibility data — resolve handles to place): "
          f"{len(unmeasured)}")


if __name__ == "__main__":
    main()
