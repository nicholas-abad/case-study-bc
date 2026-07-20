"""Gated runner for the moves agent — two modes, dry by default.

  verify   (default) work the move_leads verification queue: each unverified
           lead gets a bounded cited web-search; confirmed/rejected flips the
           lead's status (committed per lead). THE way staged leads become
           facts the eval can score.
  discover open sweep: "has PERSON moved recently?" for named people; cited
           finds are staged AND confirmed (born verified).

SPENDS REAL MONEY ONLY WITH --live (hard-capped by llm.budget.CEILING_USD;
every turn is a ledger row). Without it: prints the queue/plan + estimate.

  uv run python scripts/moves_agent_spike.py                       # dry: verify queue
  uv run python scripts/moves_agent_spike.py --live --limit 3      # spike: 3 leads
  uv run python scripts/moves_agent_spike.py --mode discover --person "Jerry Tworek" --live
"""

from __future__ import annotations

import argparse
import logging
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s %(message)s")
logging.getLogger("httpx").setLevel(logging.WARNING)

from frontier_intel.llm import budget  # noqa: E402
from frontier_intel.moves.agent import run_lead_verification, run_moves_agent  # noqa: E402
from frontier_intel.registry.leads import load_leads  # noqa: E402
from frontier_intel.storage import connect  # noqa: E402

MODEL = "anthropic/claude-opus-4-8"
PROBE = ["Jerry Tworek", "Ilya Sutskever", "Oriol Vinyals"]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=("verify", "discover"), default="verify")
    ap.add_argument("--live", action="store_true", help="actually call the API (spends budget)")
    ap.add_argument("--limit", type=int, default=None, help="max leads/people this run")
    ap.add_argument("--person", action="append", help="discover mode: override the probe set")
    ap.add_argument("--lead-id", action="append", type=int, help="verify mode: specific lead id(s)")
    args = ap.parse_args()

    conn = connect()
    if args.mode == "verify":
        queue = load_leads(conn, status="unverified")
        if args.lead_id:
            queue = [r for r in queue if r["id"] in set(args.lead_id)]
        if args.limit:
            queue = queue[: args.limit]
        if not args.live:
            print(f"DRY RUN — verification queue: {len(queue)} unverified lead(s)")
            for r in queue[:20]:
                frm = f"{r['from_org']} -> " if r["from_org"] else ""
                print(f"  [{r['id']:>4}] [{r['source']:10}] {r['person']:26} {frm}{r['to_org']}")
            print(
                f"\nestimate ~${0.18 * len(queue):.2f} (~$0.15-0.20/lead, measured live: "
                "search results bill as input tokens); "
                f"budget ${budget.spent_usd(conn):.2f}/{budget.CEILING_USD:.2f}"
            )
            return
        from frontier_intel.llm.client import make_live_caller

        outcomes = run_lead_verification(
            conn, make_live_caller(conn), model=MODEL, limit=args.limit, lead_ids=args.lead_id
        )
        print(f"\nverified {len(outcomes)} lead(s):")
        for o in outcomes:
            line = f"  [{o.lead_id:>4}] {o.person:26} -> {o.to_org:24} {o.verdict.upper():12}"
            if o.source_url:
                line += f" {o.source_url[:60]}"
            print(line)
        print(f"budget after: ${budget.spent_usd(conn):.2f}/{budget.CEILING_USD:.2f}")
        return

    people = args.person or PROBE
    if args.limit:
        people = people[: args.limit]
    if not args.live:
        print(f"DRY RUN — discover sweep over {len(people)}: {', '.join(people)}")
        print(
            f"estimate ~${0.05 * len(people):.2f}; "
            f"budget ${budget.spent_usd(conn):.2f}/{budget.CEILING_USD:.2f}"
        )
        return
    from frontier_intel.llm.client import make_live_caller

    result = run_moves_agent(make_live_caller(conn), people=people, model=MODEL, conn=conn)
    for v in result.verdicts:
        line = f"  {v.person:24} {v.status:10} ({v.turns} turns, ${v.cost_usd:.3f})"
        if v.move:
            line += f"\n      -> {v.move.to}  [{v.move.date}]  {v.move.source_url}"
        print(line)
    print(
        f"cited moves staged+confirmed: {len(result.moves)} | "
        f"budget ${budget.spent_usd(conn):.2f}/{budget.CEILING_USD:.2f}"
    )


if __name__ == "__main__":
    main()
