"""Scheduled multi-lane refresh — the brief's "pull on a schedule" in one entrypoint.

`fi refresh --tier daily|weekly` runs every lane whose cadence matches; a crontab
(or launchd/systemd timer) calling those two lines IS the scheduler — no daemon,
no queue, nothing to babysit. Lanes are idempotent, so an overlapping or repeated
run is safe by construction.

Cadence judgment (encoded, not implied):
  daily   — fast-moving, cheap: HN day-stream, HF daily-papers, Google-News moves
            watch, OpenRouter live usage (--no-deep), HN move-chatter; plus the
            paid X org refresh when --live-x (since_id => pennies).
  weekly  — slow-moving or heavier: GitHub org snapshot, blogs+newsrooms,
            conferences, podcasts, Wikidata transitions, the OpenRouter deep
            history top-up, and the paid X people refresh (--live-x).

Money discipline: paid lanes NEVER run without an explicit --live-x — a cron
line can only spend if a human wrote the flag into it. Every lane reports
(seen/new/errors); any error makes the run exit non-zero so cron surfaces it.
"""

from __future__ import annotations

import logging
import sqlite3
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from frontier_intel.ingestion.base import IngestResult

logger = logging.getLogger(__name__)

TIERS = ("daily", "weekly")


@dataclass(frozen=True)
class Lane:
    name: str
    tier: str  # daily | weekly
    paid: bool  # True => runs only with live_x
    note: str


LANES: tuple[Lane, ...] = (
    Lane("hn", "daily", False, "arXiv-mention day-stream (2d lookback)"),
    Lane("hf-papers", "daily", False, "HF daily-papers day-stream (7d lookback)"),
    Lane("google-news", "daily", False, "moves watch over the probe set"),
    Lane("openrouter-live", "daily", False, "usage refresh, IA-free (--no-deep)"),
    Lane("hn-chatter", "daily", False, "move chatter over the probe set"),
    Lane("x-org", "daily", True, "org announcements (since_id => pennies)"),
    Lane("github", "weekly", False, "org-membership snapshot"),
    Lane("blog", "weekly", False, "research blogs + newsrooms"),
    Lane("conference", "weekly", False, "talks / affiliation snapshots"),
    Lane("podcast", "weekly", False, "episode people"),
    Lane("wikidata", "weekly", False, "dated lab transitions"),
    Lane("openrouter-deep", "weekly", False, "Wayback history top-up"),
    Lane("x-people", "weekly", True, "tracked researchers' posts (since_id)"),
)


def _day_stream(conn: sqlite3.Connection, source: str, lookback: int) -> IngestResult:
    """Run a day-stream lane over its lookback window (mirrors `fi ingest`)."""
    if source == "hn":
        from frontier_intel.ingestion.hn.client import HNClient
        from frontier_intel.ingestion.hn.pipeline import ingest_day

        client = HNClient()
    else:  # hf-papers
        from frontier_intel.ingestion.huggingface.client import HFPapersClient
        from frontier_intel.ingestion.huggingface.pipeline import ingest_day

        client = HFPapersClient()
    today = datetime.now(UTC).date()
    seen = new = errors = 0
    try:
        day = today - timedelta(days=lookback)
        while day <= today:
            r = ingest_day(conn, day, client=client)
            seen, new, errors = seen + r.items_seen, new + r.items_new, errors + r.errors
            day += timedelta(days=1)
    finally:
        close = getattr(client, "close", None)
        if close:
            close()
    return IngestResult(source=source, items_seen=seen, items_new=new, errors=errors)


def _run_lane(conn: sqlite3.Connection, name: str) -> IngestResult:
    """Dispatch one lane by name (lazy imports keep startup fast)."""
    if name == "hn":
        return _day_stream(conn, "hn", 2)
    if name == "hf-papers":
        return _day_stream(conn, "hf-papers", 7)
    if name == "github":
        from frontier_intel.ingestion.github.client import GitHubClient
        from frontier_intel.ingestion.github.pipeline import ingest_day

        client = GitHubClient()
        try:
            return ingest_day(conn, datetime.now(UTC).date(), client=client)
        finally:
            client.close()
    if name == "google-news":
        from frontier_intel.ingestion.google_news.pipeline import ingest as gn
        from frontier_intel.ingestion.hn.chatter_pipeline import probe_names

        return gn(conn, names=probe_names(conn, 60))
    if name == "openrouter-live":
        from frontier_intel.ingestion.openrouter.pipeline import ingest as or_ingest

        return or_ingest(conn, deep=False)
    if name == "openrouter-deep":
        from frontier_intel.ingestion.openrouter.pipeline import ingest as or_ingest

        return or_ingest(conn, deep=True)
    if name == "hn-chatter":
        from frontier_intel.ingestion.hn.chatter_pipeline import ingest_move_chatter

        return ingest_move_chatter(conn)
    if name == "x-org":
        from frontier_intel.ingestion.x.org_pipeline import ingest_org_posts

        return ingest_org_posts(conn, live=True)
    if name == "x-people":
        from frontier_intel.ingestion.x.person_pipeline import ingest_person_posts

        return ingest_person_posts(conn, live=True)
    if name == "blog":
        from frontier_intel.ingestion.blog.pipeline import ingest as blog_ingest

        return blog_ingest(conn)
    if name == "conference":
        from frontier_intel.ingestion.conference.pipeline import ingest as conf_ingest

        return conf_ingest(conn)
    if name == "podcast":
        from frontier_intel.ingestion.podcast.pipeline import ingest as pod_ingest

        return pod_ingest(conn)
    if name == "wikidata":
        from frontier_intel.ingestion.wikidata.pipeline import ingest as wd_ingest

        return wd_ingest(conn)
    raise ValueError(f"unknown lane: {name}")


def run_refresh(
    conn: sqlite3.Connection,
    *,
    tier: str = "daily",
    live_x: bool = False,
    runner=None,
) -> list[tuple[Lane, IngestResult | str]]:
    """Run every lane in `tier`; paid lanes only with live_x. Returns per-lane
    outcomes (an IngestResult, or a skip/error string). `runner` is injectable
    for tests. A lane that RAISES is caught and reported — one broken source
    must never take down the whole scheduled sweep."""
    if tier not in TIERS:
        raise ValueError(f"tier must be one of {TIERS}")
    runner = runner or _run_lane
    out: list[tuple[Lane, IngestResult | str]] = []
    for lane in LANES:
        if lane.tier != tier:
            continue
        if lane.paid and not live_x:
            out.append((lane, "skipped (paid; pass --live-x to spend)"))
            continue
        try:
            out.append((lane, runner(conn, lane.name)))
        except Exception as exc:  # noqa: BLE001 — a sweep must survive one bad lane
            logger.error("refresh: lane %s failed: %s", lane.name, exc)
            out.append((lane, f"FAILED: {exc}"))
    return out
