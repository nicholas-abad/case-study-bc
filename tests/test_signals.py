"""Signals layer: upsert semantics, tier enforcement, no-lookahead bookkeeping."""

import pytest

from frontier_intel.storage import connect
from frontier_intel.storage.queries import Signal, upsert_signal


def make_conn(tmp_path):
    return connect(tmp_path / "test.sqlite")


SIG = Signal(
    source="hn",
    external_id="38513908",
    arxiv_id="2312.00752",
    kind="story",
    value=250,
    comments=80,
    event_at="2023-12-04T14:00:00Z",
    url="https://news.ycombinator.com/item?id=38513908",
)


def test_insert_then_repoll_updates_state_not_identity(tmp_path):
    conn = make_conn(tmp_path)
    assert upsert_signal(conn, SIG, observed_at="2026-07-11T10:00:00Z") is True
    later = Signal(**{**SIG.__dict__, "value": 300, "comments": 95})
    assert upsert_signal(conn, later, observed_at="2026-07-11T16:00:00Z") is False
    row = conn.execute("SELECT * FROM signals").fetchone()
    assert row["value"] == 300 and row["comments"] == 95  # fetch-time state refreshed
    assert row["observed_at"] == "2026-07-11T10:00:00Z"  # FIRST seen, immutable
    assert row["last_observed_at"] == "2026-07-11T16:00:00Z"
    assert row["event_at"] == "2023-12-04T14:00:00Z"  # source truth, immutable
    assert conn.execute("SELECT COUNT(*) c FROM signals").fetchone()["c"] == 1


def test_tier_assigned_from_registry(tmp_path):
    conn = make_conn(tmp_path)
    upsert_signal(conn, SIG, observed_at="2026-07-11T10:00:00Z")
    assert conn.execute("SELECT tier FROM signals").fetchone()["tier"] == "cheap"


def test_unknown_source_raises(tmp_path):
    """No adapter may enter the corroboration gate untiered."""
    conn = make_conn(tmp_path)
    rogue = Signal(**{**SIG.__dict__, "source": "mystery_feed"})
    with pytest.raises(ValueError, match="no tier"):
        upsert_signal(conn, rogue, observed_at="2026-07-11T10:00:00Z")


def test_one_post_many_papers(tmp_path):
    """A single HN post linking two papers yields two rows (key includes arxiv_id)."""
    conn = make_conn(tmp_path)
    upsert_signal(conn, SIG, observed_at="2026-07-11T10:00:00Z")
    second = Signal(**{**SIG.__dict__, "arxiv_id": "2111.00396"})
    assert upsert_signal(conn, second, observed_at="2026-07-11T10:00:00Z") is True
    assert conn.execute("SELECT COUNT(*) c FROM signals").fetchone()["c"] == 2
