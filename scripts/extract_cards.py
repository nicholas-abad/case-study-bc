"""Gated insight extraction — model/system cards -> structured cited insights.

Reads the model_cards we've ingested (the richest text we have) and extracts
grounded insights. DRY-RUN BY DEFAULT: lists the cards it would process + an
estimate; calls nothing. --live spends (no web_search, so cheap — a few cents/
card) and stores insights. Needs ANTHROPIC_API_KEY.

  uv run python scripts/extract_cards.py             # dry: plan
  uv run python scripts/extract_cards.py --live --limit 5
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


def _post_items(conn, limit=None) -> list[ContentItem]:
    """Engagement-gated X posts: only posts at >= 2x their handle's median likes
    (the validated crowd-materiality filter — the free signal decides where the
    paid model spends) and with enough text to ground a quote against."""
    rows = conn.execute(
        """SELECT x.handle, x.lab_key, x.post_id, x.text, x.likes
           FROM x_posts x
           JOIN (SELECT handle, AVG(likes) AS med FROM (
                     SELECT handle, likes, ROW_NUMBER() OVER
                         (PARTITION BY handle ORDER BY likes) AS rn,
                         COUNT(*) OVER (PARTITION BY handle) AS n
                     FROM x_posts WHERE likes IS NOT NULL)
                 WHERE rn IN ((n+1)/2, (n+2)/2) GROUP BY handle) m
             ON m.handle = x.handle
           WHERE x.likes >= 2 * MAX(m.med, 1) AND LENGTH(x.text) >= 60
           ORDER BY x.likes DESC"""
    ).fetchall()
    items = [
        ContentItem(
            r["lab_key"] or "unknown",
            "x_post",
            f"https://x.com/{r['handle']}/status/{r['post_id']}",
            r["text"],
        )
        for r in rows
    ]
    return items[:limit] if limit else items


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--live", action="store_true")
    ap.add_argument("--limit", type=int, default=None)
    args = ap.parse_args()

    conn = connect()
    # model-per-task routing (the tokenomics story): dense cards -> frontier model;
    # short engagement-gated posts -> fast cheap model. Grounding gate covers both.
    batches = [
        ("cards", _card_items(conn, args.limit), task_model("extract")),
        ("x-posts", _post_items(conn, args.limit), task_model("extract_post")),
    ]
    if not args.live:
        for label, items, model in batches:
            print(f"DRY RUN — {len(items)} {label} -> {model}:")
            for it in items[:12]:
                head = " ".join(it.text.split())[:48]
                print(f"  {it.lab_key:16} {it.source_type:12} {len(it.text):>6} chars  {head}")
            if len(items) > 12:
                print(f"  ... +{len(items) - 12} more")
        print("\npass --live to extract (needs ANTHROPIC_API_KEY + budget).")
        return

    from frontier_intel.llm.client import make_live_caller

    caller = make_live_caller(conn)
    now = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    print(f"budget before ${budget.spent_usd(conn):.2f}/{budget.CEILING_USD:.2f}")
    for label, items, model in batches:
        outcomes = run_extraction(conn, caller, items, model=model, now=now)
        kept = sum(len(o.kept) for o in outcomes)
        dropped = sum(o.dropped_unfaithful for o in outcomes)
        print(f"\n[{label} -> {model}] {kept} grounded insights; "
              f"{dropped} dropped ungrounded; budget ${budget.spent_usd(conn):.2f}")
        for o in outcomes:
            for ins in o.kept[:3]:
                print(f"  [{ins.lab_key}/{ins.kind}] {ins.summary[:90]}")


if __name__ == "__main__":
    main()
