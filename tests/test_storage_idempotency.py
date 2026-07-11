"""Idempotency + re-parse semantics."""

import json

from frontier_intel.storage import connect
from frontier_intel.storage.queries import (
    PaperMeta,
    ParsedEprint,
    counts,
    record_raw_item,
    store_parsed_eprint,
    unparsed_paper_ids,
    upsert_paper,
)


def make_conn(tmp_path):
    return connect(tmp_path / "test.sqlite")


PAPER = PaperMeta(
    arxiv_id="2312.00752",
    latest_version=1,
    title="Mamba",
    abstract="SSMs.",
    primary_category="cs.LG",
    categories="cs.LG cs.AI",
    published_at="2023-12-01T00:00:00Z",
    updated_at=None,
    retrieved_at="2026-07-11T00:00:00Z",
    authors=("Albert Gu", "Tri Dao"),
)

PARSED = ParsedEprint(
    arxiv_id="2312.00752",
    source_kind="tar",
    refs=(("1706.03762", "Attention is all you need"), (None, "some book")),
    affiliation_spans=("CMU", "Princeton"),
    acknowledgements="We thank everyone.",
    observed_at="2026-07-11T00:00:00Z",
    parser_version=4,
)


def test_double_ingest_is_noop(tmp_path):
    conn = make_conn(tmp_path)
    for _ in range(2):
        record_raw_item(
            conn,
            source="arxiv_eprint",
            natural_key="2312.00752",
            payload_path="data/raw/x",
            content_hash="abc",
            retrieved_at="2026-07-11T00:00:00Z",
        )
        upsert_paper(conn, PAPER)
        store_parsed_eprint(conn, PARSED)
    c = counts(conn)
    assert c["raw_items"] == 1
    assert c["papers"] == 1
    assert c["paper_authors"] == 2
    assert c["citation_edges"] == 2
    assert c["acknowledgements"] == 1
    assert c["resolved_edges"] == 1


def test_upsert_reports_new_correctly(tmp_path):
    """First insert -> True; any re-ingest (same or new version) -> False.
    (Caught in E2E verification: re-runs previously reported new=249.)"""
    conn = make_conn(tmp_path)
    assert upsert_paper(conn, PAPER) is True
    assert upsert_paper(conn, PAPER) is False


def test_new_version_refreshes_content_old_version_does_not(tmp_path):
    """Deep-dive S2: newer versions update content; stale re-ingests never
    regress updated_at/title."""
    conn = make_conn(tmp_path)
    upsert_paper(conn, PAPER)
    v2 = PaperMeta(
        **{
            **PAPER.__dict__,
            "latest_version": 2,
            "title": "Mamba (revised)",
            "updated_at": "2024-01-01T00:00:00Z",
        }
    )
    upsert_paper(conn, v2)
    row = conn.execute("SELECT latest_version, title FROM papers").fetchone()
    assert row["latest_version"] == 2
    assert row["title"] == "Mamba (revised)"
    # stale v1 arriving late must not regress anything
    upsert_paper(conn, PAPER)
    row = conn.execute("SELECT latest_version, title, updated_at FROM papers").fetchone()
    assert row["latest_version"] == 2
    assert row["title"] == "Mamba (revised)"
    assert row["updated_at"] == "2024-01-01T00:00:00Z"
    assert counts(conn)["papers"] == 1


def test_affiliation_spans_stored_paper_level_unaligned(tmp_path):
    """Deep-dive C4: spans are NOT positionally assigned to authors —
    dedup/collapse makes macro-order alignment silently wrong."""
    conn = make_conn(tmp_path)
    upsert_paper(conn, PAPER)
    store_parsed_eprint(conn, PARSED)
    row = conn.execute("SELECT affiliation_spans FROM papers").fetchone()
    assert json.loads(row["affiliation_spans"]) == ["CMU", "Princeton"]
    cols = [r[1] for r in conn.execute("PRAGMA table_info(paper_authors)")]
    assert "affiliation_span" not in cols  # positional storage removed


def test_reparse_replaces_stale_edges_and_preserves_observed_at(tmp_path):
    """Deep-dive C1: a parser-version bump fully replaces edges (phantoms
    cannot survive) while first-observation timestamps are preserved for
    surviving edges (no-lookahead backtests key on them)."""
    conn = make_conn(tmp_path)
    upsert_paper(conn, PAPER)
    v3 = ParsedEprint(
        **{
            **PARSED.__dict__,
            "parser_version": 3,
            "refs": (
                ("1706.03762", "Attention is all you need"),
                ("9999.00001", "PHANTOM library entry"),
            ),
        }
    )
    store_parsed_eprint(conn, v3)
    v4 = ParsedEprint(
        **{
            **PARSED.__dict__,
            "parser_version": 4,
            "observed_at": "2026-07-12T00:00:00Z",
            "refs": (("1706.03762", "Attention is all you need"),),
        }
    )
    store_parsed_eprint(conn, v4)
    rows = conn.execute(
        "SELECT cited_arxiv_id, observed_at FROM citation_edges ORDER BY ref_index"
    ).fetchall()
    assert len(rows) == 1  # phantom gone
    assert rows[0]["cited_arxiv_id"] == "1706.03762"
    assert rows[0]["observed_at"] == "2026-07-11T00:00:00Z"  # original, not re-parse time


def test_unparsed_selects_older_parser_versions(tmp_path):
    """Deep-dive C1: parser_version is READ — stale-version rows are
    re-parse candidates; current-version rows are not."""
    conn = make_conn(tmp_path)
    upsert_paper(conn, PAPER)
    assert unparsed_paper_ids(conn, parser_version=4) == ["2312.00752"]  # never parsed
    store_parsed_eprint(conn, ParsedEprint(**{**PARSED.__dict__, "parser_version": 3}))
    assert unparsed_paper_ids(conn, parser_version=4) == ["2312.00752"]  # stale version
    store_parsed_eprint(conn, PARSED)  # current version
    assert unparsed_paper_ids(conn, parser_version=4) == []


def test_unparsed_day_filter_applies_before_limit(tmp_path):
    """Deep-dive S5: among_ids restricts the pool BEFORE the limit — a
    capped run for one day must not be starved by unrelated backlog."""
    conn = make_conn(tmp_path)
    upsert_paper(conn, PAPER)
    newer = PaperMeta(
        **{**PAPER.__dict__, "arxiv_id": "2607.00001", "published_at": "2026-07-08T00:00:00Z"}
    )
    upsert_paper(conn, newer)
    # limit=1 with a day filter returns the day's paper, not the globally
    # most-recent unparsed one
    got = unparsed_paper_ids(conn, parser_version=4, among_ids=["2312.00752"], limit=1)
    assert got == ["2312.00752"]
    assert unparsed_paper_ids(conn, parser_version=4, among_ids=[], limit=1) == []
