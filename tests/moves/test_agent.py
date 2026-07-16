"""moves.agent: the bounded cited loop, the cite-or-drop gate, ledger itemization.

All offline — a Scripted completion_fn stands in for litellm, exactly as the
dossier agent tests do, so nothing here touches the network or spends budget.
"""

from __future__ import annotations

from frontier_intel.llm.client import LLMCaller
from frontier_intel.moves.agent import (
    SUBMIT_TOOL_NAME,
    WEB_SEARCH_TOOL,
    run_moves_agent,
    tools,
)

from .conftest import Scripted, response, tool_call

MODEL = "anthropic/claude-opus-4-8"

CITED = {
    "person": "Chris Olah",
    "moved": True,
    "from_lab": "openai",
    "to": "Anthropic",
    "date": "2021-03",
    "source_url": "https://www.anthropic.com/company",
    "confidence": "high",
    "note": "co-founded Anthropic",
}
MOVE_NO_SOURCE = {"person": "X", "moved": True, "to": "SSI", "date": "2024-06", "source_url": None}
NO_MOVE = {"person": "Y", "moved": False}


def test_cited_move_is_recorded(conn):
    caller = LLMCaller(
        conn, Scripted([response(tool_calls=[tool_call("c1", SUBMIT_TOOL_NAME, CITED)])])
    )
    res = run_moves_agent(caller, people=["Chris Olah"], model=MODEL)
    assert [v.status for v in res.verdicts] == ["moved"]
    assert len(res.moves) == 1
    mv = res.moves[0]
    assert mv.to == "Anthropic" and mv.source_url.startswith("https://")
    assert res.cost_usd > 0


def test_move_without_source_is_dropped(conn):
    # The "never from memory" guarantee: a claimed move with no URL is refused.
    caller = LLMCaller(
        conn, Scripted([response(tool_calls=[tool_call("c1", SUBMIT_TOOL_NAME, MOVE_NO_SOURCE)])])
    )
    res = run_moves_agent(caller, people=["X"], model=MODEL)
    assert res.verdicts[0].status == "uncited"
    assert res.moves == []


def test_no_move_is_a_clean_verdict(conn):
    caller = LLMCaller(
        conn, Scripted([response(tool_calls=[tool_call("c1", SUBMIT_TOOL_NAME, NO_MOVE)])])
    )
    res = run_moves_agent(caller, people=["Y"], model=MODEL)
    assert res.verdicts[0].status == "no_move" and res.moves == []


def test_every_turn_is_an_itemized_ledger_row(conn):
    caller = LLMCaller(
        conn, Scripted([response(tool_calls=[tool_call("c1", SUBMIT_TOOL_NAME, CITED)])])
    )
    run_moves_agent(caller, people=["Chris Olah"], model=MODEL)
    rows = conn.execute(
        "SELECT status, cost_usd, subject_id FROM llm_runs WHERE task='moves' ORDER BY id"
    ).fetchall()
    assert len(rows) == 1
    assert rows[0]["status"] == "ok" and rows[0]["cost_usd"] > 0
    assert rows[0]["subject_id"] == "Chris Olah"  # spend is attributable per person


def test_text_only_turn_is_nudged_then_submits(conn):
    caller = LLMCaller(
        conn,
        Scripted(
            [
                response(content="let me search the web"),
                response(tool_calls=[tool_call("c1", SUBMIT_TOOL_NAME, NO_MOVE)]),
            ]
        ),
    )
    res = run_moves_agent(caller, people=["Y"], model=MODEL)
    assert res.verdicts[0].status == "no_move" and res.verdicts[0].turns == 2


def test_never_submitting_hits_the_turn_cap(conn):
    caller = LLMCaller(
        conn, Scripted([response(tool_calls=[tool_call("c", "web_search", {})]) for _ in range(5)])
    )
    res = run_moves_agent(caller, people=["Z"], model=MODEL, max_turns=3)
    assert res.verdicts[0].status == "no_submit" and res.verdicts[0].turns == 3


def test_tools_expose_web_search_then_submit():
    ts = tools()
    assert ts[0] is WEB_SEARCH_TOOL and ts[0]["type"].startswith("web_search")
    fn_names = [t["function"]["name"] for t in ts if t.get("type") == "function"]
    assert fn_names == [SUBMIT_TOOL_NAME]


def test_budget_ceiling_aborts_the_sweep(conn):
    from frontier_intel.llm import budget

    conn.execute(
        "INSERT INTO llm_runs (task, subject_id, model, prompt_version, status, cost_usd,"
        " created_at) VALUES ('x', 's', 'm', 'v', 'ok', ?, '2026-01-01T00:00:00Z')",
        (budget.CEILING_USD + 1.0,),
    )
    conn.commit()
    caller = LLMCaller(
        conn, Scripted([response(tool_calls=[tool_call("c1", SUBMIT_TOOL_NAME, CITED)])])
    )
    res = run_moves_agent(caller, people=["Chris Olah"], model=MODEL)
    assert res.verdicts[0].status == "budget" and res.moves == []
