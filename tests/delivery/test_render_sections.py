"""Render: People-moves (verified vs rumor-tier) + Lab-signals sections."""

from __future__ import annotations

from frontier_intel.delivery.model import InsightItem, MoveItem, ReportBundle, ReportContext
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
    movers_as_of="2026-07-19",
)

VERIFIED = MoveItem(
    person="baptiste roziere", from_org="meta_fair", to_org="mistral", when="2024-09-01",
    status="verified", n_sources=2, attention=0,
    evidence_url="https://example.com/evidence",
    tickers=("ASML", "NVDA"), note="baptiste roziere → Mistral AI",
)
RUMOR = MoveItem(
    person="yuhuai (tony) wu", from_org="xai", to_org="unknown_destination", when="2026-02-10",
    status="rumor", n_sources=1, attention=9000,
    evidence_url="https://x.com/yuhuai/status/1",
    tickers=(), note="yuhuai (tony) wu → unknown_destination (private/unknown destination — watch)",
)
RELEASE = InsightItem(
    lab_key="deepseek", lab_name="DeepSeek", kind="release",
    summary="DeepSeek launched V4 Preview with 1M context",
    quote="DeepSeek-V4 Preview is officially live", source_url="https://x.com/deepseek_ai/status/9",
    source_tier="x_org", event_date="2026-04-24", score=0.81, corroboration=3,
)
CORPORATE = InsightItem(
    lab_key="anthropic", lab_name="Anthropic", kind="corporate_event",
    summary="Ben Bernanke appointed to Anthropic's Long-Term Benefit Trust",
    quote="Ben Bernanke appointed to Anthropic's Long-Term Benefit Trust",
    source_url="https://www.anthropic.com/news/bernanke", source_tier="newsroom",
    event_date=None, score=0.4, corroboration=1,
)


def _bundle():
    return ReportBundle(context=CTX, move_items=(VERIFIED, RUMOR), insights=(RELEASE, CORPORATE))


def test_rumors_are_labeled_never_interleaved():
    out = render(_bundle(), "investment")
    moves_at = out.index("## People moves")
    rumor_at = out.index("Unconfirmed signals (rumor tier)")
    verified_at = out.index("baptiste roziere")
    tony_at = out.index("yuhuai (tony) wu")
    assert moves_at < verified_at < rumor_at < tony_at  # verified block strictly first
    assert "act as WATCH items, not facts" in out  # epistemic banner present
    assert "attention 9000" in out


def test_investment_gets_tickers_and_watch_note():
    out = render(_bundle(), "investment")
    assert "ASML, NVDA" in out  # verified move -> destination proxies
    assert "private/unknown destination — watch" in out  # F3 honest-unknown
    assert "https://example.com/evidence" in out  # cited


def test_ai_team_gets_watch_framing_not_tickers():
    out = render(_bundle(), "ai_team")
    assert "who to watch" in out
    assert "ASML" not in out


def test_insight_persona_ordering_and_grounding():
    inv = render(_bundle(), "investment")
    ai = render(_bundle(), "ai_team")
    # investment leads with the corporate event; ai_team leads with the release
    assert inv.index("Bernanke") < inv.index("V4 Preview")
    assert ai.index("V4 Preview") < ai.index("Bernanke")
    # F4: the verbatim span renders as a quote with its citation
    assert "> DeepSeek-V4 Preview is officially live" in inv
    assert "3 sources" in inv  # corroboration surfaces


def test_empty_bundle_renders_without_new_sections():
    out = render(ReportBundle(context=CTX), "investment")
    assert "People moves" not in out and "Lab signals" not in out