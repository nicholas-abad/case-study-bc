"""Typed write/read functions over the schema.

All writes are idempotent: INSERT OR IGNORE against natural keys, so
re-ingesting a day produces zero new rows. Updates that enrich existing rows
(e-print parse results) are explicit UPDATE statements.
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass


@dataclass(frozen=True)
class PaperMeta:
    arxiv_id: str            # versionless
    latest_version: int
    title: str
    abstract: str | None
    primary_category: str
    categories: str          # space-separated
    published_at: str        # ISO8601
    updated_at: str | None
    retrieved_at: str        # ISO8601
    authors: tuple[str, ...] # ordered names


@dataclass(frozen=True)
class ParsedEprint:
    arxiv_id: str
    source_kind: str                       # tar | gzip-tex | single-tex | pdf-only | none
    refs: tuple[tuple[str | None, str], ...]  # (cited_arxiv_id | None, raw_text)
    affiliation_spans: tuple[str, ...]     # positional, aligned to author order where possible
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
        conn.execute(
            "SELECT 1 FROM papers WHERE arxiv_id = ?", (paper.arxiv_id,)
        ).fetchone()
        is not None
    )
    conn.execute(
        """INSERT INTO papers
           (arxiv_id, latest_version, title, abstract, primary_category,
            categories, published_at, updated_at, retrieved_at)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
           ON CONFLICT (arxiv_id) DO UPDATE SET
             latest_version = MAX(latest_version, excluded.latest_version),
             updated_at = excluded.updated_at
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
    """Store parse results for one e-print. Returns number of new citation edges."""
    conn.execute(
        """UPDATE papers
           SET source_kind = ?, parsed_at = ?, parser_version = ?
           WHERE arxiv_id = ?""",
        (parsed.source_kind, parsed.observed_at, parsed.parser_version, parsed.arxiv_id),
    )
    new_edges = 0
    for ref_index, (cited_id, raw) in enumerate(parsed.refs):
        cur = conn.execute(
            """INSERT OR IGNORE INTO citation_edges
               (citing_id, ref_index, cited_arxiv_id, cited_title_raw, observed_at)
               VALUES (?, ?, ?, ?, ?)""",
            (parsed.arxiv_id, ref_index, cited_id, raw[:500], parsed.observed_at),
        )
        new_edges += cur.rowcount
    for position, span in enumerate(parsed.affiliation_spans):
        if span:
            conn.execute(
                """UPDATE paper_authors SET affiliation_span = ?
                   WHERE arxiv_id = ? AND position = ? AND affiliation_span IS NULL""",
                (span[:500], parsed.arxiv_id, position),
            )
    if parsed.acknowledgements:
        conn.execute(
            """INSERT OR IGNORE INTO acknowledgements (arxiv_id, text, observed_at)
               VALUES (?, ?, ?)""",
            (parsed.arxiv_id, parsed.acknowledgements[:5000], parsed.observed_at),
        )
    return new_edges


def unparsed_paper_ids(conn: sqlite3.Connection, *, limit: int = 1000) -> list[str]:
    """Papers we have metadata for but haven't parsed an e-print yet."""
    rows = conn.execute(
        "SELECT arxiv_id FROM papers WHERE parsed_at IS NULL ORDER BY published_at DESC LIMIT ?",
        (limit,),
    ).fetchall()
    return [r["arxiv_id"] for r in rows]


def counts(conn: sqlite3.Connection) -> dict[str, int]:
    """Row counts for verification and yield-floor checks."""
    out: dict[str, int] = {}
    for table in ("raw_items", "papers", "paper_authors", "citation_edges", "acknowledgements"):
        out[table] = conn.execute(f"SELECT COUNT(*) AS c FROM {table}").fetchone()["c"]
    out["resolved_edges"] = conn.execute(
        "SELECT COUNT(*) AS c FROM citation_edges WHERE cited_arxiv_id IS NOT NULL"
    ).fetchone()["c"]
    return out
