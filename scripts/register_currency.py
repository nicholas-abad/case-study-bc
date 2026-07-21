"""Registry currency + cohorts — the "invisible plumbing" (free, no LLM).

Populates `contributor_signals.latest_year` (today empty) from the most recent
activity we've already ingested per person, then classifies everyone into the
contribution×recency cohorts. This is what lets historical veterans and current-
active people coexist in one register and be sliced — so the recent pass can read
the ACTIVE cohort instead of the (mostly inactive) top-of-the-career ranking.

  uv run python scripts/register_currency.py                  # dry: cohort split
  uv run python scripts/register_currency.py --apply          # write latest_year
  uv run python scripts/register_currency.py --rising-evidence # the checkpoint:
      # do the rising / layer-below people carry GRADEABLE recent evidence?
      # (decides whether an explicit "rising" report section is worth adding)

latest_year sources: recent papers (paper_authors name-match — namesake caveat),
x_posts + blog_post_authors (entity-linked, exact), landmark report_authorships
(gives veterans their real old year). No writes unless --apply. No LLM, ever.
"""

from __future__ import annotations

import argparse
import logging
import os
import sys
from collections import defaultdict
from datetime import UTC, datetime, timedelta

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s %(message)s")
logging.getLogger("httpx").setLevel(logging.WARNING)

from frontier_intel.ingestion.blog.parse import parse_feed_date  # noqa: E402
from frontier_intel.registry import discover, scoring  # noqa: E402
from frontier_intel.registry.recent_window import cohort_of  # noqa: E402
from frontier_intel.registry.resolution import normalize_person  # noqa: E402
from frontier_intel.storage import connect  # noqa: E402

QUARTILE = 0.75  # "high contribution" = top-quartile score


def _year(s: str | None) -> int | None:
    if not s or len(s) < 4 or not s[:4].isdigit():
        return None
    return int(s[:4])


def latest_years(conn) -> dict[int, int]:
    """entity_id -> most recent activity year across all ingested sources."""
    id_of = {}
    for r in conn.execute("SELECT id, canonical_name FROM entities WHERE kind='person'"):
        id_of.setdefault(normalize_person(r["canonical_name"]), r["id"])
    out: dict[int, int] = {}

    def bump(eid: int, yr: int | None) -> None:
        if yr and (eid not in out or yr > out[eid]):
            out[eid] = yr

    # papers via author-name match (namesake caveat) — the recent-currency signal
    for r in conn.execute(
        "SELECT pa.name, p.published_at FROM paper_authors pa "
        "JOIN papers p ON p.arxiv_id = pa.arxiv_id"
    ):
        eid = id_of.get(normalize_person(r["name"]))
        if eid:
            bump(eid, _year(r["published_at"]))
    # x posts (entity-linked, exact)
    for r in conn.execute(
        "SELECT entity_id, created_at FROM x_posts WHERE entity_id IS NOT NULL"
    ):
        bump(r["entity_id"], _year(r["created_at"]))
    # blog authorship (entity-linked)
    for r in conn.execute(
        "SELECT ba.entity_id, b.published_at FROM blog_post_authors ba "
        "JOIN blog_posts b ON b.id = ba.blog_post_id WHERE ba.entity_id IS NOT NULL"
    ):
        bump(r["entity_id"], _year(parse_feed_date(b) if (b := r["published_at"]) else None))
    # landmark reports give veterans their real (old) year, so they're not NULL
    for r in conn.execute(
        "SELECT ra.entity_id, ra.arxiv_id FROM report_authorships ra"
    ):
        # arxiv id like 2303.xxxxx -> 2023 (YYMM prefix); crude but correct for these
        yymm = r["arxiv_id"][:2]
        if yymm.isdigit():
            bump(r["entity_id"], 2000 + int(yymm))
    return out


def _score_floor(conn) -> float:
    scores = sorted(z.score for z in scoring.rank(discover.load_contributor_signals(conn)))
    if not scores:
        return 0.0
    return scores[int(QUARTILE * (len(scores) - 1))]


def _cohorts(conn, as_of_year: int) -> dict[str, list[tuple[str, str | None, float, int | None]]]:
    """cohort -> [(name, lab, score, latest_year)], using freshly-computed years."""
    ly = latest_years(conn)
    floor = _score_floor(conn)
    ranked = {z.name: z.score for z in scoring.rank(discover.load_contributor_signals(conn))}
    rows = conn.execute(
        "SELECT e.id, e.canonical_name AS name, s.lab_key AS lab "
        "FROM contributor_signals s JOIN entities e ON e.id = s.entity_id"
    ).fetchall()
    out: dict[str, list] = defaultdict(list)
    for r in rows:
        yr = ly.get(r["id"])
        sc = ranked.get(r["name"], 0.0)
        c = cohort_of(sc, yr, as_of_year=as_of_year, score_floor=floor)
        out[c].append((r["name"], r["lab"], sc, yr))
    return out


def rising_evidence(conn, as_of: str) -> None:
    """The checkpoint: do rising / layer-below people carry gradeable recent
    evidence? (a) existing low-score, active-now register people, and (b) the
    co-author expansion candidates — new people who co-authored a RECENT paper
    with a known register senior. If these read as real, non-obvious signal, an
    explicit report section is worth it; if they're thin, keep it plumbing-only."""
    cut = (
        datetime.strptime(as_of, "%Y-%m-%d").date() - timedelta(days=90)
    ).isoformat()
    reg = {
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
    # attention per recent paper (HN + HF) for the "gradeable" judgement
    att: dict[str, tuple[int, int]] = {}
    for r in conn.execute(
        "SELECT arxiv_id, SUM(CASE WHEN source='hn' THEN COALESCE(value,0) END) AS hn, "
        "SUM(CASE WHEN source='hf_papers' THEN 1 ELSE 0 END) AS hf FROM signals GROUP BY arxiv_id"
    ):
        att[r["arxiv_id"]] = (r["hn"] or 0, r["hf"] or 0)

    print("\n=== RISING candidates: NEW co-authors of register seniors on recent papers ===")
    print("(each = a person NOT in the register who co-authored a >=2026-04-22 paper with "
          "a known register person; evidence = the shared paper + its attention)\n")
    seen: dict[str, dict] = {}
    for r in conn.execute(
        "SELECT p.arxiv_id, p.title, p.published_at FROM papers p "
        "WHERE substr(p.published_at,1,10) >= ? ORDER BY p.published_at DESC",
        (cut,),
    ):
        authors = [
            a["name"]
            for a in conn.execute(
                "SELECT name FROM paper_authors WHERE arxiv_id=? ORDER BY position",
                (r["arxiv_id"],),
            )
        ]
        anchors = [a for a in authors if normalize_person(a) in reg]
        if not anchors:
            continue  # not lab-anchored
        hn, hf = att.get(r["arxiv_id"], (0, 0))
        for a in authors:
            na = normalize_person(a)
            if na in reg or na in seen:
                continue
            anchor = anchors[0]
            seen[na] = {
                "name": a, "lab": labs.get(anchor), "anchor": anchor,
                "paper": r["title"], "hn": hn, "hf": hf,
            }
    # rank rising candidates by their paper's attention (gradeability proxy)
    ranked = sorted(seen.values(), key=lambda d: (-(d["hn"] + 25 * d["hf"]), d["name"]))
    for d in ranked[:25]:
        eviden = f"HN {d['hn']} · HF {d['hf']}" if (d["hn"] or d["hf"]) else "no HN/HF signal"
        print(f"  {d['name'][:26]:26} [{d['lab'] or '?':14}] w/ {d['anchor'][:20]:20} "
              f"| {d['paper'][:52]}  ({eviden})")
    n_with_att = sum(1 for d in seen.values() if d["hn"] or d["hf"])
    print(f"\n{len(seen)} rising candidates; {n_with_att} sit on a paper with ANY HN/HF "
          f"attention (the gradeability floor).")
    print("VERDICT INPUT: if few carry real attention, the evidence is thin — keep cohorts "
          "as plumbing (fix WHO feeds the recent pass) and DON'T add a named 'rising' section.")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--apply", action="store_true", help="write latest_year to the DB")
    ap.add_argument("--rising-evidence", action="store_true", help="section-decision checkpoint")
    ap.add_argument("--as-of", default=None, help="ISO date anchor (default: today)")
    args = ap.parse_args()
    conn = connect()
    as_of = args.as_of or datetime.now(UTC).date().isoformat()
    as_of_year = int(as_of[:4])

    if args.rising_evidence:
        rising_evidence(conn, as_of)
        return

    cohorts = _cohorts(conn, as_of_year)
    total = sum(len(v) for v in cohorts.values())
    print(f"register: {total} people · score_floor (top {int((1-QUARTILE)*100)}%) "
          f"= {_score_floor(conn):.3f} · as-of {as_of}")
    print("\ncohort split (contribution × recency):")
    for c in ("active_core", "established", "rising", "dormant"):
        rows = cohorts.get(c, [])
        print(f"  {c:12} {len(rows):5}")
        for name, lab, sc, yr in sorted(rows, key=lambda t: -t[2])[:3]:
            print(f"       e.g. {name[:26]:26} [{lab or '?':14}] score={sc:.2f} last={yr}")

    if args.apply:
        ly = latest_years(conn)
        written = 0
        for eid, yr in ly.items():
            cur = conn.execute(
                "UPDATE contributor_signals SET latest_year=? WHERE entity_id=?", (yr, eid)
            )
            written += cur.rowcount  # entities without a signals row are no-ops
        conn.commit()
        print(f"\napplied: latest_year written for {written} of {len(ly)} matched people.")
    else:
        print("\n(dry-run: no writes. --apply to persist latest_year; --rising-evidence for "
              "the section-decision checkpoint.)")


if __name__ == "__main__":
    main()
