"""LLM call wrapper: budget gate -> two-phase ledger -> structured output.

Backed by LiteLLM (pinned; see pyproject) so the router can address any
provider with one interface — the concrete need is the cross-vendor
faithfulness judge (Gemini) alongside the Anthropic extraction models.
This is the ONLY module (with cli.py wiring) that touches an LLM SDK.

Robustness measures around the translation layer (all verified against
litellm==1.92.0 before adoption):
  * schemas are sanitized before they leave our code (llm/sanitize.py) —
    LiteLLM forwards pydantic constraint keys Anthropic rejects;
  * the response is validated CLIENT-SIDE against the original pydantic
    model, so ge/le and length bounds stripped from the wire schema are
    still enforced;
  * tests/llm/test_litellm_contract.py round-trips every task schema
    through LiteLLM's real transformation — the gate for version bumps.

Call protocol (review fixes M1/C2/C3):
  1. budget.check() — raises before any money moves;
  2. a 'pending' llm_runs row with the pre-call estimate is COMMITTED before
     the request, so a crash after the API returns never loses spend;
  3. usage and finish_reason are read BEFORE any JSON validation — a
     truncated response is a 'max_tokens' error row with real usage/cost,
     never a mislabeled 'schema' row billed at the estimate;
  4. on success the parsed output is persisted on the ledger row
     (output_json) — paid results are replayable, never lost;
  5. every ledger write is its own committed transaction.

Thinking is explicitly disabled on models where omission means adaptive-on
(sonnet-5): everything here is schema-constrained work with bounded outputs,
and thinking tokens would share max_tokens with the JSON and blow estimates.

No hand-rolled retry loop (num_retries=2 delegated to LiteLLM). No sampling
params — current models reject temperature/top_p. Live mode is an explicit
CLI choice (--live), never inferred from credential presence (review fix m4).
"""

from __future__ import annotations

import logging
import os
import sqlite3
from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any, TypeVar

import openai  # true base of litellm's raised exceptions (see call())
import pydantic
from pydantic import BaseModel

from frontier_intel.llm import budget
from frontier_intel.llm.pricing import PRICE_TABLE_VERSION, cost_usd, estimate_usd
from frontier_intel.llm.sanitize import response_format_for

logger = logging.getLogger(__name__)

T = TypeVar("T", bound=BaseModel)

CHARS_PER_TOKEN = 3.6  # conservative prompt-size estimate for the pending row
NUM_RETRIES = 0  # was 2 — POST-MORTEM 2026-07-19: a hung streaming web_search
# request was retried invisibly (tenacity) for 2+ hours; every attempt BILLED
# server-side (searches + generation) while the ledger held one $0.04 pending
# row. Measured damage: ledger $13.81 vs ~$20+ real spend (~1.45x off-ledger).
# Our call sites already treat a failed turn as a graceful 'error' row, so
# client-side auto-retry buys nothing and can multiply spend without bound.
REQUEST_TIMEOUT_S = 300  # hard per-attempt timeout: a hang dies fast and cheap

# OpenAI-style finish_reason -> our ledger error_kind. Anything not listed
# (and not "stop"/"tool_calls") is recorded verbatim for triage.
_FINISH_ERRORS = {"length": "max_tokens", "content_filter": "refusal", "refusal": "refusal"}

# Models where an omitted `thinking` param means adaptive-ON (billed as
# output, shares max_tokens with the JSON). Explicitly off for those;
# LiteLLM passes the provider-specific param through.
DISABLE_THINKING_MODELS = frozenset({"anthropic/claude-sonnet-5"})


def _now() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def _rescue_double_encoded[T: BaseModel](content: str | None, schema: type[T]) -> T | None:
    """Unwrap LiteLLM tool-path mis-encodings (both observed live on 1.92.0):

      1. string wrap: {"claims": "{\\"claims\\": [...]}"} — the whole object
         as a JSON string stuffed into one property;
      2. envelope wrap: {"parameters": {"claims": [...]}} — the tool-call
         argument envelope leaking through as a dict wrapper.

    Candidates are unwrapped at most two levels and validated against the
    SAME schema — same guarantees, one decode deeper. None if no rescue."""
    import json

    try:
        outer = json.loads(content or "")
    except json.JSONDecodeError:
        return None
    if not isinstance(outer, dict):
        return None
    candidates: list[Any] = []
    for value in outer.values():
        if isinstance(value, dict):
            candidates.append(value)
            candidates.extend(v for v in value.values() if isinstance(v, dict))
        elif isinstance(value, str) and value.lstrip().startswith("{"):
            try:
                candidates.append(json.loads(value))
            except json.JSONDecodeError:
                continue
    for cand in candidates:
        try:
            return schema.model_validate(cand)
        except pydantic.ValidationError:
            continue
    return None


def _usage_fields(resp: Any) -> dict[str, int]:
    u = getattr(resp, "usage", None)
    details = getattr(u, "prompt_tokens_details", None)
    cache_read = getattr(u, "cache_read_input_tokens", None)
    if cache_read is None:
        cache_read = getattr(details, "cached_tokens", 0) or 0
    cache_creation = getattr(u, "cache_creation_input_tokens", 0) or 0
    prompt = getattr(u, "prompt_tokens", 0) or 0
    # LiteLLM's prompt_tokens on the Anthropic path already INCLUDES the cache
    # read + creation tokens; the cost formula prices cache tokens separately,
    # so input_tokens must be the UNCACHED remainder or cache tokens get billed
    # twice (review fix C2). Store the breakdown so it sums back to prompt.
    return {
        "input_tokens": max(prompt - cache_read - cache_creation, 0),
        "output_tokens": getattr(u, "completion_tokens", 0) or 0,
        "cache_creation_input_tokens": cache_creation,
        "cache_read_input_tokens": cache_read,
    }


class LLMCaller:
    """completion_fn is injectable: live mode passes litellm.completion,
    tests pass a fake with the same signature."""

    def __init__(self, conn: sqlite3.Connection, completion_fn: Callable[..., Any]) -> None:
        self._conn = conn
        self._completion = completion_fn

    def call(
        self,
        *,
        task: str,
        subject_id: str,
        model: str,
        prompt_version: str,
        system: str,
        user_text: str,
        schema: type[T],
        max_tokens: int = 2048,
        est_output_tokens: int = 600,
    ) -> tuple[T | None, int]:
        """Returns (parsed_or_None, run_id). Failures land in the ledger, not
        as exceptions — except BudgetExceededError, which aborts the batch."""
        est_input = int((len(system) + len(user_text)) / CHARS_PER_TOKEN)
        estimate = estimate_usd(model, est_input, est_output_tokens)
        budget.check(self._conn, estimate)

        # Phase 1: pending row, own transaction (never inside a batch txn).
        cur = self._conn.execute(
            """INSERT INTO llm_runs
               (task, subject_id, model, prompt_version, status, cost_usd,
                price_table_version, created_at)
               VALUES (?, ?, ?, ?, 'pending', ?, ?, ?)""",
            (task, subject_id, model, prompt_version, estimate, PRICE_TABLE_VERSION, _now()),
        )
        run_id = cur.lastrowid
        self._conn.commit()

        # System prompt marked cacheable on Anthropic models: it is byte-
        # identical across every call of a task, so repeat calls read it at
        # 0.1x. Honest caveat (tokenomics doc): current prompts sit near or
        # below the model-specific cacheable minimums, so this is mostly
        # inert at 53-paper scale and priced-in for daily-ingest scale; the
        # ledger's cache_* fields record what actually happened.
        if model.startswith("anthropic/"):
            system_msg: Any = {
                "role": "system",
                "content": [
                    {"type": "text", "text": system, "cache_control": {"type": "ephemeral"}}
                ],
            }
        else:
            system_msg = {"role": "system", "content": system}
        kwargs: dict[str, Any] = {
            "model": model,
            "max_tokens": max_tokens,
            "messages": [system_msg, {"role": "user", "content": user_text}],
            "response_format": response_format_for(schema),
            "num_retries": NUM_RETRIES,
            "timeout": REQUEST_TIMEOUT_S,
        }
        if model in DISABLE_THINKING_MODELS:
            kwargs["thinking"] = {"type": "disabled"}

        try:
            resp = self._completion(**kwargs)
        # litellm's raised errors subclass the openai bases, NOT
        # litellm.exceptions.APIError — catching that misses every status error
        # (401/429/5xx), stranding the pending ledger row (review fix C1).
        except openai.APIConnectionError:
            self._finish(run_id, status="error", error_kind="connection")
            logger.error("%s %s: connection error", task, subject_id)
            return None, run_id
        except openai.APIStatusError as exc:
            self._finish(run_id, status="error", error_kind=f"http_{exc.status_code}")
            logger.error("%s %s: API error %s", task, subject_id, exc.status_code)
            return None, run_id
        except openai.APIError as exc:  # base catch-all (validation, etc.)
            self._finish(run_id, status="error", error_kind="api")
            logger.error("%s %s: API error %s", task, subject_id, exc)
            return None, run_id

        # Usage and finish_reason FIRST — before any validation can raise (C3).
        fields = _usage_fields(resp)
        real_cost = cost_usd(model, **fields)
        response_id = getattr(resp, "id", None)
        finish = resp.choices[0].finish_reason

        if finish in _FINISH_ERRORS:
            self._finish(
                run_id,
                status="error",
                error_kind=_FINISH_ERRORS[finish],
                cost=real_cost,
                request_id=response_id,
                **fields,
            )
            logger.error("%s %s: finish_reason=%s", task, subject_id, finish)
            return None, run_id

        content = resp.choices[0].message.content
        try:
            # Validates against the ORIGINAL model — the ge/le and length
            # bounds stripped from the wire schema are enforced right here.
            parsed = schema.model_validate_json(content or "")
        except pydantic.ValidationError:
            parsed = _rescue_double_encoded(content, schema)
            if parsed is None:
                self._finish(
                    run_id,
                    status="error",
                    error_kind="schema",
                    cost=real_cost,
                    request_id=response_id,
                    **fields,
                )
                logger.error("%s %s: schema validation failed", task, subject_id)
                return None, run_id
            logger.info("%s %s: rescued double-encoded structured output", task, subject_id)

        self._finish(
            run_id,
            status="ok",
            cost=real_cost,
            request_id=response_id,
            output_json=parsed.model_dump_json(),
            **fields,
        )
        return parsed, run_id

    def complete_turn(
        self,
        *,
        task: str,
        subject_id: str,
        model: str,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]],
        max_tokens: int = 4096,
        est_output_tokens: int = 1200,
    ) -> tuple[Any | None, int, float]:
        """One tool-enabled completion turn through the budget gate + two-phase
        ledger. Returns (response_or_None, run_id, cost_usd).

        Unlike call(), this does NO schema validation — the caller reads
        tool_calls/content from the returned response and drives its own loop.
        Each turn is its own ledger row, so a multi-turn agent's spend is fully
        itemized. Errors are recorded on the row and returned as a None
        response (never raised), except BudgetExceededError which aborts."""
        # Estimate includes the tools schema (resent every turn) and message
        # content; real cost is recorded post-call, so the gate can undershoot
        # by at most one turn's true cost before the next turn's check catches
        # it (review suggestion).
        est_chars = sum(len(str(m.get("content", ""))) for m in messages) + len(str(tools))
        est_input = int(est_chars / CHARS_PER_TOKEN)
        estimate = estimate_usd(model, est_input, est_output_tokens)
        budget.check(self._conn, estimate)

        cur = self._conn.execute(
            """INSERT INTO llm_runs
               (task, subject_id, model, prompt_version, status, cost_usd,
                price_table_version, created_at)
               VALUES (?, ?, ?, ?, 'pending', ?, ?, ?)""",
            (task, subject_id, model, "agent", estimate, PRICE_TABLE_VERSION, _now()),
        )
        run_id = cur.lastrowid
        self._conn.commit()

        kwargs: dict[str, Any] = {
            "model": model,
            "max_tokens": max_tokens,
            "messages": messages,
            "tools": tools,
            "num_retries": NUM_RETRIES,
            "timeout": REQUEST_TIMEOUT_S,
            # litellm 1.92.0 eagerly imports its proxy/MCP handler (requires
            # fastapi) whenever `tools` is set; our tools are plain function
            # tools, never MCP, so skip that path — it would only pull in an
            # unused heavy dependency (verified against main.py's escape hatch).
            "_skip_mcp_handler": True,
        }
        if model in DISABLE_THINKING_MODELS:
            kwargs["thinking"] = {"type": "disabled"}
        try:
            resp = self._completion(**kwargs)
        except openai.APIConnectionError:
            self._finish(run_id, status="error", error_kind="connection")
            logger.error("%s %s: connection error", task, subject_id)
            return None, run_id, 0.0
        except openai.APIStatusError as exc:
            self._finish(run_id, status="error", error_kind=f"http_{exc.status_code}")
            logger.error("%s %s: API error %s", task, subject_id, exc.status_code)
            return None, run_id, 0.0
        except openai.APIError as exc:
            self._finish(run_id, status="error", error_kind="api")
            logger.error("%s %s: API error %s", task, subject_id, exc)
            return None, run_id, 0.0

        fields = _usage_fields(resp)
        real_cost = cost_usd(model, **fields)
        response_id = getattr(resp, "id", None)
        finish = resp.choices[0].finish_reason
        # A truncated/refused turn yields partial tool-call JSON; record it as an
        # error row (with real usage) and return None so the loop aborts this
        # dossier rather than parsing a fragment — parity with call() (review).
        if finish in _FINISH_ERRORS:
            self._finish(
                run_id,
                status="error",
                error_kind=_FINISH_ERRORS[finish],
                cost=real_cost,
                request_id=response_id,
                **fields,
            )
            logger.error("%s %s: finish_reason=%s", task, subject_id, finish)
            return None, run_id, real_cost

        self._finish(run_id, status="ok", cost=real_cost, request_id=response_id, **fields)
        return resp, run_id, real_cost

    def _finish(
        self,
        run_id: int,
        *,
        status: str,
        error_kind: str | None = None,
        cost: float | None = None,
        request_id: str | None = None,
        output_json: str | None = None,
        input_tokens: int = 0,
        output_tokens: int = 0,
        cache_creation_input_tokens: int = 0,
        cache_read_input_tokens: int = 0,
    ) -> None:
        self._conn.execute(
            """UPDATE llm_runs SET status=?, error_kind=?, request_id=?, output_json=?,
               input_tokens=?, output_tokens=?, cache_creation_input_tokens=?,
               cache_read_input_tokens=?,
               cost_usd=COALESCE(?, cost_usd), updated_at=?
               WHERE id=?""",
            (
                status,
                error_kind,
                request_id,
                output_json,
                input_tokens,
                output_tokens,
                cache_creation_input_tokens,
                cache_read_input_tokens,
                cost,
                _now(),
                run_id,
            ),
        )
        self._conn.commit()


def make_live_caller(conn: sqlite3.Connection) -> LLMCaller:
    """Construct against real providers. Called only from the CLI under
    --live. LiteLLM resolves credentials per provider prefix
    (ANTHROPIC_API_KEY, GEMINI_API_KEY, OPENAI_API_KEY)."""
    import litellm

    # The .env stores the OpenAI key as OPEN_AI_KEY; LiteLLM/OpenAI read
    # OPENAI_API_KEY. Alias it so the scoring-validation juror works without .env edits.
    if os.environ.get("OPEN_AI_KEY") and not os.environ.get("OPENAI_API_KEY"):
        os.environ["OPENAI_API_KEY"] = os.environ["OPEN_AI_KEY"]

    return LLMCaller(conn, litellm.completion)
