"""HF pipeline: re-poll semantics, raw-snapshot keying, guards, yield floor."""

import hashlib
import json
from datetime import date

from frontier_intel.ingestion.huggingface import pipeline
from frontier_intel.ingestion.huggingface.client import RawPage
from frontier_intel.storage import connect

MONDAY = date(2026, 1, 5)
SATURDAY = date(2026, 1, 3)


class FakeClient:
    """Stands in for HFPapersClient: persists canned pages like the real
    client does (the raw_items rows it produces must reference files that
    actually exist — the file/DB seam is part of what these tests cover)."""

    def __init__(self, pages, raw_dir=None):
        self.pages = pages  # list of (page_n, blob)
        self.raw_dir = raw_dir
        self.calls = 0

    def fetch_day(self, day):
        self.calls += 1
        if self.pages is None:
            return None
        out = []
        for page_n, blob in self.pages:
            digest = hashlib.sha256(blob).hexdigest()[:12]
            path = self.raw_dir / f"{day.isoformat()}.p{page_n}.{digest}.json"
            self.raw_dir.mkdir(parents=True, exist_ok=True)
            if not path.exists():
                path.write_bytes(blob)
            out.append(RawPage(page=page_n, blob=blob, path=path))
        return out


def hf_page(upvotes=10, comments=2, pid="2312.00752", day=MONDAY):
    return json.dumps(
        [
            {
                "paper": {
                    "id": pid,
                    "upvotes": upvotes,
                    "submittedOnDailyAt": f"{day.isoformat()}T00:00:00.000Z",
                },
                "numComments": comments,
                "publishedAt": "2023-12-01T10:00:00.000Z",
            }
        ]
    ).encode()


def make_conn(tmp_path):
    return connect(tmp_path / "test.sqlite")


def test_repoll_refreshes_value_not_identity(tmp_path, monkeypatch):
    conn = make_conn(tmp_path)
    monkeypatch.setattr(pipeline, "utcnow_iso", lambda: "2026-01-05T10:00:00Z")
    first = pipeline.ingest_day(
        conn, MONDAY, client=FakeClient([(0, hf_page(upvotes=10))], raw_dir=tmp_path / "raw")
    )
    assert (first.items_seen, first.items_new, first.errors) == (1, 1, 0)

    monkeypatch.setattr(pipeline, "utcnow_iso", lambda: "2026-01-05T16:00:00Z")
    second = pipeline.ingest_day(
        conn, MONDAY, client=FakeClient([(0, hf_page(upvotes=25))], raw_dir=tmp_path / "raw")
    )
    assert (second.items_seen, second.items_new) == (1, 0)  # same row, refreshed

    rows = conn.execute("SELECT * FROM signals").fetchall()
    assert len(rows) == 1
    row = rows[0]
    assert row["value"] == 25  # fetch-time state refreshed
    assert row["observed_at"] == "2026-01-05T10:00:00Z"  # first seen, immutable
    assert row["last_observed_at"] == "2026-01-05T16:00:00Z"
    assert row["event_at"] == "2026-01-05T00:00:00Z"


def test_raw_items_grow_only_on_payload_change(tmp_path):
    conn = make_conn(tmp_path)

    def raw_count():
        return conn.execute("SELECT COUNT(*) c FROM raw_items WHERE source='hf_papers'").fetchone()[
            "c"
        ]

    rd = tmp_path / "raw"
    pipeline.ingest_day(conn, MONDAY, client=FakeClient([(0, hf_page(upvotes=10))], raw_dir=rd))
    assert raw_count() == 1
    # identical bytes -> same hash key -> no new snapshot
    pipeline.ingest_day(conn, MONDAY, client=FakeClient([(0, hf_page(upvotes=10))], raw_dir=rd))
    assert raw_count() == 1
    # payload changed -> a second snapshot is minted
    pipeline.ingest_day(conn, MONDAY, client=FakeClient([(0, hf_page(upvotes=25))], raw_dir=rd))
    assert raw_count() == 2
    # THE SEAM: every raw_items row references a file that exists on disk
    from pathlib import Path

    for row in conn.execute("SELECT payload_path FROM raw_items WHERE source='hf_papers'"):
        assert Path(row["payload_path"]).exists()


def test_future_date_guard_makes_no_http_calls(tmp_path):
    conn = make_conn(tmp_path)
    client = FakeClient([])
    result = pipeline.ingest_day(conn, date(2099, 1, 1), client=client)
    assert client.calls == 0
    assert (result.items_seen, result.items_new, result.errors) == (0, 0, 0)


def test_empty_weekday_triggers_yield_floor_alert(tmp_path, caplog):
    conn = make_conn(tmp_path)
    with caplog.at_level("ERROR"):
        result = pipeline.ingest_day(conn, MONDAY, client=FakeClient([]))
    assert result.items_seen == 0
    assert any("YIELD FLOOR" in r.message for r in caplog.records)


def test_empty_saturday_is_a_quiet_day_not_an_alert(tmp_path, caplog):
    conn = make_conn(tmp_path)
    with caplog.at_level("ERROR"):
        result = pipeline.ingest_day(conn, SATURDAY, client=FakeClient([]))
    assert result.items_seen == 0
    assert not any("YIELD FLOOR" in r.message for r in caplog.records)


def test_permanent_fetch_failure_counts_as_error(tmp_path):
    conn = make_conn(tmp_path)

    class FailingClient:
        def fetch_day(self, day):
            return None

    result = pipeline.ingest_day(conn, MONDAY, client=FailingClient())
    assert (result.items_seen, result.items_new, result.errors) == (0, 0, 1)
