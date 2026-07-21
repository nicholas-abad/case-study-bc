"""The build-side lead-quality gate: only dated, in-window, above-floor items
reach the reports' lead — undated newsroom PR can never open a report again."""

from __future__ import annotations

from datetime import date

import pytest

from frontier_intel.delivery.build import _LEAD_FLOOR, _in_lead_window, _insight_items
from frontier_intel.storage import connect

AS_OF = date(2026, 7, 21)


def test_in_lead_window_boundaries():
    assert _in_lead_window("2026-07-21", AS_OF)  # today
    assert _in_lead_window("2026-04-22", AS_OF)  # cutoff day inclusive
    assert not _in_lead_window("2026-04-21", AS_OF)  # one day too old
    assert not _in_lead_window("2026-07-22", AS_OF)  # future
    assert not _in_lead_window(None, AS_OF)  # undated -> excluded
    assert not _in_lead_window("", AS_OF)


def test_floor_excludes_undated_newsroom_ceiling():
    # undated newsroom scores exactly 0.25; freshly-dated headline-only tops out
    # at 0.46 (0.30*recency + 0.20*0.8) — both under the floor by design
    assert 0.25 < _LEAD_FLOOR and 0.46 < _LEAD_FLOOR


@pytest.fixture
def conn(tmp_path):
    c = connect(tmp_path / "gate.sqlite")
    # a dated, engaged x_post insight (passes the gate: scores ~0.77)
    c.execute(
        "INSERT INTO x_posts (post_id, handle, lab_key, text, created_at, likes,"
        " retrieved_at) VALUES ('p1','openai','openai','big launch text','2026-07-10T00:00:00Z',"
        " 500,'t')"
    )
    c.execute(
        "INSERT INTO insights (lab_key, source_type, source_url, kind, summary, quote,"
        " confidence, extracted_at) VALUES ('openai','x_post',"
        " 'https://x.com/openai/status/p1','release','OpenAI launched a big thing',"
        " 'big launch text','high','2026-07-21T00:00:00Z')"
    )
    # an UNDATED newsroom row (published_at NULL) — the exact shape that used to
    # open the investment report at score 0.25
    c.execute(
        "INSERT INTO blog_posts (lab_key, publisher, url, title, published_at,"
        " retrieved_at) VALUES ('anthropic','anthropic_news','https://a/news/pr',"
        " 'Inviting hard questions', NULL, 't')"
    )
    c.commit()
    return c


def test_gate_keeps_dated_engaged_drops_undated_newsroom(conn):
    items = _insight_items(conn, {}, AS_OF)
    urls = {i.source_url for i in items}
    assert "https://x.com/openai/status/p1" in urls  # dated + above floor -> in
    assert "https://a/news/pr" not in urls  # undated newsroom -> out
    for i in items:  # every survivor is dated, in-window, above the floor
        assert i.event_date is not None and i.score >= _LEAD_FLOOR


def test_signals_as_of_does_not_inherit_stale_adoption_date(conn, monkeypatch):
    """Regression: build_bundle's signals as_of anchored to MAX(model_usage
    .observed_date); with the window gate's `event_date <= as_of`, insights
    FRESHER than the last adoption observation were silently dropped (the
    Qwen3.8-launch bug). Signals must anchor to today, movers keep their own
    vintage."""
    from frontier_intel.delivery import build as build_mod

    # adoption data ends 2026-07-01; the insight (p1) is dated 2026-07-10 — fresher
    conn.execute(
        "INSERT INTO model_usage (model_slug, canonical_key, lab_key, observed_date,"
        " view, prompt_tokens, completion_tokens, requests, source, observed_at)"
        " VALUES ('m','lab/m','openai','2026-07-01','month',10,0,1,'live','t')"
    )
    # minimal scored clustering run so build_bundle's latest_run resolves
    conn.execute(
        "INSERT INTO llm_runs (task, subject_id, model, prompt_version, status,"
        " cost_usd, price_table_version, created_at)"
        " VALUES ('t','t','m','v2','ok',0,'t','t')"
    )
    run_id = conn.execute("SELECT MAX(id) FROM llm_runs").fetchone()[0]
    conn.execute(
        "INSERT INTO cluster_materiality (run_at, cluster_key, persona, prompt_version,"
        " run_id, score, verdict, rationale, observed_at)"
        " VALUES ('2026-07-01T00:00:00Z','k','investment','v2',?,3,'watch','r','t')",
        (run_id,),
    )
    conn.commit()

    class _FixedDT:
        @staticmethod
        def now(tz=None):
            from datetime import datetime as _dt

            return _dt(2026, 7, 21, tzinfo=tz)

    monkeypatch.setattr(build_mod, "datetime", _FixedDT)
    bundle = build_mod.build_bundle(conn)
    urls = {i.source_url for i in bundle.insights}
    assert "https://x.com/openai/status/p1" in urls  # fresher-than-adoption kept
    assert bundle.context.movers_as_of == "2026-07-01"  # movers keep THEIR vintage
