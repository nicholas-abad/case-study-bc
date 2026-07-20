"""Release importance: adoption(percentile)+momentum+authority x recency, card->paper."""

from __future__ import annotations

from datetime import date

from frontier_intel.registry.release_importance import (
    Release,
    link_cards_to_papers,
    rank_releases,
    recency_weight,
    score_release,
)
from frontier_intel.storage import connect

ASOF = date(2026, 7, 18)


def test_recency_halves_at_half_life():
    assert recency_weight("2026-07-18", ASOF) == 1.0  # today
    assert abs(recency_weight("2026-03-20", ASOF) - 0.5) < 0.02  # ~120 days -> ~0.5
    assert recency_weight("2020-01-01", ASOF) < 0.01  # years old -> ~0
    assert recency_weight(None, ASOF) == 0.3  # undated -> neutral-low


def test_adoption_and_recency_combine():
    # same adoption percentile, recent decays less than old.
    recent = score_release(
        Release("R", "deepseek", "model_card", None, "2026-06-01", None, usage_pct=0.9), ASOF
    )
    old = score_release(
        Release("O", "x", "model_card", None, "2023-06-01", None, usage_pct=0.9), ASOF
    )
    assert recent.score > old.score
    assert recent.breakdown["adoption"] > 0


def test_momentum_lifts_a_riser():
    # two identical releases; the one with positive momentum scores higher.
    rising = score_release(
        Release("A", "x", "model_card", None, "2026-06-01", None, usage_pct=0.5, momentum=0.4),
        ASOF,
    )
    flat = score_release(
        Release("B", "x", "model_card", None, "2026-06-01", None, usage_pct=0.5, momentum=0.0),
        ASOF,
    )
    assert rising.score > flat.score
    assert rising.breakdown["momentum"] > 0


def test_closed_lab_system_card_not_buried():
    # a fresh closed-lab system card (no usage, no downloads) still outranks a stale
    # open model on the authority floor + recency.
    sys_card = score_release(
        Release("GPT-5 SC", "openai", "system_card", None, "2026-06-01", None), ASOF
    )
    stale_open = score_release(Release("Old", "x", "model_card", 900_000, "2023-01-01", None), ASOF)
    assert sys_card.score > stale_open.score
    assert sys_card.breakdown["authority"] > 0 and sys_card.breakdown["adoption"] == 0


def test_link_cards_to_papers(tmp_path):
    conn = connect(tmp_path / "t.sqlite")
    conn.execute(
        "INSERT INTO model_cards (natural_key, lab_key, kind, source, url, text, retrieved_at) "
        "VALUES ('hf:deepseek-ai/DeepSeek-R1','deepseek','model_card','huggingface',"
        "'https://huggingface.co/deepseek-ai/DeepSeek-R1',"
        "'See our paper at https://arxiv.org/abs/2501.12948 for details.','2026-07-18')"
    )
    conn.commit()
    assert link_cards_to_papers(conn) == 1
    got = conn.execute("SELECT paper_arxiv_id FROM model_cards").fetchone()["paper_arxiv_id"]
    assert got == "2501.12948"  # linked card -> paper


def test_rank_orders_by_importance(tmp_path):
    conn = connect(tmp_path / "t.sqlite")
    # a recent, heavily-used model vs a stale, lightly-used one.
    for slug, tokens in [("deepseek/deepseek-r1", 8_000_000), ("qwen/qwen-2.5-72b-instruct", 100)]:
        conn.execute(
            "INSERT INTO model_usage (model_slug, canonical_key, lab_key, observed_date, view, "
            "prompt_tokens, completion_tokens, requests, source, observed_at) "
            "VALUES (?,?,?, '2026-07-01','month',?,0,0,'live','now')",
            (slug, _ck(slug), _lab(slug), tokens),
        )
    for model, lab, pub in [
        ("deepseek-ai/DeepSeek-R1", "deepseek", "2026-06-01"),
        ("Qwen/Qwen2.5-72B-Instruct", "qwen", "2024-01-01"),
    ]:
        conn.execute(
            "INSERT INTO model_cards (natural_key, lab_key, kind, source, model, url, "
            "published_at, retrieved_at) VALUES (?,?,'model_card','huggingface',?,?,?,'now')",
            (f"hf:{model}", lab, model, f"https://hf/{model}", pub),
        )
    conn.commit()
    ranked = rank_releases(conn, ASOF)
    assert ranked[0].lab_key == "deepseek"  # recent + adopted tops stale + unused


def _ck(slug):
    from frontier_intel.registry.model_identity import canonical_key

    return canonical_key(slug)


def _lab(slug):
    from frontier_intel.registry.model_identity import lab_of

    return lab_of(slug)
