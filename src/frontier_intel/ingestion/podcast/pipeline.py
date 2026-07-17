"""Podcast ingestion: curated show feeds -> podcast_episodes / episode_people.

Curation is config, not code (a new show = name -> iTunes lookup -> feed URL here).
Tiers, decided from measured signal density (2026-07-16/17 smoke):
  * core — researcher-interview shows with transcripts + lab guests
    (Dwarkesh: transcripts INLINE in the feed; Cognitive Revolution; Latent Space);
  * second ring — No Priors, MLST (no transcripts -> metadata + caption fallback),
    Big Technology (newsmaker interviews: Brockman-tier, 6% register hit rate);
  * targeted — ChinaTalk (the DeepSeek/Qwen coverage gap);
  * archive-only — Lex (499-episode archive holds marquee lab interviews; current
    cadence has drifted off-AI, so it's a backfill, not a watch).

News-commentary shows (Hard Fork, recaps) are deliberately ABSENT: they narrate
already-reported news (redundant with the Google News lane), and NYT truncates
Hard Fork's public feed to 3 episodes anyway.

The register-gated prefilter runs at ingest: episode_people rows exist only where
a register entity's canonical name appears in the title (~2% of episodes) — that
subset is also the shortlist for the windowed LLM transcript pass (next slice).
Match-don't-create; idempotent by episode url; yield floor per show.
"""

from __future__ import annotations

import logging
import sqlite3
from datetime import UTC, datetime

from frontier_intel.ingestion.base import IngestResult, check_yield_floor
from frontier_intel.ingestion.blog.client import BlogClient
from frontier_intel.ingestion.podcast.parse import (
    Episode,
    match_register_names,
    parse_podcast_feed,
)

logger = logging.getLogger(__name__)

SOURCE = "podcast"

PODCAST_SOURCES: list[dict] = [
    # core
    {"show": "dwarkesh", "feed": "https://www.dwarkesh.com/feed"},
    {"show": "cognitive_revolution", "feed": "https://feeds.megaphone.fm/RINTP3108857801"},
    {"show": "latent_space", "feed": "https://www.latent.space/feed"},
    # second ring
    {"show": "no_priors", "feed": "https://feeds.megaphone.fm/nopriors"},
    {"show": "mlst", "feed": "https://anchor.fm/s/1e4a0eac/podcast/rss"},
    {"show": "big_technology", "feed": "https://feeds.megaphone.fm/LI3617121267"},
    # targeted (CN-lab coverage gap)
    {"show": "chinatalk", "feed": "https://feeds.megaphone.fm/CHTAL4990341033"},
    # archive-only (backfill; not a watch)
    {"show": "lex_fridman", "feed": "https://lexfridman.com/feed/podcast/"},
]


def _utcnow() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def _register_names(conn: sqlite3.Connection) -> list[tuple[int, str]]:
    """(entity_id, canonical_name) for every person in the register — the
    prefilter vocabulary. Only >=2-token names are usable (enforced in parse)."""
    return [
        (r["id"], r["canonical_name"])
        for r in conn.execute("SELECT id, canonical_name FROM entities WHERE kind='person'")
    ]


def _persist_episode(
    conn: sqlite3.Connection,
    ep: Episode,
    matches: list[tuple[int, str]],
    now: str,
) -> tuple[int, int]:
    existed = conn.execute(
        "SELECT 1 FROM podcast_episodes WHERE natural_key=?", (ep.natural_key,)
    ).fetchone()
    conn.execute(
        """INSERT INTO podcast_episodes
           (show, title, natural_key, url, published_at, audio_url, transcript_available,
            retrieved_at)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?)
           ON CONFLICT(natural_key) DO UPDATE SET
             show=excluded.show,
             title=COALESCE(NULLIF(excluded.title, ''), podcast_episodes.title),
             url=COALESCE(excluded.url, podcast_episodes.url),
             published_at=COALESCE(excluded.published_at, podcast_episodes.published_at),
             audio_url=COALESCE(excluded.audio_url, podcast_episodes.audio_url),
             transcript_available=MAX(excluded.transcript_available,
                                      podcast_episodes.transcript_available),
             retrieved_at=excluded.retrieved_at""",
        (
            ep.show,
            ep.title,
            ep.natural_key,
            ep.url,
            ep.published,
            ep.audio_url,
            int(ep.transcript_available),
            now,
        ),
    )
    episode_id = conn.execute(
        "SELECT id FROM podcast_episodes WHERE natural_key=?", (ep.natural_key,)
    ).fetchone()["id"]
    # Replace this episode's TITLE-match rows (stale-cleanup parity with the blog/
    # conference siblings; future transcript-pass rows are untouched). A title hit
    # is recorded as 'mentioned', not 'guest' — "Reflections on Sam Altman's
    # Firing" mentions him; the transcript pass promotes to guest (review).
    conn.execute(
        "DELETE FROM episode_people WHERE episode_id=? AND match_source='title'",
        (episode_id,),
    )
    for entity_id, name in matches:
        conn.execute(
            """INSERT OR IGNORE INTO episode_people
               (episode_id, entity_id, name, role, match_source)
               VALUES (?, ?, ?, 'mentioned', 'title')""",
            (episode_id, entity_id, name),
        )
    return 1, (0 if existed else 1)


def ingest(
    conn: sqlite3.Connection,
    *,
    client: BlogClient | None = None,
    sources: list[dict] | None = None,
) -> IngestResult:
    """Ingest every configured show feed. Zero-yield = error (yield floor)."""
    own_client = client is None
    client = client or BlogClient()
    sources = PODCAST_SOURCES if sources is None else sources
    names = _register_names(conn)
    by_canonical = {n: eid for eid, n in names}
    canonical_list = list(by_canonical)
    now = _utcnow()
    seen = new = errors = 0

    try:
        for cfg in sources:
            show = cfg["show"]
            try:
                xml = client.fetch_feed(cfg["feed"], probe=False)
                episodes = parse_podcast_feed(xml, show=show, require_audio=True) if xml else []
                per_source = IngestResult(
                    source=f"podcast:{show}", items_seen=len(episodes), items_new=0, errors=0
                )
                if not check_yield_floor(per_source, cfg.get("yield_floor", 1)):
                    errors += 1
                    continue
                n_matched = 0
                for ep in episodes:
                    hit_names = match_register_names(ep.title, canonical_list)
                    matches = [(by_canonical[n], n) for n in hit_names]
                    n_matched += 1 if matches else 0
                    s, n = _persist_episode(conn, ep, matches, now)
                    seen += s
                    new += n
                logger.info(
                    "podcast: %s — %d episodes (%d register-matched)",
                    show,
                    len(episodes),
                    n_matched,
                )
            except Exception:  # one bad show must not sink the rest
                logger.exception("podcast: failed to ingest %s", show)
                errors += 1
        conn.commit()
    finally:
        if own_client:
            client.close()
    logger.info("podcast: %d episodes seen, %d new, %d errors", seen, new, errors)
    return IngestResult(source=SOURCE, items_seen=seen, items_new=new, errors=errors)


def register_matched_episodes(conn: sqlite3.Connection) -> list[dict]:
    """The shortlist the windowed LLM transcript pass will read (next slice):
    episodes whose title names a register person, with transcript status."""
    rows = conn.execute(
        """SELECT pe.show, pe.title, pe.url, pe.published_at, pe.transcript_available,
                  GROUP_CONCAT(ep.name, '; ') AS people
           FROM podcast_episodes pe
           JOIN episode_people ep ON ep.episode_id = pe.id
           GROUP BY pe.id ORDER BY pe.show, pe.published_at DESC"""
    ).fetchall()
    return [dict(r) for r in rows]
