"""delivery.render: the honesty rules F2-F5, asserted on rendered Markdown."""

from __future__ import annotations

import pytest

from frontier_intel.delivery.render import render


def test_f2_filters_below_floor_and_counts(bundle):
    # Investment: only A (score 4) clears; B (score 2) is withheld but counted.
    md = render(bundle, "investment")
    assert "1 of 2" in md
    assert "Efficient architectures" in md
    assert "A lone preprint" not in md


def test_f2_floor_is_inclusive_at_exactly_three(bundle):
    # Pin the >= boundary: a take scored exactly at the floor must clear,
    # so a future >-vs->= regression fails here.
    from dataclasses import replace

    from frontier_intel.delivery.model import MATERIALITY_FLOOR

    b_take = bundle.movements[1].takes["investment"]  # B is below-floor (score 2)
    at_floor = replace(
        bundle.movements[1],
        takes={"investment": replace(b_take, score=MATERIALITY_FLOOR)},
    )
    b = replace(bundle, movements=(bundle.movements[0], at_floor))
    md = render(b, "investment")
    assert "2 of 2" in md
    assert "A lone preprint" in md


def test_f2_movement_vs_signal_label(bundle):
    inv = render(bundle, "investment")
    assert "MOVEMENT · 2 papers" in inv
    ai = render(bundle, "ai_team")  # here B (single paper) clears
    assert "SIGNAL · 1 paper" in ai


def test_f3_tickers_always_carry_direction(bundle):
    md = render(bundle, "investment")
    # ticker names appear only alongside the direction gloss + thesis
    assert "NVDA, AMD" in md
    assert "deflationary" in md  # 'substitutes' glossed
    assert "Compresses the inference bill." in md


def test_f3_no_implications_block_for_ai_team(bundle):
    # The AI team report must not print market/ticker implications at all.
    md = render(bundle, "ai_team")
    assert "Market implications" not in md
    assert "NVDA" not in md


def test_f4_verbatim_span_present(bundle):
    md = render(bundle, "investment")
    assert "> we observe a 2x speedup" in md


def test_f5_vintage_banner_and_provenance(bundle):
    md = render(bundle, "investment")
    assert "Backtest demonstration" in md
    assert "materiality `v2`" in md and "techniques `v1`" in md
    assert "abc1234" in md  # git rev stamped


def test_unknown_persona_rejected(bundle):
    with pytest.raises(ValueError):
        render(bundle, "nobody")


def test_empty_when_nothing_clears(bundle):
    # Ask for a persona where we drop every take below floor by re-scoring.
    from dataclasses import replace

    low = tuple(
        replace(m, takes={"investment": replace(m.takes["investment"], score=1)})
        for m in bundle.movements
    )
    empty = replace(bundle, movements=low)
    md = render(empty, "investment")
    assert "No movements cleared" in md
    assert "0 of 2" in md


def test_midlarge_exposure_line_renders_separately(bundle):
    """BIT's mandate band gets its own line, distinct from mega-cap proxies."""
    from dataclasses import replace

    m = bundle.movements[0]
    imp = replace(m.implications[0], midlarge_tickers=("CRWV", "RMBS"))
    m2 = replace(m, implications=(imp,) + m.implications[1:])
    b2 = replace(bundle, movements=(m2,) + bundle.movements[1:])
    md = render(b2, "investment")
    assert "mega-cap proxies:" in md
    assert "mid/large-growth exposure: CRWV, RMBS" in md
