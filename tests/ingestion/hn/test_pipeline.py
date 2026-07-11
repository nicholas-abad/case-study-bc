"""HN pipeline against a fake client: no HTTP, real storage semantics."""

import json
from datetime import date

from frontier_intel.ingestion.hn import pipeline
from frontier_intel.ingestion.hn.client import DayHits
from frontier_intel.storage import connect

DAY = date(2023, 12, 4)
DAY_START = 1701648000  # 2023-12-04T00:00:00Z
DAY_END = DAY_START + 86400

MAMBA_HIT = {
    "objectID": "38513908",
    "title": "Mamba: Linear-Time Sequence Modeling with Selective State Spaces",
    "url": "https://arxiv.org/abs/2312.00752",
    "story_text": None,
    "points": 250,
    "num_comments": 80,
    "created_at_i": 1701698400,  # 14:00:00Z
}

ASK_HIT = {
    "objectID": "38514001",
    "title": "Ask HN: Thoughts on these two papers?",
    "url": None,
    "story_text": (
        "Both https:&#x2F;&#x2F;arxiv.org&#x2F;abs&#x2F;2312.00752 and "
        "https:&#x2F;&#x2F;arxiv.org&#x2F;abs&#x2F;2111.00396 seem related."
    ),
    "points": 12,
    "num_comments": 4,
    "created_at_i": 1701700000,
}

NO_ID_HIT = {
    "objectID": "38514500",
    "title": "Why arXiv matters",  # matched the 'arxiv' query, links no paper
    "url": "https://example.com/essay",
    "story_text": None,
    "points": 90,
    "num_comments": 30,
    "created_at_i": 1701710000,
}


class FakeClient:
    """Returns canned hits; records the requested windows; makes no requests."""

    def __init__(self, hits, truncated=False):
        self._hits = hits
        self._truncated = truncated
        self.windows = []

    def fetch_day(self, start_epoch, end_epoch):
        self.windows.append((start_epoch, end_epoch))
        if self._hits is None:
            return None
        return DayHits(hits=[dict(h) for h in self._hits], truncated=self._truncated)


def run(tmp_path, hits, conn=None):
    conn = conn or connect(tmp_path / "test.sqlite")
    result = pipeline.ingest_day(
        conn, DAY, client=FakeClient(hits), raw_dir=tmp_path / "raw" / "hn"
    )
    return conn, result


def test_normal_day_emits_signals_and_raw_items(tmp_path):
    conn, result = run(tmp_path, [MAMBA_HIT, ASK_HIT, NO_ID_HIT])
    assert result.items_seen == 3
    assert result.items_new == 3  # 1 (mamba) + 2 (ask links two papers)
    assert result.errors == 0

    rows = conn.execute(
        "SELECT * FROM signals ORDER BY external_id, arxiv_id",
    ).fetchall()
    assert [(r["external_id"], r["arxiv_id"]) for r in rows] == [
        ("38513908", "2312.00752"),
        ("38514001", "2111.00396"),
        ("38514001", "2312.00752"),
    ]
    mamba = rows[0]
    assert mamba["source"] == "hn"
    assert mamba["kind"] == "story"
    assert mamba["value"] == 250 and mamba["comments"] == 80
    assert mamba["event_at"] == "2023-12-04T14:00:00Z"
    assert mamba["url"] == "https://news.ycombinator.com/item?id=38513908"
    assert mamba["tier"] == "cheap"

    # every hit persisted raw (hash-suffixed snapshots), arXiv-linking or not
    assert conn.execute("SELECT COUNT(*) c FROM raw_items WHERE source='hn'").fetchone()["c"] == 3
    for hit in (MAMBA_HIT, ASK_HIT, NO_ID_HIT):
        matches = list((tmp_path / "raw" / "hn").glob(f"{hit['objectID']}.*.json"))
        assert len(matches) == 1
        assert json.loads(matches[0].read_text())["objectID"] == hit["objectID"]


def test_window_is_utc_day_as_epochs(tmp_path):
    conn = connect(tmp_path / "test.sqlite")
    client = FakeClient([MAMBA_HIT])
    pipeline.ingest_day(conn, DAY, client=client, raw_dir=tmp_path / "raw" / "hn")
    assert client.windows == [(DAY_START, DAY_END)]


def test_rerun_is_idempotent_but_refreshes_fetch_time_state(tmp_path):
    conn, first = run(tmp_path, [MAMBA_HIT])
    assert first.items_new == 1

    hotter = {**MAMBA_HIT, "points": 900, "num_comments": 300}
    _, second = run(tmp_path, [hotter], conn=conn)
    assert second.items_seen == 1
    assert second.items_new == 0  # same signal natural keys: nothing new
    row = conn.execute("SELECT * FROM signals").fetchone()
    assert row["value"] == 900 and row["comments"] == 300  # fetch-time state refreshed
    assert conn.execute("SELECT COUNT(*) c FROM signals").fetchone()["c"] == 1
    # An EDITED payload mints a second immutable snapshot (PR-review critical:
    # signals must always be derivable from something in the raw store) —
    # both versions survive on disk and in raw_items.
    assert conn.execute("SELECT COUNT(*) c FROM raw_items").fetchone()["c"] == 2
    snapshots = sorted((tmp_path / "raw" / "hn").glob("38513908.*.json"))
    assert len(snapshots) == 2
    points = {json.loads(p.read_text())["points"] for p in snapshots}
    assert points == {250, 900}


def test_identical_repoll_mints_no_new_snapshot(tmp_path):
    conn, _ = run(tmp_path, [MAMBA_HIT])
    _, second = run(tmp_path, [MAMBA_HIT], conn=conn)
    assert conn.execute("SELECT COUNT(*) c FROM raw_items").fetchone()["c"] == 1
    assert len(list((tmp_path / "raw" / "hn").glob("38513908.*.json"))) == 1


def test_non_numeric_object_id_rejected(tmp_path):
    """objectID is external input used in a filesystem path — traversal
    attempts must be skipped, never written (PR-review critical)."""
    evil = {**MAMBA_HIT, "objectID": "../../../etc/evil"}
    conn, result = run(tmp_path, [evil])
    assert result.items_new == 0
    assert conn.execute("SELECT COUNT(*) c FROM raw_items").fetchone()["c"] == 0
    assert not (tmp_path / "etc").exists()
    assert list((tmp_path / "raw" / "hn").glob("*")) == []


def test_truncated_day_surfaces_as_error(tmp_path):
    conn = connect(tmp_path / "test.sqlite")
    result = pipeline.ingest_day(
        conn, DAY, client=FakeClient([MAMBA_HIT], truncated=True), raw_dir=tmp_path / "raw" / "hn"
    )
    assert result.errors == 1  # a capped day is a machine-visible data gap


def test_hit_without_ids_counted_seen_but_no_signal(tmp_path):
    conn, result = run(tmp_path, [NO_ID_HIT])
    assert result.items_seen == 1
    assert result.items_new == 0
    assert conn.execute("SELECT COUNT(*) c FROM signals").fetchone()["c"] == 0
    assert conn.execute("SELECT COUNT(*) c FROM raw_items").fetchone()["c"] == 1


def test_failed_fetch_counts_one_error(tmp_path):
    _, result = run(tmp_path, None)
    assert result == pipeline.IngestResult(source="hn", items_seen=0, items_new=0, errors=1)


def test_yield_floor_checked_even_on_weekends(tmp_path, caplog):
    conn = connect(tmp_path / "test.sqlite")
    sunday = date(2023, 12, 3)
    with caplog.at_level("ERROR"):
        pipeline.ingest_day(conn, sunday, client=FakeClient([]), raw_dir=tmp_path / "raw" / "hn")
    assert "YIELD FLOOR VIOLATION" in caplog.text
