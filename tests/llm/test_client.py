"""LLMCaller: two-phase ledger, error taxonomy, crash accounting."""

import pytest

from frontier_intel.extraction.schemas import ClaimExtraction, ExtractedClaim
from frontier_intel.llm import budget
from frontier_intel.llm.client import LLMCaller
from frontier_intel.llm.pricing import PRICE_TABLE_VERSION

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


def test_ok_path_records_real_usage_and_cost(conn):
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


def test_refusal_and_truncation_become_error_rows_with_cost(conn):
    api = FakeCompletion(lambda **kw: fake_response(None, finish_reason="content_filter"))
    parsed, _ = call(LLMCaller(conn, api))
    assert parsed is None
    api2 = FakeCompletion(lambda **kw: fake_response(None, finish_reason="length"))
    parsed2, _ = call(LLMCaller(conn, api2))
    assert parsed2 is None
    rows = ledger(conn)
    assert [r["error_kind"] for r in rows] == ["refusal", "max_tokens"]
    assert all(r["status"] == "error" and r["cost_usd"] > 0 for r in rows)


def test_invalid_json_content_is_a_schema_error_with_cost(conn):
    api = FakeCompletion(lambda **kw: fake_response(None, content="not json at all"))
    parsed, _ = call(LLMCaller(conn, api))
    assert parsed is None
    row = ledger(conn)[0]
    assert row["error_kind"] == "schema" and row["cost_usd"] > 0


def test_client_side_validation_enforces_stripped_constraints(conn):
    """ge/le are removed from the wire schema (sanitizer) but must still be
    enforced locally: an out-of-bounds response is a schema error."""
    from frontier_intel.extraction.schemas import InvestmentMateriality

    bad = '{"score": 9, "verdict": "watch", "rationale": "x"}'  # score > 5
    api = FakeCompletion(lambda **kw: fake_response(None, content=bad))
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


def test_request_shape_sanitized_and_param_free(conn):
    api = FakeCompletion(lambda **kw: fake_response(PARSED))
    call(LLMCaller(conn, api))
    sent = api.calls[0]
    assert "temperature" not in sent and "top_p" not in sent and "top_k" not in sent
    rf = sent["response_format"]
    assert rf["type"] == "json_schema"
    assert rf["json_schema"]["name"] == "ClaimExtraction"
    # the sanitizer ran: no constraint keys anywhere in the wire schema
    import json

    wire = json.dumps(rf)
    for key in ("minimum", "maximum", "minLength", "maxLength", "minItems", "maxItems"):
        assert f'"{key}"' not in wire
    assert sent["num_retries"] == 2
    assert sent["messages"][0]["role"] == "system"
