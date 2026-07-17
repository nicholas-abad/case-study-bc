"""Gated runner for the podcast transcript pass (layer 2).

SPENDS REAL MONEY ONLY WITH --live (one bounded, windowed call per register-
matched episode with a fetchable transcript; ~$0.01-0.02 each, hard-capped by
llm.budget.CEILING_USD). Without --live: prints the queue + estimate, no calls.

  uv run python scripts/podcast_extract_live.py            # dry: queue + estimate
  uv run python scripts/podcast_extract_live.py --live --limit 10
"""

from __future__ import annotations

import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from frontier_intel.ingestion.podcast.extract import (  # noqa: E402
    TRANSCRIPT_FETCHERS,
    jobs,
    run_extract,
)
from frontier_intel.llm import budget  # noqa: E402
from frontier_intel.storage import connect  # noqa: E402

MODEL = "anthropic/claude-opus-4-8"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--live", action="store_true", help="actually call the API (spends budget)")
    ap.add_argument("--limit", type=int, default=None, help="max episodes this run")
    args = ap.parse_args()

    conn = connect()
    queue = jobs(conn, shows=tuple(TRANSCRIPT_FETCHERS))
    if args.limit:
        queue = queue[: args.limit]
    if not args.live:
        print(
            f"DRY RUN — no API calls. Queue: {len(queue)} episodes "
            f"(transcript-bearing shows: {', '.join(TRANSCRIPT_FETCHERS)})"
        )
        for j in queue[:15]:
            print(f"  [{j.show:22}] {', '.join(j.names)[:36]:36} | {j.title[:56]}")
        print(
            f"\nestimate ~${0.02 * len(queue):.2f} at ~$0.02/episode; "
            f"budget: ${budget.spent_usd(conn):.2f} spent / ${budget.CEILING_USD:.2f} ceiling"
        )
        return

    from frontier_intel.llm.client import make_live_caller

    caller = make_live_caller(conn)
    report = run_extract(conn, caller, model=MODEL, limit=args.limit)
    print(
        f"\nprocessed={report.episodes_processed} roles_promoted={report.roles_promoted} "
        f"skipped_no_transcript={report.skipped_no_transcript}"
    )
    print(f"budget after: ${budget.spent_usd(conn):.2f} / ${budget.CEILING_USD:.2f}")
    if report.moves:
        print(f"\nCITED MOVE LEADS ({len(report.moves)}):")
        for m in report.moves:
            print(f"  {m['person']:24} -> {m['to_org']:28} [{m['show']}] {m['when_hint'] or ''}")
            print(f'      "{m["quote"][:110]}"')


if __name__ == "__main__":
    main()
