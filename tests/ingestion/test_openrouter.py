"""OpenRouter lane: JSON + RSC parsing, drift tolerance, mapping, idempotent ingest."""

from __future__ import annotations

import json

from frontier_intel.ingestion.openrouter.client import PAGE_URL
from frontier_intel.ingestion.openrouter.parse import (
    _base_slug,
    parse_api_json,
    parse_rsc_page,
    parse_snapshot,
)
from frontier_intel.ingestion.openrouter.pipeline import ingest
from frontier_intel.storage import connect


def _api(*objs) -> str:
    return json.dumps({"data": list(objs)})


def _rsc(*objs) -> str:
    """Build a page fixture the way Next.js does: each object lives in the RSC stream
    inside a self.__next_f.push([n, "<js-string>"]) — so we json.dumps twice (once for
    the JSON, once for the JS-string literal), matching the real escaping exactly."""
    chunks = []
    for i, o in enumerate(objs):
        stream = f"{i}a:{json.dumps(o)}"
        chunks.append(f"self.__next_f.push([1,{json.dumps(stream)}])")
    return "<!doctype html><html><body>" + "".join(chunks) + "</body></html>"


def test_parse_api_json_reads_permaslug():
    rows = parse_api_json(
        _api(
            {"model_permaslug": "anthropic/claude-4.8-opus-20260101",
             "total_prompt_tokens": 100, "total_completion_tokens": 10,
             "count": 5, "date": "2026-06-01"}
        )
    )
    assert len(rows) == 1
    r = rows[0]
    # model_slug keeps the FULL permaslug (variants are distinct usage streams);
    # canonical_key derives from the date-stripped BASE so variants aggregate.
    assert r.model_slug == "anthropic/claude-4.8-opus-20260101"
    assert r.canonical_key == "claude48opus"
    assert r.lab_key == "anthropic" and r.prompt_tokens == 100 and r.requests == 5
    assert r.observed_date == "2026-06-01"


def test_dated_variants_never_collide_and_aggregate_per_key(tmp_path):
    """Review C1: r1 + r1-0528 co-occur on one date (31 collisions measured live).
    Full-permaslug PKs keep both rows; load_usage_series sums them per key."""
    from frontier_intel.registry.adoption import load_usage_series

    conn = connect(tmp_path / "t.sqlite")
    text = _api(
        {"model_permaslug": "deepseek/deepseek-r1", "total_prompt_tokens": 100,
         "total_completion_tokens": 0, "count": 1, "date": "2026-06-01"},
        {"model_permaslug": "deepseek/deepseek-r1-0528", "total_prompt_tokens": 40,
         "total_completion_tokens": 0, "count": 1, "date": "2026-06-01"},
    )

    class _C:
        def fetch_rankings(self, view="month"):
            return text

        def close(self):
            pass

    ingest(conn, client=_C(), wayback=_FakeWayback(), deep=False)
    n = conn.execute("SELECT COUNT(*) FROM model_usage").fetchone()[0]
    assert n == 2  # both variants persisted — no overwrite, no drop
    series = load_usage_series(conn)
    assert series["deepseek-r1"] == [("2026-06-01", 140)]  # summed per canonical key


def test_parse_rsc_page_reads_model_key_and_handles_unicode():
    # older page uses `model` (not `model_permaslug`) + carries non-ASCII in other fields.
    html = _rsc(
        {"model": "deepseek/deepseek-r1", "total_prompt_tokens": 263182733,
         "total_completion_tokens": 500, "count": 50604, "date": "2024-11-05",
         "note": "café — façade"},
        {"model": "x/unrelated-object-without-tokens", "foo": 1},  # skipped (no tokens)
    )
    rows = parse_rsc_page(html)
    assert len(rows) == 1  # the tokenless object is ignored
    r = rows[0]
    assert r.model_slug == "deepseek/deepseek-r1"
    assert r.canonical_key == "deepseek-r1" and r.lab_key == "deepseek"
    assert r.prompt_tokens == 263182733 and r.observed_date == "2024-11-05"


def test_parse_snapshot_sniffs_shape():
    assert parse_snapshot(_api({"model": "openai/gpt-5", "total_prompt_tokens": 1,
                                "total_completion_tokens": 0, "count": 1,
                                "date": "2026-06-01"}))[0].lab_key == "openai"
    assert parse_snapshot("<html>no data</html>") == []


def test_base_slug_strips_versions_keeps_real_tails():
    assert _base_slug("deepseek/deepseek-r1-0528") == "deepseek/deepseek-r1"
    assert _base_slug("x-ai/grok-4.20") == "x-ai/grok-4.20"  # not a date


class _FakeClient:
    def fetch_rankings(self, view="month"):
        return _api(
            {"model_permaslug": "anthropic/claude-4.8-opus", "total_prompt_tokens": 9,
             "total_completion_tokens": 1, "count": 2, "date": "2026-06-01"}
        )

    def close(self):
        pass


class _FakeWayback:
    def cdx(self, url, **kw):
        return []  # no archived history in this unit test

    def snapshot(self, ts, url):
        return None

    def close(self):
        pass


def test_ingest_persists_and_is_idempotent(tmp_path):
    conn = connect(tmp_path / "t.sqlite")
    res = ingest(conn, client=_FakeClient(), wayback=_FakeWayback(), deep=False)
    assert res.items_seen == 1 and res.errors == 0
    assert conn.execute("SELECT COUNT(*) FROM model_usage").fetchone()[0] == 1
    # re-run: same PK -> upsert, still one row
    ingest(conn, client=_FakeClient(), wayback=_FakeWayback(), deep=False)
    assert conn.execute("SELECT COUNT(*) FROM model_usage").fetchone()[0] == 1
    row = conn.execute("SELECT model_slug, lab_key, view FROM model_usage").fetchone()
    assert row["model_slug"] == "anthropic/claude-4.8-opus" and row["view"] == "month"


class _HistoryWayback:
    """Stub Wayback serving both deep legs: one archived API-JSON snapshot and one
    archived /rankings page with a 2-date embedded series."""

    API_SNAP_URL = "https://openrouter.ai/api/frontend/v1/rankings/models?view=month"

    def cdx(self, url, **kw):
        if url == PAGE_URL:
            return [("20260611000000", PAGE_URL)]
        return [("20260601000000", self.API_SNAP_URL)]

    def snapshot(self, ts, url):
        if url == self.API_SNAP_URL:
            return _api(
                {"model_permaslug": "deepseek/deepseek-r1", "total_prompt_tokens": 40_000_000,
                 "total_completion_tokens": 0, "count": 1, "date": "2026-02-15"}
            )
        return _rsc(
            {"model": "deepseek/deepseek-r1", "total_prompt_tokens": 50_000_000,
             "total_completion_tokens": 0, "count": 1, "date": "2026-03-01"},
            {"model": "deepseek/deepseek-r1", "total_prompt_tokens": 8_000_000_000,
             "total_completion_tokens": 0, "count": 1, "date": "2026-06-10"},
        )

    def close(self):
        pass


def test_deep_reconstruction_builds_dated_series(tmp_path):
    # the deep path stitches live + archived page history into one dated series,
    # so the same model has observations across a >90-day span (enables momentum).
    conn = connect(tmp_path / "t.sqlite")
    res = ingest(conn, client=_FakeClient(), wayback=_HistoryWayback(), deep=True)
    assert res.errors == 0
    span = conn.execute(
        "SELECT MIN(observed_date), MAX(observed_date) FROM model_usage "
        "WHERE canonical_key = 'deepseek-r1'"
    ).fetchone()
    assert span[0] == "2026-02-15" and span[1] == "2026-06-10"  # historic series present
    srcs = {r[0] for r in conn.execute("SELECT DISTINCT source FROM model_usage")}
    assert srcs == {"live", "wayback_api", "wayback_page"}
