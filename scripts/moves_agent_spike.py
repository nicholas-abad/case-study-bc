"""Gated spike for the bounded cited moves-agent.

Purpose: confirm end-to-end that (a) Anthropic's server-side web_search tool
passes through litellm on complete_turn, and (b) the cite-or-drop gate yields
sourced moves — on a SMALL probe set, before any full-scale sweep.

SPENDS REAL MONEY ONLY WITH --live. Without it, this prints the plan and the
per-person budget estimate and exits (no API calls). Live spend is ledgered and
hard-capped by llm.budget.CEILING_USD.

  uv run python scripts/moves_agent_spike.py                 # dry: plan only
  uv run python scripts/moves_agent_spike.py --live          # probe set, live
  uv run python scripts/moves_agent_spike.py --live --person "Jerry Tworek"
"""

from __future__ import annotations

import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from frontier_intel.llm import budget  # noqa: E402
from frontier_intel.llm.client import make_live_caller  # noqa: E402
from frontier_intel.moves.agent import MAX_TURNS, run_moves_agent  # noqa: E402
from frontier_intel.storage import connect  # noqa: E402

MODEL = "anthropic/claude-opus-4-8"
# A small probe: two known founder-exits invisible to the free lane (destinations
# OpenAlex doesn't index) + one non-mover as a negative control.
PROBE = ["Jerry Tworek", "Ilya Sutskever", "Oriol Vinyals"]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--live", action="store_true", help="actually call the API (spends budget)")
    ap.add_argument("--person", action="append", help="override the probe set (repeatable)")
    ap.add_argument("--max-turns", type=int, default=MAX_TURNS)
    args = ap.parse_args()
    people = args.person or PROBE

    if not args.live:
        print("DRY RUN — no API calls. Pass --live to spend.")
        print(f"  model      : {MODEL}")
        print(f"  people ({len(people)}): {', '.join(people)}")
        print(f"  max turns  : {args.max_turns}/person")
        print(f"  budget     : ceiling ${budget.CEILING_USD:.2f} (hard cap, ledgered)")
        print("\nThis validates web_search passthrough + the cite-or-drop gate before a sweep.")
        return

    conn = connect()
    print(f"spent so far: ${budget.spent_usd(conn):.2f} / ${budget.CEILING_USD:.2f} ceiling")
    caller = make_live_caller(conn)
    result = run_moves_agent(caller, people=people, model=MODEL, max_turns=args.max_turns)

    print(f"\nverdicts ({len(result.verdicts)}), spend ${result.cost_usd:.3f}:")
    for v in result.verdicts:
        line = f"  {v.person:22} {v.status:10} ({v.turns} turns, ${v.cost_usd:.3f})"
        if v.move:
            line += f"\n      -> {v.move.to}  [{v.move.date}]  {v.move.source_url}"
        print(line)
    print(f"\ncited moves: {len(result.moves)}  |  ledger total: ${budget.spent_usd(conn):.2f}")


if __name__ == "__main__":
    main()
