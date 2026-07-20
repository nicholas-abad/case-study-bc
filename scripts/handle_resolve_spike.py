"""Gated ④ web-search handle resolver — find X handles for top-N ranked people.

Bounded LLM + web_search, one verified handle per person, budget-ledgered.
DRY-RUN BY DEFAULT: lists the people it WOULD resolve (top-N ranked, missing an
X handle) and estimates spend; calls nothing. --live spends (~$0.17/person, like
the moves verifier) and attaches model-verified handles (tier='med').

  uv run python scripts/handle_resolve_spike.py                 # dry: plan
  uv run python scripts/handle_resolve_spike.py --live --limit 5

Only people already ranked on CONTRIBUTION get resolved — visibility matters
only for people who could appear in a report. Live needs ANTHROPIC_API_KEY.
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
logging.getLogger("LiteLLM").setLevel(logging.WARNING)

from dotenv import load_dotenv  # noqa: E402

from frontier_intel.llm import budget  # noqa: E402
from frontier_intel.llm.models_config import task_model  # noqa: E402
from frontier_intel.registry import discover  # noqa: E402
from frontier_intel.registry.handle_agent import run_handle_resolution  # noqa: E402
from frontier_intel.storage import connect  # noqa: E402

load_dotenv()
APPROX_USD_PER_PERSON = 0.17  # measured for the moves verifier (search-heavy turns)


def _top_n_missing_handle(conn, n: int) -> list[dict]:
    """Top-N contribution-ranked people who have NO X handle yet, with entity_id."""
    from frontier_intel.registry import scoring

    out: list[dict] = []
    for z in scoring.rank(discover.load_contributor_signals(conn)):
        row = conn.execute(
            "SELECT id FROM entities WHERE kind='person' AND canonical_name=?", (z.name,)
        ).fetchone()
        if not row:
            continue
        has_x = conn.execute(
            "SELECT 1 FROM identities WHERE entity_id=? AND namespace='x' LIMIT 1", (row["id"],)
        ).fetchone()
        if has_x:
            continue
        out.append({"entity_id": row["id"], "name": z.name})
        if len(out) >= n:
            break
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--live", action="store_true")
    ap.add_argument("--limit", type=int, default=10)
    args = ap.parse_args()

    conn = connect()
    people = _top_n_missing_handle(conn, args.limit)
    est = len(people) * APPROX_USD_PER_PERSON

    if not args.live:
        print(f"DRY RUN — {len(people)} top-ranked people missing an X handle "
              f"(est ~${est:.2f} @ ~${APPROX_USD_PER_PERSON}/person):")
        for p in people:
            print(f"  {p['name']}")
        print("\npass --live to resolve (needs ANTHROPIC_API_KEY + budget).")
        return

    from frontier_intel.llm.client import make_live_caller

    model = task_model("moves_verify")  # same search-capable model
    caller = make_live_caller(conn)
    now = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    print(f"model {model} | budget before ${budget.spent_usd(conn):.2f}/{budget.CEILING_USD:.2f}")
    outcomes = run_handle_resolution(conn, caller, people, model=model, now=now)
    attached = [o for o in outcomes if o.status == "attached"]
    print(f"\nattached {len(attached)}/{len(outcomes)} handles "
          f"(budget after ${budget.spent_usd(conn):.2f}):")
    for o in outcomes:
        tag = f"@{o.handle} {o.profile_url}" if o.status == "attached" else o.status
        print(f"  {o.person:26} {tag}")


if __name__ == "__main__":
    main()
