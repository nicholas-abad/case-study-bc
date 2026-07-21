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
# A dated, above-floor corporate event — exercises the renderer's persona
# ordering. NOTE: the current newsroom recipe caps at 0.46, so today's pipeline
# cannot produce a newsroom-tier item like this; it models the FUTURE enriched-
# newsroom lane (and any dated corporate_event from other tiers). The pipeline
# gate itself is tested in tests/delivery/test_lead_gate.py.
CORPORATE = InsightItem(
    lab_key="anthropic", lab_name="Anthropic", kind="corporate_event",
    summary="Ben Bernanke appointed to Anthropic's Long-Term Benefit Trust",
    quote="Ben Bernanke appointed to Anthropic's Long-Term Benefit Trust",
    source_url="https://www.anthropic.com/news/bernanke", source_tier="newsroom",
    event_date="2026-07-01", score=0.61, corroboration=1,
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
    assert "People moves" not in out and "Recent developments" not in out


def test_lead_section_order_and_appendix(bundle):
    """The flip: recent developments lead; the citation-burst movements close as
    a methodology appendix (banner INSIDE the appendix, not before the lead)."""
    from dataclasses import replace

    full = replace(bundle, insights=(RELEASE, CORPORATE), move_items=(VERIFIED, RUMOR))
    for persona in ("investment", "ai_team"):
        md = render(full, persona)
        lead = md.index("## Recent developments")
        moves = md.index("## People moves")
        appendix = md.index("## Appendix — movements")
        assert lead < moves < appendix
    # backtest banner renders only inside the appendix (bundle ctx is s2)
    inv = render(full, "investment")
    if "Backtest demonstration" in inv:
        assert inv.index("Backtest demonstration") > inv.index("## Appendix — movements")
    # movements demoted to ### under the appendix heading
    assert "### 1. " in inv and "\n## 1. " not in inv


def test_appendix_skipped_when_no_movements():
    md = render(ReportBundle(context=CTX, insights=(RELEASE,)), "investment")
    assert "## Appendix" not in md and "materiality bar" not in md


def test_per_lab_cap_stops_one_lab_monopolizing_the_lead():
    from dataclasses import replace

    # four same-lab items + one other-lab item: lab cap (2) must bite
    dupes = tuple(
        replace(RELEASE, summary=f"anthropic item {i} distinct words {i}",
                quote=f"span {i}", source_url=f"https://x.com/a/{i}",
                lab_key="anthropic", lab_name="Anthropic", score=0.9 - i * 0.01)
        for i in range(4)
    )
    other = replace(RELEASE, summary="qwen item distinct", quote="qspan",
                    source_url="https://x.com/q/1", lab_key="qwen",
                    lab_name="Qwen", score=0.5)
    md = render(ReportBundle(context=CTX, insights=(*dupes, other)), "investment")
    assert md.count("**[release] Anthropic**") == 2  # capped at _PER_LAB_CAP
    assert "qwen item distinct" in md  # the freed slot goes to the other lab


def test_investment_lab_proxies_once_per_lab_ai_team_never():
    from dataclasses import replace

    a1 = replace(RELEASE, tickers=("NVDA", "AMZN"))
    a2 = replace(RELEASE, summary="second deepseek item, distinct summary",
                 quote="distinct verbatim span", source_url="https://x.com/d/2",
                 score=0.7, tickers=("NVDA", "AMZN"))
    b = ReportBundle(context=CTX, insights=(a1, a2))
    inv = render(b, "investment")
    assert inv.count("Lab proxies (direction unassessed): NVDA, AMZN") == 1  # deduped per lab
    ai = render(b, "ai_team")
    assert "Lab proxies" not in ai
