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


# --- VERIFICATION mode (the move_leads queue) --------------------------------

from frontier_intel.moves.agent import (  # noqa: E402
    SUBMIT_VERDICT_TOOL_NAME,
    run_lead_verification,
    verify_tools,
)
from frontier_intel.registry.leads import load_leads, record_lead  # noqa: E402

NOW = "2026-07-17T00:00:00Z"


def _page_with(*names):
    """Fake corroboration fetcher: the cited page exists and mentions the names."""
    text = "A news article. " + " ".join(names) + " has joined the organization."
    return lambda url: text


def _verdict_response(verdict, url=None, date=None):
    return response(
        tool_calls=[
            tool_call(
                "v1",
                SUBMIT_VERDICT_TOOL_NAME,
                {"verdict": verdict, "source_url": url, "date": date},
            )
        ]
    )


def test_verify_confirmed_flips_status_and_attaches_evidence(conn):
    record_lead(conn, source="conference", person="Baptiste Roziere", to_org="mistral", now=NOW)
    caller = LLMCaller(
        conn,
        Scripted([_verdict_response("confirmed", "https://mistral.ai/team", "2023-05")]),
    )
    outcomes = run_lead_verification(
        conn, caller, model=MODEL, fetch_page=_page_with("Baptiste Roziere")
    )
    assert [o.verdict for o in outcomes] == ["confirmed"]
    lead = load_leads(conn)[0]
    assert lead["status"] == "confirmed"
    assert lead["evidence_url"] == "https://mistral.ai/team"
    assert lead["when_hint"] == "2023-05"


def test_verify_refuted_becomes_rejected(conn):
    record_lead(conn, source="conference", person="Hao Zhou", to_org="qwen", now=NOW)
    caller = LLMCaller(
        conn, Scripted([_verdict_response("refuted", "https://example.org/namesake")])
    )
    run_lead_verification(conn, caller, model=MODEL, fetch_page=_page_with("Hao Zhou"))
    assert load_leads(conn)[0]["status"] == "rejected"


def test_verify_uncited_verdict_downgrades_to_unsupported(conn):
    # cite-or-drop for VERDICTS: an uncited confirm must not flip anything
    record_lead(conn, source="podcast", person="A B", to_org="X Corp", now=NOW)
    caller = LLMCaller(conn, Scripted([_verdict_response("confirmed", url=None)]))
    outcomes = run_lead_verification(conn, caller, model=MODEL)
    assert outcomes[0].verdict == "unsupported"
    assert load_leads(conn)[0]["status"] == "unverified"  # stays in the queue


def test_verify_budget_stop_preserves_prefix(conn):
    from frontier_intel.llm import budget

    record_lead(conn, source="conference", person="P One", to_org="anthropic", now=NOW)
    record_lead(conn, source="conference", person="P Two", to_org="openai", now=NOW)

    class BudgetAfterFirst(Scripted):
        """Inflate spend DURING the first call — the gate runs BEFORE each call,
        so the first lead completes and the second lead's gate then raises."""

        def __init__(self, responses):
            super().__init__(responses)
            self.n = 0

        def __call__(self, **kwargs):
            self.n += 1
            if self.n == 1:
                conn.execute(
                    "INSERT INTO llm_runs (task, subject_id, model, prompt_version, status,"
                    " cost_usd, created_at) VALUES ('x','s','m','v','ok',?,?)",
                    (budget.CEILING_USD + 1, NOW),
                )
                conn.commit()
            return super().__call__(**kwargs)

    caller = LLMCaller(
        conn,
        BudgetAfterFirst(
            [
                _verdict_response("confirmed", "https://a.example/proof"),
                _verdict_response("confirmed", "https://b.example/proof"),
            ]
        ),
    )
    outcomes = run_lead_verification(
        conn, caller, model=MODEL, fetch_page=_page_with("P One", "P Two")
    )
    # queue is newest-first (id DESC): P Two is processed first and PERSISTS;
    # P One's gate then raises and the run stops — the paid prefix survives
    statuses = {r["person"]: r["status"] for r in load_leads(conn)}
    assert statuses["p two"] == "confirmed"
    assert statuses["p one"] == "unverified"
    assert outcomes[-1].verdict == "budget"


def test_discover_mode_stages_confirmed_lead(conn):
    caller = LLMCaller(
        conn, Scripted([response(tool_calls=[tool_call("c1", SUBMIT_TOOL_NAME, CITED)])])
    )
    run_moves_agent(
        caller,
        people=["Chris Olah"],
        model=MODEL,
        conn=conn,
        fetch_page=_page_with("Chris Olah"),
    )
    leads = load_leads(conn)
    assert len(leads) == 1
    assert leads[0]["source"] == "agent" and leads[0]["status"] == "confirmed"
    assert leads[0]["evidence_url"] == "https://www.anthropic.com/company"


def test_verify_tools_expose_web_search_then_verdict():
    ts = verify_tools()
    assert ts[0]["type"].startswith("web_search")
    assert [t["function"]["name"] for t in ts if t.get("type") == "function"] == [
        SUBMIT_VERDICT_TOOL_NAME
    ]


def test_verify_nudge_then_submit_and_no_submit_cap(conn):
    record_lead(conn, source="conference", person="N One", to_org="openai", now=NOW)
    # nudge path: bare text turn, then a proper verdict
    caller = LLMCaller(
        conn,
        Scripted([response(content="searching..."), _verdict_response("unsupported")]),
    )
    outcomes = run_lead_verification(conn, caller, model=MODEL)
    assert outcomes[0].verdict == "unsupported" and outcomes[0].turns == 2
    # no_submit at the cap: never calls the verdict tool
    caller2 = LLMCaller(
        conn, Scripted([response(tool_calls=[tool_call("c", "web_search", {})]) for _ in range(5)])
    )
    outcomes2 = run_lead_verification(conn, caller2, model=MODEL, max_turns=3)
    assert outcomes2[0].verdict == "no_submit"
    assert load_leads(conn)[0]["status"] == "unverified"  # untouched


def test_verify_corroboration_failure_downgrades(conn):
    # the model cites a URL, but the page doesn't fetch / doesn't mention the
    # person -> the verdict must NOT flip status (cite-AND-corroborate)
    record_lead(conn, source="podcast", person="Fake Cite", to_org="X Corp", now=NOW)
    caller = LLMCaller(
        conn, Scripted([_verdict_response("confirmed", "https://invented.example/page")])
    )
    outcomes = run_lead_verification(
        conn,
        caller,
        model=MODEL,
        fetch_page=lambda url: None,  # page doesn't fetch
    )
    assert outcomes[0].verdict == "unsupported"
    assert load_leads(conn)[0]["status"] == "unverified"


def test_refuted_attaches_contradicting_evidence(conn):
    record_lead(conn, source="conference", person="Hao Zhou", to_org="qwen", now=NOW)
    caller = LLMCaller(
        conn, Scripted([_verdict_response("refuted", "https://example.org/actually-damo")])
    )
    run_lead_verification(conn, caller, model=MODEL, fetch_page=_page_with("Hao Zhou"))
    lead = load_leads(conn)[0]
    assert lead["status"] == "rejected"
    assert lead["evidence_url"] == "https://example.org/actually-damo"  # evidence-AGAINST


def test_discovery_rerun_is_idempotent_and_never_resurrects(conn):
    from frontier_intel.registry.leads import set_status

    fetch = _page_with("Chris Olah")
    mk = lambda: LLMCaller(  # noqa: E731
        conn, Scripted([response(tool_calls=[tool_call("c1", SUBMIT_TOOL_NAME, CITED)])])
    )
    run_moves_agent(mk(), people=["Chris Olah"], model=MODEL, conn=conn, fetch_page=fetch)
    assert load_leads(conn)[0]["status"] == "confirmed"
    # re-run: no duplicate row
    run_moves_agent(mk(), people=["Chris Olah"], model=MODEL, conn=conn, fetch_page=fetch)
    assert len(load_leads(conn)) == 1
    # a human rejects it; a further discovery re-run must NOT resurrect it
    set_status(conn, load_leads(conn)[0]["id"], "rejected")
    run_moves_agent(mk(), people=["Chris Olah"], model=MODEL, conn=conn, fetch_page=fetch)
    assert load_leads(conn)[0]["status"] == "rejected"


def test_confirmed_moves_adapter_bridges_to_merge_moves(conn):
    from frontier_intel.registry.leads import confirmed_moves, set_status
    from frontier_intel.registry.moves import merge_moves

    record_lead(
        conn,
        source="agent",
        person="Chris Olah",
        to_org="Anthropic",
        when_hint="2021-03",
        now=NOW,
    )
    set_status(conn, load_leads(conn)[0]["id"], "confirmed")
    record_lead(conn, source="podcast", person="Someone Else", to_org="Y", now=NOW)  # unverified

    moves = confirmed_moves(conn)
    assert len(moves) == 1  # ONLY confirmed leads cross the line
    assert moves[0].person == "chris olah" and moves[0].detected_at == "2021-03"
    merged = merge_moves(moves, moves)  # composes with the pure merge
    assert len(merged) == 1


def test_corroboration_folds_accents_like_the_live_roziere_case(conn):
    # live failure: the article says "Rozière", the lead says "roziere" — the
    # naive flatten turned 'è' into a space and the true confirmation was
    # downgraded. Accent folding must make them meet.
    record_lead(conn, source="conference", person="Baptiste Roziere", to_org="mistral", now=NOW)
    caller = LLMCaller(
        conn, Scripted([_verdict_response("confirmed", "https://news.example/mistral", "2023-05")])
    )
    accented_page = lambda url: "Mistral AI was co-founded by Baptiste Rozière in 2023."  # noqa: E731
    outcomes = run_lead_verification(conn, caller, model=MODEL, fetch_page=accented_page)
    assert outcomes[0].verdict == "confirmed"
    assert load_leads(conn)[0]["status"] == "confirmed"


# --- Gemini arm + models config -----------------------------------------------


def test_models_config_routes_and_candidates(tmp_path):
    from frontier_intel.llm.models_config import task_candidates, task_model

    cfg = tmp_path / "models.yaml"
    cfg.write_text(
        "moves_verify:\n  default: anthropic/claude-opus-4-8\n"
        "  candidates:\n    - anthropic/claude-opus-4-8\n    - gemini/gemini-3.1-pro-preview\n"
    )
    assert task_model("moves_verify", path=cfg) == "anthropic/claude-opus-4-8"
    assert task_candidates("moves_verify", path=cfg) == [
        "anthropic/claude-opus-4-8",
        "gemini/gemini-3.1-pro-preview",
    ]
    # unknown task -> safe defaults, never a crash
    assert task_model("nope", path=cfg) == "anthropic/claude-opus-4-8"


def test_parse_verdict_text_shapes():
    from frontier_intel.moves.agent import _parse_verdict_text

    fenced = 'Here you go:\n```json\n{"verdict": "confirmed", "source_url": "https://x.y"}\n```'
    bare = '{"verdict": "unsupported", "source_url": null}'
    prose_wrapped = (
        'Based on search: {"verdict": "refuted", "source_url": "https://a.b"} hope that helps'
    )
    assert _parse_verdict_text(fenced).verdict == "confirmed"
    assert _parse_verdict_text(bare).verdict == "unsupported"
    assert _parse_verdict_text(prose_wrapped).verdict == "refuted"
    assert _parse_verdict_text("no json here") is None
    assert _parse_verdict_text(None) is None


def test_gemini_arm_confirms_via_grounded_json(conn):
    record_lead(conn, source="conference", person="Baptiste Roziere", to_org="mistral", now=NOW)
    gemini_reply = response(
        content='{"verdict": "confirmed", "source_url": "https://mistral.ai/team",'
        ' "date": "2024-08"}'
    )
    caller = LLMCaller(conn, Scripted([gemini_reply]))
    outcomes = run_lead_verification(
        conn,
        caller,
        model="gemini/gemini-3.1-pro-preview",
        fetch_page=_page_with("Baptiste Roziere"),
    )
    assert outcomes[0].verdict == "confirmed" and outcomes[0].date == "2024-08"
    assert load_leads(conn)[0]["status"] == "confirmed"
    # the gemini arm sent googleSearch grounding, not the anthropic tool
    sent_tools = caller._completion.calls[0]["tools"]
    assert sent_tools == [{"googleSearch": {}}]


def test_gemini_uncited_confirm_downgrades(conn):
    record_lead(conn, source="podcast", person="A B", to_org="X", now=NOW)
    caller = LLMCaller(conn, Scripted([response(content='{"verdict": "confirmed"}')]))
    outcomes = run_lead_verification(conn, caller, model="gemini/gemini-3.1-pro-preview")
    assert outcomes[0].verdict == "unsupported"
    assert load_leads(conn)[0]["status"] == "unverified"


def test_apply_false_never_flips_status(conn):
    record_lead(conn, source="conference", person="Cara Move", to_org="openai", now=NOW)
    caller = LLMCaller(
        conn, Scripted([_verdict_response("confirmed", "https://real.example/story")])
    )
    outcomes = run_lead_verification(
        conn, caller, model=MODEL, apply=False, fetch_page=_page_with("Cara Move")
    )
    assert outcomes[0].verdict == "confirmed"  # the verdict is collected...
    assert load_leads(conn)[0]["status"] == "unverified"  # ...but nothing flipped
