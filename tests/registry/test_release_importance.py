"""Release importance: adoption × recency, closed-lab handling, card→paper linking."""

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
    # high downloads + recent > high downloads + old (decay bites)
    recent = score_release(
        Release("R", "deepseek", "model_card", 8_800_000, "2026-06-01", None), ASOF
    )
    old = score_release(Release("O", "x", "model_card", 8_800_000, "2023-06-01", None), ASOF)
    assert recent.score > old.score
    assert recent.breakdown["adoption"] > 0


def test_closed_lab_system_card_not_buried():
    # a fresh closed-lab system card (0 downloads) still outranks a stale open model
    sys_card = score_release(
        Release("GPT-5 SC", "openai", "system_card", None, "2026-06-01", None), ASOF
    )
    stale_open = score_release(Release("Old", "x", "model_card", 900_000, "2023-01-01", None), ASOF)
    assert sys_card.score > stale_open.score  # authority floor + recency wins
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
    for nk, lab, dl, pub in [
        ("a", "deepseek", 8_800_000, "2026-06-01"),
        ("b", "qwen", 500_000, "2024-01-01"),
    ]:
        conn.execute(
            "INSERT INTO model_cards (natural_key, lab_key, kind, source, url, downloads, "
            "published_at, retrieved_at) VALUES (?,?,'model_card','huggingface',?,?,?,'now')",
            (nk, lab, f"https://hf/{nk}", dl, pub),
        )
    conn.commit()
    ranked = rank_releases(conn, ASOF)
    assert ranked[0].lab_key == "deepseek"  # recent + adopted tops stale
