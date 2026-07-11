"""HF pipeline: re-poll semantics, drift-keyed raw snapshots, guards, yield floor."""

import json
from datetime import date

from frontier_intel.ingestion.huggingface import pipeline
from frontier_intel.storage import connect

MONDAY = date(2026, 1, 5)
SATURDAY = date(2026, 1, 3)


class FakeClient:
    """Stands in for HFPapersClient: returns canned pages, counts calls."""

    def __init__(self, pages):
        self.pages = pages
        self.calls = 0

    def fetch_day(self, day):
        self.calls += 1
        return self.pages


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
    first = pipeline.ingest_day(conn, MONDAY, client=FakeClient([(0, hf_page(upvotes=10))]))
    assert (first.items_seen, first.items_new, first.errors) == (1, 1, 0)

    monkeypatch.setattr(pipeline, "utcnow_iso", lambda: "2026-01-05T16:00:00Z")
    second = pipeline.ingest_day(conn, MONDAY, client=FakeClient([(0, hf_page(upvotes=25))]))
    assert (second.items_seen, second.items_new) == (1, 0)  # same row, refreshed

    rows = conn.execute("SELECT * FROM signals").fetchall()
    assert len(rows) == 1
    row = rows[0]
    assert row["value"] == 25  # fetch-time state refreshed
    assert row["observed_at"] == "2026-01-05T10:00:00Z"  # first seen, immutable
    assert row["last_observed_at"] == "2026-01-05T16:00:00Z"
    assert row["event_at"] == "2026-01-05T00:00:00Z"


def test_raw_items_grow_only_on_drift(tmp_path):
    conn = make_conn(tmp_path)

    def raw_count():
        return conn.execute("SELECT COUNT(*) c FROM raw_items WHERE source='hf_papers'").fetchone()[
            "c"
        ]

    pipeline.ingest_day(conn, MONDAY, client=FakeClient([(0, hf_page(upvotes=10))]))
    assert raw_count() == 1
    # identical consumed data -> same drift hash -> no new snapshot
    pipeline.ingest_day(conn, MONDAY, client=FakeClient([(0, hf_page(upvotes=10))]))
    assert raw_count() == 1
    # upvotes moved -> drift hash changes -> a second snapshot is minted
    pipeline.ingest_day(conn, MONDAY, client=FakeClient([(0, hf_page(upvotes=25))]))
    assert raw_count() == 2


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
