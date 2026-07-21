"""Org X account ingestion -> x_posts (lab-channel announcements).

The brief's most-emphasized medium: individuals broadcast "especially [on] X",
and org X accounts are a named official lab channel. This lane reads the 9 labs'
org accounts through the LICENSED pay-per-use API (never scraping): resolve each
handle to a user id once (cached in x_user_metrics), then pull recent ORIGINAL
posts (retweets/replies excluded) into x_posts for the extraction layer.

Money discipline (the dossier pattern): dry_run is the DEFAULT and prints the
plan + worst-case cost without calling anything; live=True spends, incrementally
(since_id cursor), against the client's hard ceiling. Sizing (2026-07-19 pricing):
8 unique org handles x $0.010 (ids, once) + 8 x max_posts x $0.005 first pull
~= $0.90 at max_posts=20; refreshes bill only NEW posts.
"""

from __future__ import annotations

import logging
import sqlite3
from dataclasses import dataclass
from datetime import UTC, datetime
from urllib.parse import urlparse

import yaml

from frontier_intel.ingestion.base import IngestResult
from frontier_intel.ingestion.x.client import COST_PER_POST, COST_PER_USER_LOOKUP, XClient
from frontier_intel.ingestion.x.parse import parse_posts, parse_users

logger = logging.getLogger(__name__)
SOURCE = "x_org"
REGISTRY_PATH = "config/registry.yaml"


@dataclass(frozen=True)
class OrgHandle:
    handle: str  # lowercased, no '@'
    lab_key: str


# Supplementary org handles: official product / developer accounts that carry a
# lab's announcements alongside its primary research account (in channels.x).
# Product accounts (@claudeai, @ChatGPTapp, @GeminiApp) feed the INVESTMENT
# signal (launches, availability, pricing); developer accounts (@ClaudeDevs,
# @OpenAIDevs, @GoogleAIStudio) feed the AI-TEAM signal (API/features). lowercased,
# no '@'. Measured: @xai's timeline is retweets only (0 originals) — its product
# news flows through @grok. VERIFY each is official + posts originals before a
# live pull; a dead/renamed handle just returns nothing (no charge for no data).
# The single-account labs (deepseek, qwen, mistral, meta) route everything through
# their primary account, so no supplementary handle is added for them.
SUPPLEMENTARY_HANDLES: dict[str, tuple[str, ...]] = {
    "anthropic": ("claudeai", "claudedevs"),
    "openai": ("chatgptapp", "openaidevs"),
    "google_deepmind": ("geminiapp", "googleaistudio"),
    "xai": ("grok",),
}


def org_handles(registry_path: str = REGISTRY_PATH) -> list[OrgHandle]:
    """Unique org handles from the labs' configured X channels (+ supplementary
    accounts). Labs sharing one account (meta_fair/meta -> AIatMeta) dedupe to
    the first lab listed."""
    with open(registry_path) as f:
        reg = yaml.safe_load(f)
    seen: set[str] = set()
    out: list[OrgHandle] = []
    for lab in reg.get("labs", []):
        url = (lab.get("channels") or {}).get("x")
        if not url:
            continue
        handle = urlparse(url).path.strip("/").lower()
        if not handle or handle in seen:
            continue
        seen.add(handle)
        out.append(OrgHandle(handle=handle, lab_key=lab["key"]))
        for extra in SUPPLEMENTARY_HANDLES.get(lab["key"], ()):
            if extra not in seen:
                seen.add(extra)
                out.append(OrgHandle(handle=extra, lab_key=lab["key"]))
    return out


def _cached_ids(conn: sqlite3.Connection, handles: list[str]) -> dict[str, str]:
    q = ",".join("?" * len(handles))
    return {
        r["handle"]: r["user_id"]
        for r in conn.execute(
            f"SELECT handle, user_id FROM x_user_metrics "
            f"WHERE handle IN ({q}) AND user_id IS NOT NULL",
            handles,
        )
    }


def _since_id(conn: sqlite3.Connection, handle: str) -> str | None:
    row = conn.execute(
        "SELECT MAX(CAST(post_id AS INTEGER)) FROM x_posts WHERE handle = ?", (handle,)
    ).fetchone()
    return str(row[0]) if row and row[0] else None


def estimate(conn: sqlite3.Connection, orgs: list[OrgHandle], max_posts: int) -> float:
    """Worst-case USD for a run: id lookups for uncached handles + max_posts per org."""
    uncached = len(orgs) - len(_cached_ids(conn, [o.handle for o in orgs]))
    return uncached * COST_PER_USER_LOOKUP + len(orgs) * max_posts * COST_PER_POST


def ingest_org_posts(
    conn: sqlite3.Connection,
    *,
    client: XClient | None = None,
    live: bool = False,
    max_posts: int = 20,
    registry_path: str = REGISTRY_PATH,
) -> IngestResult:
    """Pull recent original posts from each lab's org X account into x_posts.
    Dry-run by default: prints the plan + worst-case cost, calls NOTHING."""
    orgs = org_handles(registry_path)
    now = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")

    if not live:
        est = estimate(conn, orgs, max_posts)
        logger.info("x_org DRY RUN: %d org handles, worst-case ~$%.2f", len(orgs), est)
        for o in orgs:
            cursor = _since_id(conn, o.handle)
            tail = f" since_id={cursor}" if cursor else ""
            logger.info("  @%s (%s)%s", o.handle, o.lab_key, tail)
        return IngestResult(source=SOURCE, items_seen=0, items_new=0, errors=0)

    own = client is None
    client = client or XClient()
    seen = new = errors = 0
    try:
        # 1. resolve ids for uncached handles (one batch; cached in x_user_metrics)
        ids = _cached_ids(conn, [o.handle for o in orgs])
        missing = [o.handle for o in orgs if o.handle not in ids]
        if missing:
            for p in parse_users(client.lookup_users(missing)):
                if not p.user_id:
                    continue
                conn.execute(
                    """INSERT INTO x_user_metrics
                           (handle, user_id, name, followers, following, tweets, listed,
                            verified, retrieved_at)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                       ON CONFLICT(handle) DO UPDATE SET
                           user_id=excluded.user_id, followers=excluded.followers,
                           retrieved_at=excluded.retrieved_at""",
                    (p.handle, p.user_id, p.name, p.followers, p.following,
                     p.tweets, p.listed, int(p.verified), now),
                )
                ids[p.handle] = p.user_id
            conn.commit()

        # 2. recent original posts per org (since_id keeps refreshes incremental)
        for o in orgs:
            uid = ids.get(o.handle)
            if not uid:
                errors += 1
                logger.warning("x_org: no user id for @%s — skipped", o.handle)
                continue
            resp = client.user_tweets(
                uid, max_results=max_posts, since_id=_since_id(conn, o.handle)
            )
            posts = parse_posts(resp)
            seen += len(posts)
            for p in posts:
                cur = conn.execute(
                    """INSERT OR IGNORE INTO x_posts
                           (post_id, handle, lab_key, text, created_at, likes, reposts,
                            retrieved_at)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                    (p.post_id, o.handle, o.lab_key, p.text, p.created_at,
                     p.likes, p.reposts, now),
                )
                new += cur.rowcount
            conn.commit()
    finally:
        if own:
            client.close()

    logger.info(
        "x_org: seen=%d new=%d errors=%d spent=$%.2f", seen, new, errors, client.spent_usd
    )
    return IngestResult(source=SOURCE, items_seen=seen, items_new=new, errors=errors)
