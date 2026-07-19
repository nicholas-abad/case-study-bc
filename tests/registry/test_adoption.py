"""Adoption + momentum: cross-sectional percentile, rank-aggregate, momentum sign."""

from __future__ import annotations

from datetime import date

from frontier_intel.registry.adoption import (
    adoption_percentile,
    momentum,
    score_adoption,
)
from frontier_intel.registry.model_identity import canonical_key
from frontier_intel.storage import connect

AS_OF = date(2026, 6, 1)


def _usage(conn, slug, d, tokens, view="month"):
    conn.execute(
        "INSERT INTO model_usage (model_slug, canonical_key, lab_key, observed_date, view, "
        "prompt_tokens, completion_tokens, requests, source, observed_at) "
        "VALUES (?,?,?,?,?,?,0,0,'live','now')",
        (slug, canonical_key(slug), _lab(slug), d, view, tokens),
    )


def _lab(slug):
    from frontier_intel.registry.model_identity import lab_of

    return lab_of(slug)


def _seed_rising_falling(conn):
    # A rises (low->high), B falls (high->low), across a >90d gap.
    _usage(conn, "x/model-a", "2026-02-01", 100)
    _usage(conn, "x/model-b", "2026-02-01", 1000)
    _usage(conn, "x/model-a", "2026-06-01", 5000)
    _usage(conn, "x/model-b", "2026-06-01", 1000)
    conn.commit()


def test_adoption_percentile_ranks_by_usage(tmp_path):
    conn = connect(tmp_path / "t.sqlite")
    _seed_rising_falling(conn)
    pct = adoption_percentile(conn, AS_OF)
    # at as_of A(5000) > B(1000)
    assert pct[canonical_key("x/model-a")] > pct[canonical_key("x/model-b")]


def test_momentum_sign(tmp_path):
    conn = connect(tmp_path / "t.sqlite")
    _seed_rising_falling(conn)
    mom = momentum(conn, AS_OF, window_days=90)
    assert mom[canonical_key("x/model-a")] > 0  # rising
    assert mom[canonical_key("x/model-b")] < 0  # falling
    scores = {s.canonical_key: s for s in score_adoption(conn, AS_OF)}
    assert scores[canonical_key("x/model-a")].direction == "rising"
    assert scores[canonical_key("x/model-b")].direction == "falling"


def test_momentum_neutral_without_history(tmp_path):
    conn = connect(tmp_path / "t.sqlite")
    _usage(conn, "x/model-a", "2026-06-01", 5000)  # only a recent point, no lag
    conn.commit()
    mom = momentum(conn, AS_OF, window_days=90)
    assert mom[canonical_key("x/model-a")] == 0.0  # can't measure change -> neutral


def test_rank_aggregate_of_openrouter_and_hf(tmp_path):
    conn = connect(tmp_path / "t.sqlite")
    # DeepSeek-R1 appears on BOTH: OpenRouter usage + an HF model_card with downloads.
    _usage(conn, "deepseek/deepseek-r1", "2026-06-01", 8_000_000)
    _usage(conn, "x/other", "2026-06-01", 10)  # a second model so the field isn't trivial
    conn.execute(
        "INSERT INTO model_cards (natural_key, lab_key, kind, source, model, url, downloads, "
        "retrieved_at) VALUES ('hf:deepseek-ai/DeepSeek-R1','deepseek','model_card',"
        "'huggingface','deepseek-ai/DeepSeek-R1','https://hf/x',9000000,'now')"
    )
    conn.commit()
    ck = canonical_key("deepseek/deepseek-r1")
    assert canonical_key("deepseek-ai/DeepSeek-R1") == ck  # crosswalk resolves both sides
    pct = adoption_percentile(conn, AS_OF)
    # R1 tops both the OR field and the HF field -> percentile 1.0 on each -> mean 1.0
    assert pct[ck] == 1.0
