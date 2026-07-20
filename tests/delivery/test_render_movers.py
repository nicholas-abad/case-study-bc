"""Render: the Adoption Movers section, per persona + vintage + noise floor."""

from __future__ import annotations

from frontier_intel.delivery.model import Mover, ReportBundle, ReportContext
from frontier_intel.delivery.render import render

CTX = ReportContext(
    generated_at="2026-07-19T00:00:00Z",
    git_rev="abc1234",
    run_at="2026-07-01T00:00:00Z",
    channel="live",
    materiality_version="v2",
    claims_version="v2",
    techniques_version="v1",
    total_movements=0,
    movers_as_of="2026-07-02",
)

RISER = Mover(
    canonical_key="deepseek-v4-pro",
    lab_key="deepseek",
    lab_name="DeepSeek",
    adoption_pct=0.95,
    momentum=0.30,
    direction="rising",
    tickers=("NVDA", "0981.HK"),
    thesis="DeepSeek inference usage rising — demand tailwind for its compute/proxy exposure",
    ai_team_note="deepseek-v4-pro adoption rising — evaluate for adoption",
)
FLAT = Mover(
    canonical_key="gemma-2-27b-it",
    lab_key="google_deepmind",
    lab_name="Google DeepMind",
    adoption_pct=0.4,
    momentum=0.01,  # below the noise floor -> withheld
    direction="flat",
    tickers=("GOOGL",),
    thesis="Google DeepMind inference usage stable",
    ai_team_note="gemma-2-27b-it adoption steady",
)


def test_investment_shows_tickers_and_thesis():
    out = render(ReportBundle(context=CTX, movers=(RISER, FLAT)), "investment")
    assert "## Adoption movers" in out
    assert "as of `2026-07-02`" in out  # its own vintage, not run_at
    assert "▲ rising" in out
    assert "NVDA, 0981.HK" in out  # lab public proxies
    assert "demand tailwind" in out
    assert "1 of 2 tracked models" in out  # FLAT withheld below the noise floor
    assert "gemma-2-27b-it" not in out


def test_ai_team_shows_note_not_tickers():
    out = render(ReportBundle(context=CTX, movers=(RISER,)), "ai_team")
    assert "## Adoption movers" in out
    assert "evaluate for adoption" in out
    assert "NVDA" not in out  # ai_team read is adopt/investigate, not tickers


def test_no_movers_section_when_empty():
    out = render(ReportBundle(context=CTX), "investment")
    assert "Adoption movers" not in out  # backward-compatible: no movers -> no section
