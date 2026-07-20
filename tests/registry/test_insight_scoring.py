"""Insight scoring: engagement percentile, authority tiers, dedupe/corroboration."""

from __future__ import annotations

from datetime import date

from frontier_intel.registry.insight_scoring import load_scored_insights
from frontier_intel.storage import connect

AS_OF = date(2026, 7, 19)


def _post(conn, post_id, handle, likes, text="some announcement text", entity=None,
          lab="deepseek", created="2026-07-10T00:00:00Z"):
    conn.execute(
        "INSERT INTO x_posts (post_id, handle, lab_key, text, created_at, likes, reposts, "
        "entity_id, retrieved_at) VALUES (?,?,?,?,?,?,0,?, 'now')",
        (post_id, handle, lab, text, created, likes, entity),
    )


def _insight(conn, summary, url, kind="release", lab="deepseek", source_type="x_post",
             confidence="high", quote="verbatim span from the source"):
    conn.execute(
        "INSERT INTO insights (lab_key, source_type, source_url, kind, summary, quote, "
        "confidence, extracted_at) VALUES (?,?,?,?,?,?,?, 'now')",
        (lab, source_type, url, kind, summary, quote, confidence),
    )


def test_engagement_outlier_outranks_routine_post(tmp_path):
    conn = connect(tmp_path / "t.sqlite")
    # one handle: routine posts at ~100 likes, one 30x outlier (the real event)
    for i, likes in enumerate([90, 100, 110, 3000]):
        _post(conn, str(1000 + i), "deepseek_ai", likes)
    _insight(conn, "DeepSeek launched V-next with 1M context",
             "https://x.com/deepseek_ai/status/1003")
    _insight(conn, "DeepSeek API discount extended to next month",
             "https://x.com/deepseek_ai/status/1000")
    conn.commit()
    scored = load_scored_insights(conn, AS_OF)
    assert scored[0].summary.startswith("DeepSeek launched")  # outlier wins
    assert scored[0].breakdown["engagement"] > scored[1].breakdown["engagement"]


def test_authority_tiers_card_beats_org_beats_person(tmp_path):
    conn = connect(tmp_path / "t.sqlite")
    _post(conn, "1", "deepseek_ai", 100)  # org (entity NULL)
    from frontier_intel.registry.accumulator import get_or_create_entity

    eid = get_or_create_entity(conn, kind="person", name="Some Person", origin="t", now="now")
    _post(conn, "2", "someperson", 100, entity=eid)
    conn.execute(
        "INSERT INTO model_cards (natural_key, lab_key, kind, source, model, url, "
        "published_at, retrieved_at) VALUES ('hf:x','deepseek','model_card','huggingface',"
        "'x','https://huggingface.co/x','2026-07-10','now')"
    )
    _insight(conn, "development alpha entirely distinct topic",
             "https://x.com/deepseek_ai/status/1")
    _insight(conn, "development beta wholly separate matter",
             "https://x.com/someperson/status/2")
    _insight(conn, "development gamma unrelated third thing",
             "https://huggingface.co/x", source_type="model_card")
    conn.commit()
    by_summary = {s.summary.split()[1]: s for s in load_scored_insights(conn, AS_OF)}
    assert by_summary["gamma"].source_tier == "model_card"
    assert by_summary["alpha"].source_tier == "x_org"
    assert by_summary["beta"].source_tier == "x_person"
    a = {k: v.breakdown["authority"] for k, v in by_summary.items()}
    assert a["gamma"] > a["alpha"] > a["beta"]


def test_dedupe_clusters_same_development_and_corroborates(tmp_path):
    conn = connect(tmp_path / "t.sqlite")
    _post(conn, "1", "deepseek_ai", 5000)
    _post(conn, "2", "deepseek_ai", 200)
    # same development, two sources (near-identical summaries) + one unrelated
    _insight(conn, "DeepSeek-V4 Preview launched with 1M context window",
             "https://x.com/deepseek_ai/status/1")
    _insight(conn, "DeepSeek-V4 Preview launched with a 1M context window",
             "https://x.com/deepseek_ai/status/2")
    _insight(conn, "Input cache price reduced by half", "https://x.com/deepseek_ai/status/2",
             kind="efficiency")
    conn.commit()
    scored = load_scored_insights(conn, AS_OF)
    assert len(scored) == 2  # V4 pair merged, price cut separate
    v4 = next(s for s in scored if "V4" in s.summary)
    assert v4.corroboration == 2  # cluster size = corroboration signal
    assert v4.source_url.endswith("/1")  # highest-engagement member represents


def test_confidence_multiplier_dampens_weak_support(tmp_path):
    conn = connect(tmp_path / "t.sqlite")
    _post(conn, "1", "h", 100)
    _post(conn, "2", "h", 100)
    _insight(conn, "strongly supported development one", "https://x.com/h/status/1",
             confidence="high")
    _insight(conn, "weakly supported development two", "https://x.com/h/status/2",
             confidence="low")
    conn.commit()
    scored = {s.summary.split()[-1]: s for s in load_scored_insights(conn, AS_OF)}
    assert scored["one"].score > scored["two"].score
    assert scored["two"].breakdown["confidence_mult"] == 0.6