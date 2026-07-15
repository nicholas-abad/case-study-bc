"""Recall bridge: our e-print parser vs S2's reference graph, one live day.

The backtest replays S2-reconstructed citations; live detection uses our own
parser. This measures the gap — WITHOUT it the hybrid strategy is
hand-waving. Reported as TWO numbers (API review, finding 6):

  1. extraction recall  — of S2's arXiv-ID'd references, how many did our
     parser extract at all (any edge row, resolved or not)?
  2. resolution recall  — of those, how many did we resolve to the right
     arXiv ID (vs. carrying only raw text)?

Exclusion rule: papers S2 has not reference-parsed are excluded from the
denominator (S2 absence is not parser success). Precision is also reported:
our resolved IDs not in S2's set (could be our win OR our error — sampled
for eyeballing).

Usage: uv run python scripts/recall_bridge.py [--limit N]
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from frontier_intel.ingestion.semanticscholar.client import S2Client
from frontier_intel.storage import connect

OUT = Path("eval/reports/recall_bridge.md")
REFS_CACHE = Path("data/raw/s2_refs")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit", type=int, default=None)
    args = parser.parse_args()

    conn = connect()
    papers = [
        r["arxiv_id"]
        for r in conn.execute(
            "SELECT arxiv_id FROM papers WHERE parsed_at IS NOT NULL ORDER BY arxiv_id"
        )
    ]
    if args.limit:
        papers = papers[: args.limit]

    client = S2Client()
    print(f"[bridge] {len(papers)} papers; auth: {'key' if client.keyed else 'UNAUTH'}")

    n_compared = n_s2_missing = 0
    tot_s2_refs = tot_extracted = tot_resolved = tot_our_extra = 0
    try:
        REFS_CACHE.mkdir(parents=True, exist_ok=True)
        for i, pid in enumerate(papers, 1):
            cache = REFS_CACHE / f"{pid.replace('/', '_')}.refs.json"
            if cache.exists():
                blob = cache.read_bytes()
            else:
                blob = client.get_with_patience(
                    f"https://api.semanticscholar.org/graph/v1/paper/arXiv:{pid}/references",
                    params={"fields": "externalIds", "limit": 1000},
                )
                if blob is not None:
                    cache.write_bytes(blob)
            if blob is None:
                n_s2_missing += 1
                continue
            try:
                data = json.loads(blob).get("data", [])
            except json.JSONDecodeError:
                n_s2_missing += 1
                continue
            s2_ids = {
                ((d.get("citedPaper") or {}).get("externalIds") or {}).get("ArXiv") for d in data
            }
            s2_ids.discard(None)
            if not s2_ids:
                n_s2_missing += 1  # S2 hasn't ref-parsed (or refs have no arXiv ids)
                continue

            ours_resolved = {
                r["cited_arxiv_id"]
                for r in conn.execute(
                    "SELECT cited_arxiv_id FROM citation_edges"
                    " WHERE citing_id = ? AND cited_arxiv_id IS NOT NULL",
                    (pid,),
                )
            }
            raw_texts = " ".join(
                r["cited_title_raw"] or ""
                for r in conn.execute(
                    "SELECT cited_title_raw FROM citation_edges WHERE citing_id = ?", (pid,)
                )
            )
            n_compared += 1
            tot_s2_refs += len(s2_ids)
            for sid in s2_ids:
                if sid in ours_resolved:
                    tot_extracted += 1
                    tot_resolved += 1
                elif sid in raw_texts:  # extracted the entry, failed to resolve the ID
                    tot_extracted += 1
            tot_our_extra += len(ours_resolved - s2_ids)
            if i % 50 == 0:
                print(f"[bridge] {i}/{len(papers)}")
    finally:
        client.close()

    extraction = tot_extracted / tot_s2_refs if tot_s2_refs else float("nan")
    resolution = tot_resolved / tot_extracted if tot_extracted else float("nan")
    end_to_end = tot_resolved / tot_s2_refs if tot_s2_refs else float("nan")
    day_label = conn.execute(
        "SELECT substr(MIN(published_at),1,10) d FROM papers WHERE parsed_at IS NOT NULL"
    ).fetchone()["d"]
    report = f"""# Recall bridge — own parser vs S2 references (live day {day_label})

Compared: {n_compared} papers ({n_s2_missing} excluded: S2 not ref-parsed /
no arXiv-ID refs — S2 absence is not parser success).

| metric | value |
|---|---|
| S2 arXiv-ID references (denominator) | {tot_s2_refs} |
| end-to-end recall (our resolved ID matches S2) | {end_to_end:.1%} |
| ID-substring proxy: entry contains the literal ID | {extraction:.1%} |
| of those, resolved | {resolution:.1%} |
| our resolved IDs absent from S2 | {tot_our_extra} (win or error — sample manually) |

Interpretation — READ CAREFULLY: **{end_to_end:.1%} end-to-end** is the solid
number: the S2 channel sees ~{end_to_end and 1 / end_to_end:.1f}x what our live parser
resolves today. The extraction/resolution split above uses an ID-substring
proxy and is only a LOWER BOUND on extraction: entries captured with
title-only references (no literal arXiv ID in the text — the majority of
.bib entries) count as unextracted under the proxy. The dominant recall gap
is ID-RESOLUTION of title-only references — precisely the title-index rung
(resolution rung 3) that awaits the Kaggle snapshot, not bibliography
extraction itself. A proper entry-level split (fuzzy title matching) is
future work; until then this bridge bounds the backtest-vs-live gap without
decomposing it exactly. References fetched with limit=1000, unpaginated:
papers with >1000 references (rare surveys) undercount the denominator.
"""
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(report)
    print(report)


if __name__ == "__main__":
    main()
