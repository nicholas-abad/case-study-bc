"""Idempotency: re-ingesting the same content produces zero new rows."""

from frontier_intel.storage import connect
from frontier_intel.storage.queries import (
    PaperMeta,
    ParsedEprint,
    counts,
    record_raw_item,
    store_parsed_eprint,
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
    parser_version=2,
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


def test_new_version_is_revision_not_duplicate(tmp_path):
    conn = make_conn(tmp_path)
    upsert_paper(conn, PAPER)
    v2 = PaperMeta(**{**PAPER.__dict__, "latest_version": 2, "updated_at": "2024-01-01T00:00:00Z"})
    upsert_paper(conn, v2)
    c = counts(conn)
    assert c["papers"] == 1
    row = conn.execute("SELECT latest_version FROM papers").fetchone()
    assert row["latest_version"] == 2


def test_affiliation_span_written_once(tmp_path):
    conn = make_conn(tmp_path)
    upsert_paper(conn, PAPER)
    store_parsed_eprint(conn, PARSED)
    # second parse with different spans must not overwrite
    modified = ParsedEprint(**{**PARSED.__dict__, "affiliation_spans": ("OTHER", "OTHER")})
    store_parsed_eprint(conn, modified)
    rows = conn.execute(
        "SELECT affiliation_span FROM paper_authors ORDER BY position"
    ).fetchall()
    assert [r["affiliation_span"] for r in rows] == ["CMU", "Princeton"]
