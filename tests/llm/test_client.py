"""LLMCaller: two-phase ledger, error taxonomy, crash accounting.

The taxonomy tests use response SHAPES the real create() endpoint produces
(truncated JSON with stop_reason=max_tokens, empty content with refusal) —
review fix C3 established that stop_reason/usage must be read before any
validation can raise.
"""

import pytest

from frontier_intel.extraction.schemas import ClaimExtraction, ExtractedClaim
from frontier_intel.llm import budget
from frontier_intel.llm.client import LLMCaller
from frontier_intel.llm.pricing import PRICE_TABLE_VERSION

from .conftest import FakeAnthropic, FakeResponse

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
        model="claude-sonnet-5",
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
    api = FakeAnthropic(lambda **kw: FakeResponse(PARSED))
    parsed, run_id = call(LLMCaller(conn, api))
    assert parsed == PARSED
    row = ledger(conn)[0]
    assert row["status"] == "ok"
    assert row["request_id"] == "req_fake_123"
    assert row["input_tokens"] == 1000 and row["output_tokens"] == 200
    # 1000 in @ $2/M + 200 out @ $10/M = 0.002 + 0.002
    assert row["cost_usd"] == pytest.approx(0.004)
    assert row["price_table_version"] == PRICE_TABLE_VERSION
    # C2: the paid result is persisted and replayable
    assert ClaimExtraction.model_validate_json(row["output_json"]) == PARSED


def test_truncation_is_max_tokens_with_real_usage_not_schema(conn):
    """C3: a max_tokens response carries PARTIAL JSON; the ledger must record
    error_kind=max_tokens with real usage/cost — not a schema error billed at
    the estimate."""
    api = FakeAnthropic(
        lambda **kw: FakeResponse(stop_reason="max_tokens", text='{"claims": [{"cl')
    )
    parsed, _ = call(LLMCaller(conn, api))
    assert parsed is None
    row = ledger(conn)[0]
    assert row["error_kind"] == "max_tokens"
    assert row["input_tokens"] == 1000  # usage captured
    assert row["cost_usd"] == pytest.approx(0.004)  # real cost, not estimate


def test_refusal_recorded_with_usage(conn):
    api = FakeAnthropic(lambda **kw: FakeResponse(stop_reason="refusal", text=""))
    parsed, _ = call(LLMCaller(conn, api))
    assert parsed is None
    row = ledger(conn)[0]
    assert row["status"] == "error" and row["error_kind"] == "refusal"
    assert row["input_tokens"] == 1000 and row["cost_usd"] > 0


def test_invalid_json_is_schema_error_with_real_cost(conn):
    api = FakeAnthropic(lambda **kw: FakeResponse(text="not json at all"))
    parsed, _ = call(LLMCaller(conn, api))
    assert parsed is None
    row = ledger(conn)[0]
    assert row["error_kind"] == "schema"
    assert row["cost_usd"] == pytest.approx(0.004)  # usage known, cost real


def test_client_side_validation_enforces_stripped_constraints(conn):
    """transform_schema strips ge/le from the wire schema; the ORIGINAL model
    must still enforce them locally — an out-of-bounds score is a schema
    error, never a silently-accepted row."""
    from frontier_intel.extraction.schemas import InvestmentMateriality

    api = FakeAnthropic(
        lambda **kw: FakeResponse(text='{"score": 9, "verdict": "watch", "rationale": "x"}')
    )
    parsed, _ = call(LLMCaller(conn, api), schema=InvestmentMateriality)
    assert parsed is None
    assert ledger(conn)[0]["error_kind"] == "schema"


def test_crash_after_call_leaves_pending_row_counting_against_budget(conn):
    """The two-phase protocol: an unexpected exception must NOT lose spend."""

    def boom(**kw):
        raise KeyboardInterrupt  # not in the caught taxonomy — propagates

    with pytest.raises(KeyboardInterrupt):
        call(LLMCaller(conn, FakeAnthropic(boom)))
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
    api = FakeAnthropic(lambda **kw: FakeResponse(PARSED))
    with pytest.raises(budget.BudgetExceededError):
        call(LLMCaller(conn, api))
    assert api.calls == []  # no request was ever sent
    assert len(ledger(conn)) == 1  # and no new pending row


def test_request_shape_wire_schema_and_thinking_policy(conn):
    import json

    api = FakeAnthropic(lambda **kw: FakeResponse(PARSED))
    caller = LLMCaller(conn, api)
    call(caller)  # sonnet-5
    call(caller, model="claude-opus-4-8", subject_id="2401.00002")
    sonnet, opus = api.calls
    for sent in (sonnet, opus):
        assert "temperature" not in sent and "top_p" not in sent and "top_k" not in sent
        fmt = sent["output_config"]["format"]
        assert fmt["type"] == "json_schema"
        wire = json.dumps(fmt["schema"])
        # transform_schema stripped pydantic constraints from the wire
        assert '"minimum"' not in wire and '"maximum"' not in wire
        assert '"additionalProperties": false' in wire
    # thinking: explicitly disabled where omission means adaptive-on
    assert sonnet["thinking"] == {"type": "disabled"}
    assert "thinking" not in opus  # omission already means off on opus-4-8
