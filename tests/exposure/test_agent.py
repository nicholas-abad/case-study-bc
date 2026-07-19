"""Exposure agent: cite-or-drop, exclusion, none-found, refutation parsing."""

from __future__ import annotations

from frontier_intel.exposure.agent import (
    MAX_CANDIDATES,
    SYSTEM_PROMPT,
    FamilyPayload,
    _parse_refutation,
    discover_exposures,
)
from frontier_intel.llm.client import LLMCaller
from frontier_intel.storage import connect

from ..moves.conftest import Scripted, response, tool_call

MODEL = "anthropic/claude-opus-4-8"
PAYLOAD = FamilyPayload(
    key="test_time_compute",
    name="Test-time compute",
    value_accrues="inference-compute",
    direction="amplifies",
    thesis="More compute per query.",
    claims=("79.8% pass@1 on AIME 2024",),
    adoption_note="usage rising",
)
EXCLUDED = frozenset({"NVDA", "CRWV"})


def _cand(ticker, cap=20.0, cap_url="https://ir.example.com/cap",
          seg_url="https://ir.example.com/10k", quotes=("segment revenue grew",)):
    return {
        "ticker": ticker, "company": f"{ticker} Inc", "exchange": "NASDAQ",
        "market_cap_usd_bn": cap, "cap_as_of": "2026-07",
        "cap_source_url": cap_url, "segment_source_url": seg_url,
        "exposed_segment": "AI cluster interconnect", "thesis": "more tokens, more links",
        "quotes": list(quotes), "source_urls": [cap_url, seg_url],
    }


def _run(conn, batch: dict):
    caller = LLMCaller(
        conn, Scripted([response(tool_calls=[tool_call("c1", "submit_candidates", batch)])])
    )
    return discover_exposures(caller, PAYLOAD, EXCLUDED, MODEL)


def test_cited_candidate_survives_uncited_dropped(tmp_path):
    conn = connect(tmp_path / "t.sqlite")
    res = _run(conn, {"candidates": [
        _cand("GOODCO"),
        _cand("BADCO", cap_url="not-a-url"),          # uncited cap -> dropped
        _cand("QUIETCO", quotes=()),                   # no quotes -> dropped
        _cand("HUGECO", cap=900.0),                    # out of band -> dropped
    ]})
    assert res.status == "ok"
    assert [c.ticker for c in res.candidates] == ["GOODCO"]
    assert res.dropped_uncited == 3


def test_excluded_ticker_rejected(tmp_path):
    conn = connect(tmp_path / "t.sqlite")
    res = _run(conn, {"candidates": [_cand("NVDA"), _cand("NEWCO")]})
    assert [c.ticker for c in res.candidates] == ["NEWCO"]
    assert res.dropped_excluded == 1


def test_none_found_is_valid_terminal(tmp_path):
    conn = connect(tmp_path / "t.sqlite")
    res = _run(conn, {"candidates": [], "none_found_reason": "no company met the cap band"})
    assert res.status == "none_found" and res.none_found_reason


def test_candidate_cap_enforced(tmp_path):
    conn = connect(tmp_path / "t.sqlite")
    res = _run(conn, {"candidates": [_cand(f"CO{i}") for i in range(8)]})
    assert len(res.candidates) == MAX_CANDIDATES  # hard bound even on a chatty model


def test_rubric_prompt_carries_the_criteria():
    # the user-editable gate: the written requirements ARE the system prompt
    for phrase in ("$2-100 billion", "NAMED revenue segment", "two independent sources",
                   "NEVER answer from memory", "excluded list"):
        assert phrase in SYSTEM_PROMPT


def test_parse_refutation_object_and_bare_array():
    obj = ('{"ticker": "RMBS", "criteria": [{"criterion": "cap_band", '
           '"verdict": "upheld", "evidence_url": "https://x.com/1", "note": "ok"}]}')
    v = _parse_refutation(f"Here you go:\n```json\n{obj}\n```", "RMBS")
    assert v and v.criteria[0].verdict == "upheld" and not v.refuted

    bare = ('[{"criterion": "segment", "verdict": "refuted", '
            '"evidence_url": "https://x.com/2", "note": "segment discontinued"}]')
    v2 = _parse_refutation(bare, "RMBS")  # review finding: bare arrays must parse
    assert v2 and v2.refuted

    assert _parse_refutation("no json here at all", "RMBS") is None

def test_grounded_discovery_parses_json_in_text(tmp_path):
    """Plan B: one Gemini-grounded turn, CandidateBatch as JSON-in-text."""
    import json as _json

    from frontier_intel.exposure.agent import discover_exposures_grounded

    conn = connect(tmp_path / "t.sqlite")
    batch = {"candidates": [_cand("NEWCO")], "none_found_reason": None}
    caller = LLMCaller(
        conn, Scripted([response(content=f"Here:\n```json\n{_json.dumps(batch)}\n```")])
    )
    res = discover_exposures_grounded(caller, PAYLOAD, EXCLUDED, "gemini/gemini-3.1-pro-preview")
    assert res.status == "ok" and res.candidates[0].ticker == "NEWCO"

    caller2 = LLMCaller(conn, Scripted([response(content="no json at all")]))
    res2 = discover_exposures_grounded(
        caller2, PAYLOAD, EXCLUDED, "gemini/gemini-3.1-pro-preview"
    )
    assert res2.status == "error"  # unparseable -> honest error, never a guess


def test_corroborate_candidate_client_side():
    """Machine-verifiable citations: page must exist, name the company, carry a quote."""
    from frontier_intel.exposure.agent import corroborate_candidate
    from frontier_intel.exposure.schemas import ExposureCandidate

    cand = ExposureCandidate(
        ticker="NEWCO", company="Newco Systems", exchange="NASDAQ",
        market_cap_usd_bn=12.0, cap_as_of="2026-07",
        cap_source_url="https://ir.newco.com/cap",
        segment_source_url="https://ir.newco.com/10k",
        exposed_segment="AI interconnect", thesis="t",
        quotes=["revenue from AI interconnect grew 40%"],
        source_urls=["https://ir.newco.com/cap"],
    )
    pages = {
        "https://ir.newco.com/cap": (
            "Newco Systems market cap ... revenue from AI interconnect grew 40% ..."
        ),
        "https://ir.newco.com/10k": "Annual report of some other business entirely.",
    }
    cor = corroborate_candidate(lambda u: pages.get(u), cand)
    assert cor["https://ir.newco.com/cap"] == {
        "fetched": True, "names_company": True, "quote_found": True}
    assert cor["https://ir.newco.com/10k"]["names_company"] is False  # cited page is off-topic
    cor2 = corroborate_candidate(lambda u: None, cand)  # unfetchable = corroborates nothing
    assert all(v == {"fetched": False, "names_company": False, "quote_found": False}
               for v in cor2.values())
