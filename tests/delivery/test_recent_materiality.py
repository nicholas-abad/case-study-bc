"""Recent-materiality pass (Option B): cross-vendor concordance, the lead
re-rank, and the both-answers render (the transparency requirement)."""

from __future__ import annotations

import sqlite3

from frontier_intel.delivery.build import (
    RECENT_MATERIALITY_VERSION,
    _recent_materiality_reads,
)
from frontier_intel.delivery.model import InsightItem, LeadMateriality, VendorVerdict
from frontier_intel.delivery.render import _render_materiality, select_lead


def _seed(rows: list[tuple]) -> sqlite3.Connection:
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    conn.execute(
        """CREATE TABLE recent_materiality (
            source_url TEXT, persona TEXT, vendor TEXT, prompt_version TEXT,
            run_id INTEGER, score INTEGER, verdict TEXT, rationale TEXT, created_at TEXT)"""
    )
    conn.executemany(
        "INSERT INTO recent_materiality (source_url, persona, vendor, score, verdict, "
        "rationale, prompt_version, created_at) VALUES (?,?,?,?,?,?,?,?)",
        [(*r, RECENT_MATERIALITY_VERSION, "t") for r in rows],
    )
    conn.commit()
    return conn


def test_concordance_agree_same_label():
    # both land in the SAME verdict band (3,4 -> both thesis-relevant) -> agree,
    # even though the scores differ by one. Consensus is the conservative (lower).
    conn = _seed(
        [
            ("u1", "investment", "sonnet", 3, "watch", "worth tracking."),  # raw label off-rubric
            ("u1", "investment", "openai", 4, "thesis-relevant", "strengthens thesis."),
        ]
    )
    reads = _recent_materiality_reads(conn)
    m = reads["u1"]["investment"]
    assert m.agree and not m.contested  # same derived band
    # verdict labels are DERIVED from score (rubric), never the raw model field:
    assert all(v.verdict == "thesis-relevant" for v in m.verdicts)
    assert m.score == 3 and m.verdict == "thesis-relevant"  # conservative (lower score)
    assert m.question  # the surfaced question is populated


def test_concordance_one_notch_is_not_agree():
    # scores 2 and 3 straddle a band boundary (watch vs thesis-relevant): a
    # one-notch difference — NOT agree (so the UI won't claim a false "concur"),
    # NOT contested (gap is only 1).
    conn = _seed(
        [
            ("u3", "investment", "sonnet", 2, "watch", "narrative only."),
            ("u3", "investment", "openai", 3, "watch", "off-rubric label, score 3."),
        ]
    )
    m = _recent_materiality_reads(conn)["u3"]["investment"]
    assert not m.agree and not m.contested
    assert {v.verdict for v in m.verdicts} == {"watch", "thesis-relevant"}
    assert m.verdict == "watch"  # conservative


def test_concordance_contested_two_apart():
    # scores 2 and 5 (Δ3) -> contested, flagged, conservative consensus
    conn = _seed(
        [
            ("u2", "ai_team", "sonnet", 5, "adopt", "released weights."),
            ("u2", "ai_team", "openai", 2, "ignore", "research-stage only."),
        ]
    )
    m = _recent_materiality_reads(conn)["u2"]["ai_team"]
    assert m.contested and not m.agree
    assert m.score == 2 and m.verdict == "ignore"  # conservative (lower)


def test_missing_table_is_empty_safe():
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    assert _recent_materiality_reads(conn) == {}


def _item(source_url: str, kind: str, score: float, mat: LeadMateriality | None) -> InsightItem:
    return InsightItem(
        lab_key="deepseek",
        lab_name="DeepSeek",
        kind=kind,
        summary="s",
        quote="q",
        source_url=source_url,
        source_tier="x_org",
        event_date="2026-07-01",
        score=score,
        corroboration=1,
        materiality={mat.persona: mat} if mat else {},
    )


def test_select_lead_reranks_material_item_above_higher_score():
    # A buried item (low signal score) judged material (consensus 5) must lead a
    # higher-signal-score item that carries no verdict.
    material = LeadMateriality(
        persona="investment",
        question="q?",
        verdicts=(VendorVerdict("sonnet", 5, "actionable", "r"),),
        score=5,
        verdict="actionable",
        agree=False,
        contested=False,
    )
    buried = _item("buried", "release", score=0.55, mat=material)
    louder = _item("louder", "release", score=0.95, mat=None)
    lead = select_lead((louder, buried), "investment")
    assert lead[0].source_url == "buried"  # materiality wins over raw score


def test_render_shows_both_answers_and_contested_flag():
    mat = LeadMateriality(
        persona="investment",
        question="Is this material?",
        verdicts=(
            VendorVerdict("sonnet", 5, "actionable", "Directly moves NVDA demand."),
            VendorVerdict("openai", 2, "watch", "No clear transmission channel."),
        ),
        score=2,
        verdict="watch",
        agree=False,
        contested=True,
    )
    item = _item("u", "release", 0.7, mat)
    out = "\n".join(_render_materiality(item, "investment"))
    assert "Is this material?" in out  # the question is surfaced
    assert "sonnet" in out and "openai" in out  # both judges named
    assert "Directly moves NVDA demand." in out and "No clear transmission channel." in out
    assert "Contested" in out  # disagreement is flagged, not hidden


def test_render_empty_when_no_materiality():
    assert _render_materiality(_item("u", "release", 0.7, None), "investment") == []
