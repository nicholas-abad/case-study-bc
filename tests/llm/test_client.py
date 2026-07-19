"""LLMCaller: two-phase ledger, error taxonomy, crash accounting.

Taxonomy tests use the response SHAPES the real completion endpoint produces
(truncated JSON with finish_reason=length, empty content with
content_filter) — review fix C3 established that usage/finish_reason must be
read before any validation can raise.
"""

import pytest

from frontier_intel.llm import budget
from frontier_intel.llm.client import LLMCaller
from frontier_intel.llm.pricing import PRICE_TABLE_VERSION

from ._schemas import ClaimExtraction, ExtractedClaim
from .conftest import FakeCompletion, fake_response

PARSED = ClaimExtraction(
    claims=[
        ExtractedClaim(
            claim_type="result",
            claim_text="It is fast.",
            span_text="a 2.8x wall-clock speedup on A100 GPUs",
        )
    ]
)


def call(caller, **over):
    kw = dict(
        task="extract_claims",
        subject_id="2401.00001",
        model="anthropic/claude-sonnet-5",
        prompt_version="v1",
        system="sys",
        user_text="<document>text</document>",
        schema=ClaimExtraction,
    )
    kw.update(over)
    return caller.call(**kw)


def ledger(conn):
    return conn.execute("SELECT * FROM llm_runs ORDER BY id").fetchall()


def test_ok_path_records_usage_cost_and_replayable_output(conn):
    api = FakeCompletion(lambda **kw: fake_response(PARSED))
    parsed, run_id = call(LLMCaller(conn, api))
    assert parsed == PARSED
    row = ledger(conn)[0]
    assert row["status"] == "ok"
    assert row["request_id"] == "resp_fake_123"
    assert row["input_tokens"] == 1000 and row["output_tokens"] == 200
    # 1000 in @ $2/M + 200 out @ $10/M (prefix stripped for the price lookup)
    assert row["cost_usd"] == pytest.approx(0.004)
    assert row["price_table_version"] == PRICE_TABLE_VERSION
    # C2: the paid result is persisted and replayable
    assert ClaimExtraction.model_validate_json(row["output_json"]) == PARSED


def test_truncation_is_max_tokens_with_real_usage_not_schema(conn):
    """C3: a length-stopped response carries PARTIAL JSON; the ledger must
    record error_kind=max_tokens with real usage/cost — not a schema error
    billed at the estimate."""
    api = FakeCompletion(
        lambda **kw: fake_response(finish_reason="length", content='{"claims": [{"cl')
    )
    parsed, _ = call(LLMCaller(conn, api))
    assert parsed is None
    row = ledger(conn)[0]
    assert row["error_kind"] == "max_tokens"
    assert row["input_tokens"] == 1000  # usage captured
    assert row["cost_usd"] == pytest.approx(0.004)  # real cost, not estimate


def test_refusal_recorded_with_usage(conn):
    api = FakeCompletion(lambda **kw: fake_response(finish_reason="content_filter", content=""))
    parsed, _ = call(LLMCaller(conn, api))
    assert parsed is None
    row = ledger(conn)[0]
    assert row["status"] == "error" and row["error_kind"] == "refusal"
    assert row["input_tokens"] == 1000 and row["cost_usd"] > 0


def test_invalid_json_is_schema_error_with_real_cost(conn):
    api = FakeCompletion(lambda **kw: fake_response(content="not json at all"))
    parsed, _ = call(LLMCaller(conn, api))
    assert parsed is None
    row = ledger(conn)[0]
    assert row["error_kind"] == "schema"
    assert row["cost_usd"] == pytest.approx(0.004)  # usage known, cost real


def test_client_side_validation_enforces_stripped_constraints(conn):
    """ge/le are removed from the wire schema (sanitizer) but must still be
    enforced locally: an out-of-bounds response is a schema error."""
    from ._schemas import InvestmentMateriality

    bad = '{"score": 9, "verdict": "watch", "rationale": "x"}'  # score > 5
    api = FakeCompletion(lambda **kw: fake_response(content=bad))
    parsed, _ = call(LLMCaller(conn, api), schema=InvestmentMateriality)
    assert parsed is None
    assert ledger(conn)[0]["error_kind"] == "schema"


def test_crash_after_call_leaves_pending_row_counting_against_budget(conn):
    """The two-phase protocol: an unexpected exception must NOT lose spend."""

    def boom(**kw):
        raise KeyboardInterrupt  # not in the caught taxonomy — propagates

    with pytest.raises(KeyboardInterrupt):
        call(LLMCaller(conn, FakeCompletion(boom)))
    row = ledger(conn)[0]
    assert row["status"] == "pending"
    assert row["cost_usd"] > 0  # the pre-call estimate stands in
    assert budget.spent_usd(conn) > 0


def test_budget_kill_switch_fires_before_the_call(conn):
    conn.execute(
        "INSERT INTO llm_runs (task, subject_id, model, prompt_version, status,"
        " cost_usd, created_at) VALUES ('x','y','z','v1','ok',?,'t')",
        (budget.CEILING_USD,),
    )
    conn.commit()
    api = FakeCompletion(lambda **kw: fake_response(PARSED))
    with pytest.raises(budget.BudgetExceededError):
        call(LLMCaller(conn, api))
    assert api.calls == []  # no request was ever sent
    assert len(ledger(conn)) == 1  # and no new pending row


def test_request_shape_sanitized_schema_and_thinking_policy(conn):
    import json

    api = FakeCompletion(lambda **kw: fake_response(PARSED))
    caller = LLMCaller(conn, api)
    call(caller)  # anthropic/claude-sonnet-5
    call(caller, model="anthropic/claude-opus-4-8", subject_id="2401.00002")
    sonnet, opus = api.calls
    for sent in (sonnet, opus):
        assert "temperature" not in sent and "top_p" not in sent and "top_k" not in sent
        rf = sent["response_format"]
        assert rf["type"] == "json_schema"
        assert rf["json_schema"]["name"] == "ClaimExtraction"
        wire = json.dumps(rf)
        for key in ("minimum", "maximum", "minLength", "maxLength", "minItems", "maxItems"):
            assert f'"{key}"' not in wire  # the sanitizer ran
        # POST-MORTEM policy (2026-07-19): NO client auto-retry — a hung streaming
        # request was retried invisibly for hours, billing every attempt
        # server-side. A failed turn is a graceful 'error' row instead.
        assert sent["num_retries"] == 0
        assert sent["timeout"] == 300  # a hang dies fast and cheap
        assert sent["messages"][0]["role"] == "system"
    # thinking: explicitly disabled where omission means adaptive-on
    assert sonnet["thinking"] == {"type": "disabled"}
    assert "thinking" not in opus  # omission already means off on opus-4-8


def test_double_encoded_tool_output_is_rescued(conn):
    """Observed live on litellm 1.92.0: the model returns the ENTIRE valid
    object as a JSON string stuffed into one property. The rescue unwraps and
    validates against the same schema; the run books as ok with output_json."""
    import json

    inner = PARSED.model_dump_json()
    wrapped = json.dumps({"claims": inner})
    api = FakeCompletion(lambda **kw: fake_response(content=wrapped))
    parsed, _ = call(LLMCaller(conn, api))
    assert parsed == PARSED
    row = ledger(conn)[0]
    assert row["status"] == "ok"
    assert ClaimExtraction.model_validate_json(row["output_json"]) == PARSED


def test_system_prompt_cache_control_on_anthropic_only(conn):
    api = FakeCompletion(lambda **kw: fake_response(PARSED))
    caller = LLMCaller(conn, api)
    call(caller)  # anthropic/claude-sonnet-5
    call(caller, model="gemini/gemini-3.1-pro-preview", subject_id="x")
    anthropic_msg, gemini_msg = (c["messages"][0] for c in api.calls)
    assert anthropic_msg["content"][0]["cache_control"] == {"type": "ephemeral"}
    assert isinstance(gemini_msg["content"], str)  # no anthropic-only fields leak


def test_envelope_wrapped_tool_output_is_rescued(conn):
    """Second live variant: {"parameters": {...actual object...}} — the
    tool-call argument envelope leaking through as a dict wrapper."""
    import json

    wrapped = json.dumps({"parameters": json.loads(PARSED.model_dump_json())})
    api = FakeCompletion(lambda **kw: fake_response(content=wrapped))
    parsed, _ = call(LLMCaller(conn, api))
    assert parsed == PARSED
    assert ledger(conn)[0]["status"] == "ok"


def test_cache_tokens_not_double_billed(conn):
    """Review C2: LiteLLM's prompt_tokens already includes cache read+creation.
    input_tokens must be the uncached remainder, and cache tokens priced once
    (read at 0.10x), not folded into full-price input AND priced again."""
    api = FakeCompletion(lambda **kw: fake_response(PARSED, input_tokens=1000, cache_read=500))
    parsed, _ = call(LLMCaller(conn, api))
    assert parsed == PARSED
    row = ledger(conn)[0]
    # uncached input recovered; cache read stored separately
    assert row["input_tokens"] == 1000 and row["cache_read_input_tokens"] == 500
    # sonnet-5 $2/$10 per M: 1000*2 + 200*10 + 500*2*0.10 (read discount) /1e6
    assert row["cost_usd"] == pytest.approx((1000 * 2 + 200 * 10 + 500 * 2 * 0.10) / 1e6)


def test_litellm_status_error_recorded_not_crashed(conn):
    """Review C1: litellm status errors subclass the openai bases; they must be
    caught and logged (not propagated), leaving a reconciled error ledger row."""
    import litellm

    def raise_auth(**kw):
        raise litellm.exceptions.AuthenticationError(
            message="bad key", llm_provider="anthropic", model="claude-sonnet-5"
        )

    parsed, _ = call(LLMCaller(conn, FakeCompletion(raise_auth)))
    assert parsed is None  # did NOT crash out of call()
    row = ledger(conn)[0]
    assert row["status"] == "error" and row["error_kind"] == "http_401"


def test_complete_turn_records_ok_and_skips_mcp_handler(conn):
    """Tool turns must pass _skip_mcp_handler=True: litellm 1.92.0 otherwise
    eagerly imports its proxy/MCP handler (needs fastapi) whenever tools are
    set. Also confirms the turn lands as an itemized ok ledger row."""
    api = FakeCompletion(lambda **kw: fake_response(PARSED))
    resp, _, cost = LLMCaller(conn, api).complete_turn(
        task="dossier",
        subject_id="A",
        model="anthropic/claude-opus-4-8",
        messages=[{"role": "user", "content": "hi"}],
        tools=[{"type": "function", "function": {"name": "t", "parameters": {}}}],
    )
    assert resp is not None and cost > 0
    row = ledger(conn)[0]
    assert row["status"] == "ok" and row["task"] == "dossier"
    assert api.calls[0]["_skip_mcp_handler"] is True


def test_complete_turn_truncation_is_error(conn):
    api = FakeCompletion(lambda **kw: fake_response(PARSED, finish_reason="length"))
    resp, _, _ = LLMCaller(conn, api).complete_turn(
        task="dossier",
        subject_id="A",
        model="anthropic/claude-opus-4-8",
        messages=[{"role": "user", "content": "hi"}],
        tools=[],
    )
    assert resp is None
    row = ledger(conn)[0]
    assert row["status"] == "error" and row["error_kind"] == "max_tokens"
