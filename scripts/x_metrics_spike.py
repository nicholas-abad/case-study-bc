"""Gated X visibility lookup — fetch follower/authority metrics for register handles.

The licensed, pay-per-use X API (NOT scraping). DRY-RUN BY DEFAULT: prints the
handles + a cost estimate and calls NOTHING. --live spends (~$0.010/handle) and
stores metrics to x_user_metrics for the (later) visibility axis.

  uv run python scripts/x_metrics_spike.py            # dry: plan + cost estimate
  uv run python scripts/x_metrics_spike.py --live     # spend (~$0.16 for xAI's 16)

Live needs X_BEARER_TOKEN in .env + purchased credits. Data is treated like PDL:
non-committable, gated, refreshed in place (never a fact, a point-in-time metric).
"""

from __future__ import annotations

import argparse
import logging
import os
import sys
from datetime import UTC, datetime

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s %(message)s")
logging.getLogger("httpx").setLevel(logging.WARNING)

from dotenv import load_dotenv  # noqa: E402

from frontier_intel.ingestion.x.client import XClient  # noqa: E402
from frontier_intel.ingestion.x.parse import not_found, parse_users  # noqa: E402
from frontier_intel.storage import connect  # noqa: E402

load_dotenv()


def _handles(conn) -> list[tuple[str, int | None]]:
    """(handle, entity_id) for every distinct X handle in the register."""
    return [
        (r["value"], r["entity_id"])
        for r in conn.execute(
            "SELECT DISTINCT value, entity_id FROM identities WHERE namespace='x' ORDER BY value"
        )
    ]


def _store(conn, profiles, handle_to_eid, now) -> int:
    for p in profiles:
        conn.execute(
            """INSERT INTO x_user_metrics
                 (handle, entity_id, user_id, name, followers, following, tweets, listed,
                  verified, retrieved_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
               ON CONFLICT(handle) DO UPDATE SET
                 entity_id=COALESCE(excluded.entity_id, x_user_metrics.entity_id),
                 user_id=excluded.user_id, name=excluded.name, followers=excluded.followers,
                 following=excluded.following, tweets=excluded.tweets, listed=excluded.listed,
                 verified=excluded.verified, retrieved_at=excluded.retrieved_at""",
            (p.handle, handle_to_eid.get(p.handle), p.user_id, p.name, p.followers,
             p.following, p.tweets, p.listed, 1 if p.verified else 0, now),
        )
    conn.commit()
    return len(profiles)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--live", action="store_true")
    ap.add_argument("--limit", type=int, default=None)
    args = ap.parse_args()

    conn = connect()
    pairs = _handles(conn)
    if args.limit:
        pairs = pairs[: args.limit]
    handles = [h for h, _ in pairs]
    handle_to_eid = dict(pairs)

    est = XClient.estimate_cost(len(handles))
    if not args.live:
        print(f"DRY RUN — {len(handles)} X handles, estimated ${est:.2f} (~$0.010/lookup):")
        for h in handles:
            print(f"  @{h}")
        print("\npass --live to spend (needs X_BEARER_TOKEN + credits).")
        return

    client = XClient()
    try:
        resp = client.lookup_users(handles)  # ≤100; xAI set is 16
    finally:
        client.close()
    profiles = parse_users(resp)
    missing = not_found(resp)
    now = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    n = _store(conn, profiles, handle_to_eid, now)
    print(
        f"\nstored {n} X profiles (spent ~${client.spent_usd:.2f}); "
        f"not found: {missing or 'none'}"
    )
    for p in sorted(profiles, key=lambda p: p.followers or 0, reverse=True):
        v = " ✓" if p.verified else ""
        print(f"  @{p.handle:18} followers={p.followers:>10,}  listed={p.listed:>6}{v}  {p.name}")


if __name__ == "__main__":
    main()
