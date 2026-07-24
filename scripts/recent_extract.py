"""Recent-lane extraction — cheap grounded insight extraction over the 90-day window.

Three lanes (X + blogs are the primary standalone-insight sources; papers are the
secondary/corroboration lane, mirroring the gold set's tiering):
  x-posts   engagement-gated in-window posts (likes >= 2x the handle's median)
  papers    in-window papers authored by ANY register person (match-don't-mint);
            attention-only broad-corpus papers stay velocity-listed, NOT extracted
  blogs     captured article bodies (blog_bodies.status='ok') in-window

DRY-RUN BY DEFAULT: prints per-lane counts, sample items, and the cost estimate —
calls NOTHING. `--fetch-blogs` runs the FREE body capture (HTTP only, no LLM).
`--live` runs extraction (BLOCKED by the $16 ledger ceiling until the user
approves a raise — the estimate printed here is the ask). `--flag` prints the
"materially recent" shortlist from already-extracted insights.

  uv run python scripts/recent_extract.py                    # dry (no spend)
  uv run python scripts/recent_extract.py --fetch-blogs      # free body capture
  uv run python scripts/recent_extract.py --live             # extraction (gated)
  uv run python scripts/recent_extract.py --flag             # Phase-2 shortlist
"""

from __future__ import annotations

import argparse
import logging
import os
import sys
from datetime import UTC, date, datetime, timedelta

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s %(message)s")
logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("LiteLLM").setLevel(logging.WARNING)

from dotenv import load_dotenv  # noqa: E402

from frontier_intel.extraction.agent import ContentItem, run_extraction  # noqa: E402
from frontier_intel.llm import budget  # noqa: E402
from frontier_intel.llm.client import make_live_caller  # noqa: E402
from frontier_intel.llm.models_config import task_model  # noqa: E402
from frontier_intel.llm.pricing import estimate_usd  # noqa: E402
from frontier_intel.registry import recent_window  # noqa: E402
from frontier_intel.registry.insight_scoring import handle_like_medians  # noqa: E402
from frontier_intel.registry.resolution import normalize_person  # noqa: E402
from frontier_intel.storage import connect  # noqa: E402

load_dotenv()

DAYS = 90
EST_OUTPUT_TOK = 300  # per-item submit payload
CHARS_PER_TOKEN = 4


def _cutoff(as_of: str) -> str:
    return (date.fromisoformat(as_of) - timedelta(days=DAYS)).isoformat()


def post_items(conn, as_of: str) -> list[ContentItem]:
    """The engagement gate (likes >= 2x the handle's own median), restricted to
    the window. Median comes from the ONE shared definition in insight_scoring
    (handle_like_medians) — no inlined copy to drift."""
    med = handle_like_medians(conn)
    rows = conn.execute(
        """SELECT lab_key, handle, post_id, text, likes FROM x_posts
           WHERE substr(created_at,1,10) >= ? AND substr(created_at,1,10) <= ?
             AND likes IS NOT NULL AND LENGTH(text) >= 60
           ORDER BY post_id""",
        (_cutoff(as_of), as_of),
    ).fetchall()
    return [
        ContentItem(
            lab_key=r["lab_key"],
            source_type="x_post",
            source_url=f"https://x.com/{r['handle']}/status/{r['post_id']}",
            text=r["text"],
        )
        for r in rows
        if r["likes"] >= 2 * max(med.get(r["handle"], 0.0), 1.0)
    ]


def paper_items(conn, as_of: str) -> list[ContentItem]:
    """The SECONDARY / corroboration lane (per the gold's tiering): in-window
    papers that are BOTH register-author-anchored AND community-vetted.

    A bare register-author name-match is not enough — that lane is a namesake
    firehose (`di liu` etc. matching random academic papers, ~30 of 31 with zero
    attention). Peer review is too slow for a 90-day window, so the substitute is
    community vetting: the paper must carry attention (>=1 HN story OR >=1
    HF-Papers featuring). That collapses the loose set to the handful the crowd is
    actually engaging with, and namesake false-matches (no attention) drop out."""
    persons = {
        normalize_person(r["canonical_name"]): r["canonical_name"]
        for r in conn.execute("SELECT canonical_name FROM entities WHERE kind='person'")
    }
    labs = {
        r["canonical_name"]: r["lab_key"]
        for r in conn.execute(
            "SELECT e.canonical_name, s.lab_key FROM contributor_signals s "
            "JOIN entities e ON e.id = s.entity_id"
        )
    }
    attended = {
        r["arxiv_id"]
        for r in conn.execute(
            "SELECT DISTINCT arxiv_id FROM signals WHERE source IN ('hn', 'hf_papers')"
        )
    }
    items: list[ContentItem] = []
    for p in conn.execute(
        """SELECT arxiv_id, title, abstract FROM papers
           WHERE substr(published_at,1,10) >= ? AND substr(published_at,1,10) <= ?
           ORDER BY arxiv_id""",
        (_cutoff(as_of), as_of),
    ):
        if p["arxiv_id"] not in attended:
            continue  # not community-vetted -> not corroboration signal
        lab = None
        for a in conn.execute(
            "SELECT name FROM paper_authors WHERE arxiv_id = ? ORDER BY position",
            (p["arxiv_id"],),
        ):
            match = persons.get(normalize_person(a["name"]))
            if match and labs.get(match):
                lab = labs[match]
                break
        if lab is None:
            continue  # no register author -> broad-corpus noise, stays unextracted
        items.append(
            ContentItem(
                lab_key=lab,
                source_type="paper_abstract",
                source_url=f"https://arxiv.org/abs/{p['arxiv_id']}",
                text=f"TITLE: {p['title']}\n\nABSTRACT: {p['abstract'] or ''}",
            )
        )
    return items


def blog_items(conn, as_of: str) -> list[ContentItem]:
    rows = conn.execute(
        """SELECT p.lab_key, b.url, b.text FROM blog_bodies b
           JOIN blog_posts p ON p.url = b.url
           WHERE b.status = 'ok' AND p.lab_key IS NOT NULL
             AND b.published_iso >= ? AND b.published_iso <= ?
           ORDER BY b.url""",
        (_cutoff(as_of), as_of),
    ).fetchall()
    return [
        ContentItem(lab_key=r["lab_key"], source_type="blog", source_url=r["url"], text=r["text"])
        for r in rows
    ]


def _estimate(items: list[ContentItem], model: str) -> float:
    return sum(
        estimate_usd(model, int(len(i.text[:24000]) / CHARS_PER_TOKEN) + 400, EST_OUTPUT_TOK)
        for i in items
    )


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--live", action="store_true", help="run extraction (spends; gated)")
    ap.add_argument("--fetch-blogs", action="store_true", help="free blog body capture")
    ap.add_argument("--flag", action="store_true", help="print the materially-recent shortlist")
    ap.add_argument("--as-of", default=None, help="ISO date anchor (default today)")
    ap.add_argument("--limit", type=int, default=None, help="cap items per lane")
    ap.add_argument("--only-new", action="store_true",
                    help="skip items whose source_url already has an insight — extraction "
                    "LLM-calls every item, so a re-run without this re-pays for extracted "
                    "content; --only-new spends on genuinely new items only")
    args = ap.parse_args()

    conn = connect()
    as_of = args.as_of or datetime.now(UTC).date().isoformat()

    if args.fetch_blogs:
        from frontier_intel.ingestion.blog.client import BlogClient
        from frontier_intel.ingestion.blog.pipeline import fetch_bodies

        client = BlogClient()
        tally = fetch_bodies(conn, client, as_of=as_of, days=DAYS, limit=args.limit)
        client.close()
        print(f"blog body capture (free): {tally}")
        return

    if args.flag:
        flagged = recent_window.material_people(conn, since=_cutoff(as_of), as_of=as_of)
        print(f"materially recent (insights since {_cutoff(as_of)}): {len(flagged)} people")
        for m in flagged[:20]:
            print(f"  {m.top_score:5.2f}  {m.name:30} {m.lab or '—':14} "
                  f"x{m.n_insights}  {m.evidence[:70]}")
        return

    # primary lanes = standalone-insight sources; papers are the SECONDARY /
    # corroboration lane (community-vetted only), mirroring the gold's tiering.
    lanes = {
        "x-posts (primary)": (post_items(conn, as_of), task_model("extract_post")),
        "blogs (primary)": (blog_items(conn, as_of), task_model("extract_post")),
        "papers (secondary)": (paper_items(conn, as_of), task_model("extract_post")),
    }
    if args.only_new:
        done = {r[0] for r in conn.execute("SELECT DISTINCT source_url FROM insights")}
        lanes = {
            k: ([i for i in items if i.source_url not in done], m)
            for k, (items, m) in lanes.items()
        }
    if args.limit:
        lanes = {k: (v[:args.limit], m) for k, (v, m) in lanes.items()}

    total_est = 0.0
    print(f"window {_cutoff(as_of)} -> {as_of}")
    for name, (items, model) in lanes.items():
        est = _estimate(items, model)
        total_est += est
        print(f"  {name:8} {len(items):4} items -> {model}  est ~${est:.2f}")
        for i in items[:2]:
            print(f"           e.g. [{i.lab_key}] {i.source_url}")
    spent = budget.spent_usd(conn)
    print(f"total estimate ~${total_est:.2f} · ledger ${spent:.2f} / ${budget.CEILING_USD:.2f} "
          f"(headroom ${budget.CEILING_USD - spent:.2f})")

    if not args.live:
        print("\n(dry-run: nothing called. --fetch-blogs first if blogs=0; --live to extract "
              "— NEEDS a user-approved ceiling raise if the estimate exceeds headroom.)")
        return

    caller = make_live_caller(conn)
    now = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    for name, (items, model) in lanes.items():
        if not items:
            continue
        outcomes = run_extraction(conn, caller, items, model=model, now=now)
        kept = sum(len(o.kept) for o in outcomes)
        dropped = sum(o.dropped_unfaithful for o in outcomes)
        cost = sum(o.cost_usd for o in outcomes)
        budget_hit = any(o.status == "budget" for o in outcomes)
        print(f"  {name}: {kept} insights kept, {dropped} ungrounded dropped, ${cost:.2f}"
              + ("  [BUDGET CEILING HIT — stopped]" if budget_hit else ""))
        if budget_hit:
            break
    print(f"ledger now ${budget.spent_usd(conn):.2f} / ${budget.CEILING_USD:.2f}")
    flagged = recent_window.material_people(conn, since=now[:10], as_of=as_of)
    print(f"materially recent from this run: {len(flagged)} people (--flag for detail)")


if __name__ == "__main__":
    main()
