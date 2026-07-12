"""Draw the frozen backtest cohort sample (protocol.yaml: cohort section).

~1,000 papers, >=100 per quarter 2022Q4-2024Q4, categories cs.LG/cs.CL/cs.AI,
via random offsets into the arXiv API listing with sortBy=submittedDate (the
default relevance sort is a silent bias — plan review). The drawn ID list is
written to eval/labels/cohort_ids.txt and COMMITTED: it is the frozen sample
regardless of later availability hiccups, and its git timestamp proves it was
drawn before any detector results existed.

Deterministic: seeded RNG (seed recorded in the output header).

Usage: uv run python scripts/sample_cohort.py [--per-quarter 112] [--seed 20260711]
"""

from __future__ import annotations

import argparse
import random
import time
from datetime import date

import feedparser
import httpx

API = "https://export.arxiv.org/api/query"
USER_AGENT = "frontier-intel/0.1 (research prototype; polite; contact via repo)"
CATEGORIES = ["cs.LG", "cs.CL", "cs.AI"]
QUARTERS = [
    (date(2022, 10, 1), date(2023, 1, 1)),
    (date(2023, 1, 1), date(2023, 4, 1)),
    (date(2023, 4, 1), date(2023, 7, 1)),
    (date(2023, 7, 1), date(2023, 10, 1)),
    (date(2023, 10, 1), date(2024, 1, 1)),
    (date(2024, 1, 1), date(2024, 4, 1)),
    (date(2024, 4, 1), date(2024, 7, 1)),
    (date(2024, 7, 1), date(2024, 10, 1)),
    (date(2024, 10, 1), date(2025, 1, 1)),
]
OUT = "eval/labels/cohort_ids.txt"
CHUNK = 20  # papers per request; per-quarter draw = several random-offset chunks


def query(client: httpx.Client, start_d: date, end_d: date, offset: int, n: int):
    cat_q = "+OR+".join(f"cat:{c}" for c in CATEGORIES)
    window = f"submittedDate:[{start_d.strftime('%Y%m%d')}0000+TO+{end_d.strftime('%Y%m%d')}0000]"
    url = (
        f"{API}?search_query=%28{cat_q}%29+AND+{window}"
        f"&start={offset}&max_results={n}&sortBy=submittedDate&sortOrder=ascending"
    )
    for attempt in range(8):
        # Politeness + growing backoff: under sustained load the export API
        # returns empty 200s / zero totals for minutes at a stretch.
        time.sleep(3 + attempt * 5)
        try:
            resp = client.get(url, timeout=60)
            resp.raise_for_status()
        except httpx.HTTPError:
            continue
        if not resp.content:
            continue
        feed = feedparser.parse(resp.text)
        total = int(getattr(feed.feed, "opensearch_totalresults", 0) or 0)
        if feed.entries or total > 0:
            return feed
    return feedparser.parse("")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--per-quarter", type=int, default=112)
    parser.add_argument("--seed", type=int, default=20260711)
    args = parser.parse_args()
    rng = random.Random(args.seed)

    client = httpx.Client(headers={"User-Agent": USER_AGENT}, follow_redirects=True)
    all_ids: list[str] = []
    try:
        for start_d, end_d in QUARTERS:
            # totalResults probe (1 result) to know the offset range
            probe = query(client, start_d, end_d, 0, 1)
            total = int(getattr(probe.feed, "opensearch_totalresults", 0) or 0)
            label = f"{start_d.year}Q{(start_d.month - 1) // 3 + 1}"
            if total < args.per_quarter:
                print(f"[{label}] only {total} papers?! export-API flake — check manually")
                continue
            quarter_ids: set[str] = set()
            chunks_needed = -(-args.per_quarter // CHUNK)
            offsets = rng.sample(range(0, max(1, total - CHUNK)), k=min(chunks_needed * 2, 40))
            for off in offsets:
                if len(quarter_ids) >= args.per_quarter:
                    break
                feed = query(client, start_d, end_d, off, CHUNK)
                for e in feed.entries:
                    raw = e.id.split("/abs/")[-1]
                    vless = raw.rpartition("v")[0] if "v" in raw.rsplit("/", 1)[-1] else raw
                    quarter_ids.add(vless)
            drawn = sorted(quarter_ids)[: args.per_quarter]
            all_ids.extend(drawn)
            print(f"[{label}] total={total} drawn={len(drawn)}")
    finally:
        client.close()

    with open(OUT, "w") as fh:
        fh.write(f"# Frozen backtest cohort sample — seed={args.seed}, drawn {date.today()}\n")
        fh.write(f"# {len(all_ids)} papers, protocol.yaml cohort spec\n")
        fh.writelines(f"{i}\n" for i in all_ids)
    print(f"[done] {len(all_ids)} cohort IDs -> {OUT} (commit this file)")


if __name__ == "__main__":
    main()
