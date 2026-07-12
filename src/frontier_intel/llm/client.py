"""LLM call wrapper: budget gate -> two-phase ledger -> structured output.

The ONLY module (with cli.py wiring) that touches the anthropic SDK. Every
call follows the same protocol (review fix M1):

  1. budget.check() — raises before any money moves;
  2. a 'pending' llm_runs row with the pre-call estimate is COMMITTED before
     the request, so a crash after the API returns never loses spend;
  3. the row is updated to ok/error with real usage, computed cost,
     request_id, AND the parsed output (output_json) — paid results are
     replayable, never lost (review fix C2);
  4. every ledger write is its own committed transaction.

Response handling order is load-bearing (review fix C3): we use
messages.create + output_config (NOT messages.parse) so stop_reason and
usage are inspected BEFORE any JSON validation — a truncated response is a
'max_tokens' error row with real usage/cost, not a mislabeled 'schema' row
billed at the estimate. Validation against the ORIGINAL pydantic model runs
last, client-side, enforcing the constraints transform_schema strips.

Thinking is explicitly disabled on models where omission means adaptive-on
(sonnet-5): everything here is schema-constrained work with bounded outputs,
and thinking tokens would share max_tokens with the JSON and blow estimates.

No hand-rolled retry loop: the SDK already retries 429/5xx (max_retries=2).
Live mode is an explicit choice made in the CLI (--live), never inferred
from credential presence (review fix m4).
"""

from __future__ import annotations

import logging
import sqlite3
from datetime import UTC, datetime
from typing import Any, TypeVar

import anthropic
import pydantic
from pydantic import BaseModel

from frontier_intel.llm import budget
from frontier_intel.llm.pricing import PRICE_TABLE_VERSION, cost_usd, estimate_usd

logger = logging.getLogger(__name__)

T = TypeVar("T", bound=BaseModel)

CHARS_PER_TOKEN = 3.6  # conservative prompt-size estimate for the pending row

# Models where an omitted `thinking` param means adaptive-ON (billed as
# output, shares max_tokens with the JSON). Explicitly off for those.
DISABLE_THINKING_MODELS = frozenset({"claude-sonnet-5"})


def _now() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


class LLMCaller:
    """anthropic_client is injectable: tests pass a fake with .messages.create."""

    def __init__(self, conn: sqlite3.Connection, anthropic_client: Any) -> None:
        self._conn = conn
        self._api = anthropic_client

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

        kwargs: dict[str, Any] = {
            "model": model,
            "max_tokens": max_tokens,
            "system": system,
            "messages": [{"role": "user", "content": user_text}],
            "output_config": {
                "format": {"type": "json_schema", "schema": anthropic.transform_schema(schema)}
            },
        }
        if model in DISABLE_THINKING_MODELS:
            kwargs["thinking"] = {"type": "disabled"}

        try:
            resp = self._api.messages.create(**kwargs)
        except anthropic.APIStatusError as exc:
            self._finish(run_id, status="error", error_kind=f"http_{exc.status_code}")
            logger.error("%s %s: API error %s", task, subject_id, exc.status_code)
            return None, run_id
        except anthropic.APIConnectionError:
            self._finish(run_id, status="error", error_kind="connection")
            logger.error("%s %s: connection error", task, subject_id)
            return None, run_id

        # Usage and stop_reason FIRST — before any validation can raise (C3).
        usage = getattr(resp, "usage", None)
        fields = {
            "input_tokens": getattr(usage, "input_tokens", 0) or 0,
            "output_tokens": getattr(usage, "output_tokens", 0) or 0,
            "cache_creation_input_tokens": getattr(usage, "cache_creation_input_tokens", 0) or 0,
            "cache_read_input_tokens": getattr(usage, "cache_read_input_tokens", 0) or 0,
        }
        real_cost = cost_usd(model, **fields)
        request_id = getattr(resp, "_request_id", None)

        if resp.stop_reason in ("refusal", "max_tokens"):
            kind = "refusal" if resp.stop_reason == "refusal" else "max_tokens"
            self._finish(
                run_id,
                status="error",
                error_kind=kind,
                cost=real_cost,
                request_id=request_id,
                **fields,
            )
            logger.error("%s %s: stop_reason=%s", task, subject_id, resp.stop_reason)
            return None, run_id

        text = next((b.text for b in resp.content if getattr(b, "type", "") == "text"), "")
        try:
            # Validates against the ORIGINAL model — constraints stripped from
            # the wire schema (ge/le, lengths) are enforced right here.
            parsed = schema.model_validate_json(text)
        except pydantic.ValidationError:
            self._finish(
                run_id,
                status="error",
                error_kind="schema",
                cost=real_cost,
                request_id=request_id,
                **fields,
            )
            logger.error("%s %s: schema validation failed", task, subject_id)
            return None, run_id

        self._finish(
            run_id,
            status="ok",
            cost=real_cost,
            request_id=request_id,
            output_json=parsed.model_dump_json(),
            **fields,
        )
        return parsed, run_id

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
    """Construct against the real API. Called only from the CLI under --live."""
    return LLMCaller(conn, anthropic.Anthropic())
