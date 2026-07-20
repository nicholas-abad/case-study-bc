"""Typed write/read functions over the schema.

All writes are idempotent: INSERT OR IGNORE against natural keys, so
re-ingesting a day produces zero new rows. Updates that enrich existing rows
(e-print parse results) are explicit UPDATE statements.
"""

from __future__ import annotations

import json
import sqlite3
from dataclasses import dataclass


@dataclass(frozen=True)
class PaperMeta:
    arxiv_id: str  # versionless
    latest_version: int
    title: str
    abstract: str | None
    primary_category: str
    categories: str  # space-separated
    published_at: str  # ISO8601
    updated_at: str | None
    retrieved_at: str  # ISO8601
    authors: tuple[str, ...]  # ordered names


@dataclass(frozen=True)
class ParsedEprint:
    arxiv_id: str
    source_kind: str  # tar | gzip-tex | single-tex | pdf-only
    refs: tuple[tuple[str | None, str], ...]  # (cited_arxiv_id | None, raw_text)
    affiliation_spans: tuple[str, ...]  # paper-level, deliberately UNALIGNED to authors
    acknowledgements: str | None
    observed_at: str
    parser_version: int


def record_raw_item(
    conn: sqlite3.Connection,
    *,
    source: str,
    natural_key: str,
    payload_path: str | None,
    content_hash: str,
    retrieved_at: str,
) -> bool:
    """Record an acquisition. Returns True if newly inserted, False if seen before."""
    cur = conn.execute(
        """INSERT OR IGNORE INTO raw_items
           (source, natural_key, payload_path, content_hash, retrieved_at)
           VALUES (?, ?, ?, ?, ?)""",
        (source, natural_key, payload_path, content_hash, retrieved_at),
    )
    return cur.rowcount > 0


def upsert_paper(conn: sqlite3.Connection, paper: PaperMeta) -> bool:
    """Insert paper + authors. Returns True if the paper row was new.

    A later version of an already-seen paper is a revision: we bump
    latest_version/updated_at but never duplicate the row.
    """
    existed = (
        conn.execute("SELECT 1 FROM papers WHERE arxiv_id = ?", (paper.arxiv_id,)).fetchone()
        is not None
    )
    conn.execute(
        """INSERT INTO papers
           (arxiv_id, latest_version, title, abstract, primary_category,
            categories, published_at, updated_at, retrieved_at)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
           ON CONFLICT (arxiv_id) DO UPDATE SET
             latest_version = excluded.latest_version,
             title = excluded.title,
             abstract = excluded.abstract,
             categories = excluded.categories,
             updated_at = excluded.updated_at
           WHERE excluded.latest_version > papers.latest_version
        """,
        (
            paper.arxiv_id,
            paper.latest_version,
            paper.title,
            paper.abstract,
            paper.primary_category,
            paper.categories,
            paper.published_at,
            paper.updated_at,
            paper.retrieved_at,
        ),
    )
    for position, name in enumerate(paper.authors):
        conn.execute(
            """INSERT OR IGNORE INTO paper_authors (arxiv_id, position, name)
               VALUES (?, ?, ?)""",
            (paper.arxiv_id, position, name),
        )
    return not existed


def store_parsed_eprint(conn: sqlite3.Connection, parsed: ParsedEprint) -> int:
    """Store parse results for one e-print. Returns number of citation edges.

    Re-parse safe: existing edges for the paper are DELETED first so a
    parser-version bump fully replaces the old extraction (stale/phantom
    edges cannot survive). Preserves each edge's original observed_at when
    the same cited work is seen again — first-observation time is what the
    no-lookahead backtests key on.
    """
    prior = {
        r["cited_arxiv_id"]: r["observed_at"]
        for r in conn.execute(
            "SELECT cited_arxiv_id, observed_at FROM citation_edges"
            " WHERE citing_id = ? AND cited_arxiv_id IS NOT NULL",
            (parsed.arxiv_id,),
        )
    }
    conn.execute(
        """UPDATE papers
           SET source_kind = ?, parsed_at = ?, parser_version = ?, affiliation_spans = ?
           WHERE arxiv_id = ?""",
        (
            parsed.source_kind,
            parsed.observed_at,
            parsed.parser_version,
            json.dumps(list(parsed.affiliation_spans)) if parsed.affiliation_spans else None,
            parsed.arxiv_id,
        ),
    )
    conn.execute("DELETE FROM citation_edges WHERE citing_id = ?", (parsed.arxiv_id,))
    for ref_index, (cited_id, raw) in enumerate(parsed.refs):
        conn.execute(
            """INSERT INTO citation_edges
               (citing_id, ref_index, cited_arxiv_id, cited_title_raw, observed_at)
               VALUES (?, ?, ?, ?, ?)""",
            (
                parsed.arxiv_id,
                ref_index,
                cited_id,
                raw[:500],
                prior.get(cited_id, parsed.observed_at),
            ),
        )
    if parsed.acknowledgements:
        conn.execute(
            """INSERT OR REPLACE INTO acknowledgements (arxiv_id, text, observed_at)
               VALUES (?, ?, ?)""",
            (parsed.arxiv_id, parsed.acknowledgements[:5000], parsed.observed_at),
        )
    return len(parsed.refs)


def unparsed_paper_ids(
    conn: sqlite3.Connection,
    *,
    parser_version: int,
    among_ids: list[str] | None = None,
    limit: int = 1000,
) -> list[str]:
    """Papers needing (re-)parsing: never parsed, or parsed by an older parser.

    among_ids restricts the pool BEFORE the limit — callers processing one
    submission day must pass that day's IDs, or the limit is consumed by
    unrelated backlog (e.g. Kaggle-backfilled rows).
    """
    where = "(parsed_at IS NULL OR parser_version < ?)"
    params: list = [parser_version]
    if among_ids is not None:
        if not among_ids:
            return []
        placeholders = ",".join("?" * len(among_ids))
        where += f" AND arxiv_id IN ({placeholders})"
        params.extend(among_ids)
    params.append(limit)
    rows = conn.execute(
        f"SELECT arxiv_id FROM papers WHERE {where} ORDER BY published_at DESC LIMIT ?",
        params,
    ).fetchall()
    return [r["arxiv_id"] for r in rows]


# Costliness hierarchy for the corroboration gate: cheap signals (chatter)
# may only AMPLIFY a burst; costly signals (working code) can anchor one.
# Lives in storage (not ingestion) so the dependency direction stays
# ingestion -> storage; ingestion.base re-exports it for adapters.
SOURCE_TIERS: dict[str, str] = {
    "hn": "cheap",
    "hf_papers": "cheap",
    "bluesky": "cheap",  # future
    "github_impl": "costly",  # future: repos implementing a paper
}


@dataclass(frozen=True)
class Signal:
    """One attention event from a corroboration channel."""

    source: str  # must be a SOURCE_TIERS key
    external_id: str  # HN objectID / HF featured date / ...
    arxiv_id: str  # versionless
    kind: str  # 'story' | 'feature' | ...
    value: int | None  # points/upvotes at observation
    comments: int | None
    event_at: str  # ISO8601 UTC full timestamp (source truth)
    url: str | None


def upsert_signal(conn: sqlite3.Connection, sig: Signal, *, observed_at: str) -> bool:
    """Insert or refresh one signal. Returns True if newly inserted.

    Semantics (deep-dive reconciled):
      * observed_at is FIRST-seen and immutable — no-lookahead bookkeeping;
        last_observed_at refreshes on every re-poll.
      * value/comments refresh on conflict (fetch-time state by design).
      * event_at is immutable source truth.
      * tier comes exclusively from SOURCE_TIERS — unknown sources are a
        programming error and raise, so no adapter enters the gate untiered.
        tier is registry-derived state (not source truth), so it REFRESHES on
        conflict: a reclassified source never leaves stale tiers on old rows.
    """
    tier = SOURCE_TIERS.get(sig.source)
    if tier is None:
        raise ValueError(f"source '{sig.source}' has no tier in SOURCE_TIERS")
    existed = (
        conn.execute(
            "SELECT 1 FROM signals WHERE source = ? AND external_id = ? AND arxiv_id = ?",
            (sig.source, sig.external_id, sig.arxiv_id),
        ).fetchone()
        is not None
    )
    conn.execute(
        """INSERT INTO signals
           (source, external_id, arxiv_id, kind, value, comments,
            event_at, observed_at, last_observed_at, url, tier)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
           ON CONFLICT (source, external_id, arxiv_id) DO UPDATE SET
             value = excluded.value,
             comments = excluded.comments,
             last_observed_at = excluded.last_observed_at,
             tier = excluded.tier
        """,
        (
            sig.source,
            sig.external_id,
            sig.arxiv_id,
            sig.kind,
            sig.value,
            sig.comments,
            sig.event_at,
            observed_at,
            observed_at,
            sig.url,
            tier,
        ),
    )
    return not existed


def counts(conn: sqlite3.Connection) -> dict[str, int]:
    """Row counts for verification and yield-floor checks."""
    out: dict[str, int] = {}
    for table in (
        "raw_items",
        "papers",
        "paper_authors",
        "citation_edges",
        "acknowledgements",
        "signals",
        "model_usage",
        "x_posts",
    ):
        out[table] = conn.execute(f"SELECT COUNT(*) AS c FROM {table}").fetchone()["c"]
    out["resolved_edges"] = conn.execute(
        "SELECT COUNT(*) AS c FROM citation_edges WHERE cited_arxiv_id IS NOT NULL"
    ).fetchone()["c"]
    return out
