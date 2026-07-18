"""Web-search X-handle resolver (④) — the moves verifier's pattern, for handles.

For a top-N ranked person WITHOUT a handle, a bounded, CITED web-search loop finds
their X profile and self-confirms it's the right person (the namesake guard). Same
discipline as moves.agent: every turn goes through LLMCaller.complete_turn (budget
gate + itemized ledger), the model reads the world only via server-side web_search,
and a handle is DROPPED unless it carries an x.com/twitter.com profile URL.

Attached handles are tier='med' (model-verified) — deliberately below the 'strong'
tier of SELF-asserted handles (GitHub profile / own site), because a search match
is weaker evidence than the person linking it themselves.
"""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from typing import Any

from frontier_intel.ingestion.x.extract import extract_x_handles
from frontier_intel.llm.client import LLMCaller
from frontier_intel.llm.sanitize import sanitize_schema
from frontier_intel.registry import accumulator
from frontier_intel.registry.handle_schemas import HandleVerdict

logger = logging.getLogger(__name__)

TASK = "handle_resolve"
MAX_TURNS = 4
SUBMIT_TOOL_NAME = "submit_handle"
WEB_SEARCH_TOOL: dict[str, Any] = {
    "type": "web_search_20260209",
    "name": "web_search",
    "max_uses": 4,
}

SYSTEM_PROMPT = """\
You find the X (Twitter) handle of a named AI researcher for a technology equity \
fund. Use the web_search tool — NEVER answer from memory.

Rules:
- Find the person's X/Twitter profile and CONFIRM it is this exact person: the \
profile's name AND its bio/affiliation must match the researcher and their lab. \
Many names collide — if it might be someone else, or you're unsure, found=false.
- Call submit_handle EXACTLY ONCE:
  * found=true with handle (no '@'), the x.com/twitter.com profile_url, confidence, \
and a one-line note on what confirmed the match;
  * otherwise found=false (a perfectly good answer)."""


@dataclass
class HandleOutcome:
    person: str
    entity_id: int
    status: str  # attached | uncited | no_match | no_submit | error | budget
    handle: str | None
    profile_url: str | None
    cost_usd: float


def _submit_tool() -> dict:
    return {
        "type": "function",
        "function": {
            "name": SUBMIT_TOOL_NAME,
            "description": "Submit the handle verdict. Call EXACTLY once. found=true requires "
            "a handle AND an x.com/twitter.com profile_url.",
            "parameters": sanitize_schema(HandleVerdict.model_json_schema()),
        },
    }


def _assistant_msg(message: Any) -> dict:
    return {
        "role": "assistant",
        "content": message.content or "",
        "tool_calls": [
            {
                "id": tc.id,
                "type": "function",
                "function": {"name": tc.function.name, "arguments": tc.function.arguments},
            }
            for tc in (message.tool_calls or [])
        ],
    }


def _resolve(person: str, eid: int, sub: HandleVerdict, cost: float) -> HandleOutcome:
    """Cite-and-consistency gate: found needs an x.com profile_url whose handle
    matches the submitted handle (defends against a mismatched/hallucinated pair)."""
    if not sub.found:
        return HandleOutcome(person, eid, "no_match", None, None, cost)
    url = (sub.profile_url or "").strip()
    url_handles = extract_x_handles(url)  # parses x.com/<handle> from the URL
    submitted = (sub.handle or "").strip().lstrip("@").lower()
    if not url_handles or not submitted:
        return HandleOutcome(person, eid, "uncited", None, None, cost)
    if url_handles[0] != submitted:  # URL and handle disagree -> don't trust it
        logger.warning(
            "handle_resolve %s: handle %r != url handle %r — dropped",
            person,
            submitted,
            url_handles[0],
        )
        return HandleOutcome(person, eid, "uncited", None, None, cost)
    return HandleOutcome(person, eid, "attached", submitted, url, cost)


def _run_one(caller: LLMCaller, person: str, eid: int, model: str, max_turns: int) -> HandleOutcome:
    from frontier_intel.llm.budget import BudgetExceededError

    messages: list[dict[str, Any]] = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {
            "role": "user",
            "content": f"Find the X/Twitter handle of {person}. Search the "
            "web, confirm it's the right person, then call submit_handle.",
        },
    ]
    total = 0.0
    for _turn in range(1, max_turns + 1):
        try:
            resp, _run_id, cost = caller.complete_turn(
                task=TASK,
                subject_id=person,
                model=model,
                messages=messages,
                tools=[WEB_SEARCH_TOOL, _submit_tool()],
            )
        except BudgetExceededError:
            return HandleOutcome(person, eid, "budget", None, None, total)
        total += cost
        if resp is None:
            return HandleOutcome(person, eid, "error", None, None, total)
        message = resp.choices[0].message
        calls = message.tool_calls or []
        if not calls:
            messages.append({"role": "assistant", "content": message.content or ""})
            messages.append(
                {
                    "role": "user",
                    "content": "Call submit_handle now "
                    "(found=false if unsure). Cite the profile_url.",
                }
            )
            continue
        messages.append(_assistant_msg(message))
        for tc in calls:
            if tc.function.name == SUBMIT_TOOL_NAME:
                try:
                    sub = HandleVerdict.model_validate(json.loads(tc.function.arguments or "{}"))
                except (json.JSONDecodeError, ValueError):
                    return HandleOutcome(person, eid, "error", None, None, total)
                return _resolve(person, eid, sub, total)
            messages.append(
                {"role": "tool", "tool_call_id": tc.id, "content": "ignored; call submit_handle"}
            )
    return HandleOutcome(person, eid, "no_submit", None, None, total)


def run_handle_resolution(
    conn,
    caller: LLMCaller,
    people: list[dict],  # [{entity_id, name}], scoped to top-N missing a handle
    *,
    model: str,
    now: str,
    max_turns: int = MAX_TURNS,
    apply: bool = True,
) -> list[HandleOutcome]:
    """Resolve + (if apply) attach a model-verified X handle per person. Attached
    handles are tier='med' with the profile URL as evidence."""
    outcomes: list[HandleOutcome] = []
    for p in people:
        o = _run_one(caller, p["name"], p["entity_id"], model, max_turns)
        outcomes.append(o)
        if apply and o.status == "attached" and o.handle:
            accumulator.add_identity(
                conn,
                o.entity_id,
                namespace="x",
                value=o.handle,
                tier="med",
                evidence_url=o.profile_url,
                now=now,
            )
    if apply:
        conn.commit()
    return outcomes
