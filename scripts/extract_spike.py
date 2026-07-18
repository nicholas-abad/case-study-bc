"""Gated insight extraction — model/system cards -> structured cited insights.

Reads the model_cards we've ingested (the richest text we have) and extracts
grounded insights. DRY-RUN BY DEFAULT: lists the cards it would process + an
estimate; calls nothing. --live spends (no web_search, so cheap — a few cents/
card) and stores insights. Needs ANTHROPIC_API_KEY.

  uv run python scripts/extract_spike.py             # dry: plan
  uv run python scripts/extract_spike.py --live --limit 5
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

from frontier_intel.extraction.agent import ContentItem, run_extraction  # noqa: E402
from frontier_intel.llm import budget  # noqa: E402
from frontier_intel.llm.models_config import task_model  # noqa: E402
from frontier_intel.storage import connect  # noqa: E402

load_dotenv()


def _card_items(conn, limit=None) -> list[ContentItem]:
    q = ("SELECT lab_key, kind, url, text FROM model_cards "
         "WHERE text IS NOT NULL AND LENGTH(text) > 200 ORDER BY downloads DESC NULLS LAST")
    rows = conn.execute(q).fetchall()
    items = [ContentItem(r["lab_key"], r["kind"], r["url"], r["text"]) for r in rows]
    return items[:limit] if limit else items


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--live", action="store_true")
    ap.add_argument("--limit", type=int, default=None)
    args = ap.parse_args()

    conn = connect()
    items = _card_items(conn, args.limit)
    if not args.live:
        print(f"DRY RUN — {len(items)} cards with text to extract from:")
        for it in items:
            print(f"  {it.lab_key:16} {it.source_type:12} {len(it.text):>6} chars  {it.source_url}")
        print("\npass --live to extract (needs ANTHROPIC_API_KEY + budget).")
        return

    from frontier_intel.llm.client import make_live_caller

    model = task_model("extract")  # unknown task -> the default model (Opus 4.8)
    caller = make_live_caller(conn)
    now = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    print(f"model {model} | budget before ${budget.spent_usd(conn):.2f}/{budget.CEILING_USD:.2f}")
    outcomes = run_extraction(conn, caller, items, model=model, now=now)
    kept = sum(len(o.kept) for o in outcomes)
    dropped = sum(o.dropped_unfaithful for o in outcomes)
    print(f"\nextracted {kept} grounded insights; dropped {dropped} ungrounded "
          f"(hallucination gate); budget after ${budget.spent_usd(conn):.2f}\n")
    for o in outcomes:
        for ins in o.kept:
            print(f"  [{ins.lab_key}/{ins.kind}] {ins.summary}")


if __name__ == "__main__":
    main()
