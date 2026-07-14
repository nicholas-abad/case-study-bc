"""dossier.agent: the read->submit loop, ledger itemization, and the grounding
resolution that makes model-authored quotes unreachable."""

from __future__ import annotations

import json

from frontier_intel.dossier.agent import persist_dossier, run_dossier
from frontier_intel.llm.client import LLMCaller

from .conftest import P1, RUN, Scripted, response, tool_call

MODEL = "anthropic/claude-opus-4-8"

# A well-formed submission that cites one valid claim (id 2), one bogus claim
# (99999), one valid key paper (P1), one foreign key paper (zzzz).
SUBMISSION = {
    "thesis": "Sub-quadratic models compress the inference bill.",
    "what_changed": "Selective-scan SSMs reach near-parity at lower FLOPs.",
    "key_papers": [
        {"paper_id": P1, "contribution": "Introduces selective scan."},
        {"paper_id": "zzzz", "contribution": "Not in this movement."},
    ],
    "strongest_evidence": [
        {"claim_id": 2, "significance": "Quantifies the speedup."},
        {"claim_id": 99999, "significance": "Should be dropped."},
    ],
    "investment_read": "Deflationary for peak-FLOPs training silicon.",
    "competitive_angle": "Open-weight labs lead here.",
    "risks_and_limitations": ["Quality parity not yet proven at scale."],
    "confidence": "medium",
    "open_questions": ["Does it hold at 70B+?"],
}


def _script():
    return Scripted(
        [
            response(tool_calls=[tool_call("c1", "get_movement", {})]),
            response(tool_calls=[tool_call("c2", "get_grounded_claims", {"paper_id": P1})]),
            response(tool_calls=[tool_call("c3", "submit_dossier", SUBMISSION)]),
        ]
    )


def test_loop_submits_and_grounds(ctx, conn):
    caller = LLMCaller(conn, _script())
    result = run_dossier(caller, ctx, movement_name="Efficient architectures", model=MODEL)

    assert result.status == "ok"
    assert result.turns == 3
    d = result.resolved
    # bogus claim dropped; valid claim resolved to the DB's verbatim span
    assert d.dropped_evidence == 1 and len(d.strongest_evidence) == 1
    ev = d.strongest_evidence[0]
    assert ev.claim_id == 2 and ev.paper_id == P1
    assert ev.span_text == "we observe a 2x speedup"  # from DB, not the model
    # foreign key paper dropped
    assert d.dropped_papers == 1 and [kp.paper_id for kp in d.key_papers] == [P1]


def test_every_turn_is_a_ledger_row(ctx, conn):
    caller = LLMCaller(conn, _script())
    run_dossier(caller, ctx, movement_name="Efficient architectures", model=MODEL)
    rows = conn.execute(
        "SELECT status, cost_usd FROM llm_runs WHERE task='dossier' ORDER BY id"
    ).fetchall()
    assert len(rows) == 3
    assert all(r["status"] == "ok" for r in rows)
    assert all(r["cost_usd"] > 0 for r in rows)


def test_persist_and_reload(ctx, conn):
    caller = LLMCaller(conn, _script())
    result = run_dossier(caller, ctx, movement_name="Efficient architectures", model=MODEL)
    persist_dossier(conn, ctx, result, MODEL)
    row = conn.execute(
        "SELECT content_json, turns, cost_usd FROM dossiers WHERE run_at=? AND cluster_key='A'",
        (RUN,),
    ).fetchone()
    assert row is not None and row["turns"] == 3
    reloaded = json.loads(row["content_json"])
    assert reloaded["thesis"].startswith("Sub-quadratic")


def test_no_submit_hits_turn_cap(ctx, conn):
    # Agent keeps calling a read tool and never submits.
    forever = Scripted(
        [response(tool_calls=[tool_call("c", "get_movement", {})]) for _ in range(5)]
    )
    caller = LLMCaller(conn, forever)
    result = run_dossier(
        caller, ctx, movement_name="Efficient architectures", model=MODEL, max_turns=3
    )
    assert result.status == "no_submit" and result.turns == 3


def test_bad_tool_call_is_handled_not_crashed(ctx, conn):
    # Model calls a read tool with a missing required arg, then submits.
    # The bad call must come back as a tool error, not abort the run (review C1).
    caller = LLMCaller(
        conn,
        Scripted(
            [
                response(
                    tool_calls=[tool_call("c1", "get_grounded_claims", {})]
                ),  # missing paper_id
                response(tool_calls=[tool_call("c2", "submit_dossier", SUBMISSION)]),
            ]
        ),
    )
    result = run_dossier(caller, ctx, movement_name="Efficient architectures", model=MODEL)
    assert result.status == "ok" and result.turns == 2


def test_truncated_turn_aborts_as_error(ctx, conn):
    # finish_reason=length -> complete_turn returns None -> loop aborts (review C2).
    trunc = response(tool_calls=[tool_call("c1", "get_movement", {})])
    trunc.choices[0].finish_reason = "length"
    caller = LLMCaller(conn, Scripted([trunc]))
    result = run_dossier(caller, ctx, movement_name="Efficient architectures", model=MODEL)
    assert result.status == "error"
    row = conn.execute(
        "SELECT status, error_kind FROM llm_runs WHERE task='dossier' ORDER BY id DESC LIMIT 1"
    ).fetchone()
    assert row["status"] == "error" and row["error_kind"] == "max_tokens"


def test_text_only_turn_is_nudged(ctx, conn):
    # First a bare text turn (no tool call), then a proper submit.
    caller = LLMCaller(
        conn,
        Scripted(
            [
                response(content="Let me think..."),
                response(tool_calls=[tool_call("c1", "submit_dossier", SUBMISSION)]),
            ]
        ),
    )
    result = run_dossier(caller, ctx, movement_name="Efficient architectures", model=MODEL)
    assert result.status == "ok" and result.turns == 2
