"""The moves agent: a bounded, CITED web-search loop — one verdict per person.

Why this lane exists: the free move signal (``registry.moves`` over OpenAlex
affiliation histories) structurally cannot see founder-exits to non-indexed
companies (SSI, Thinking Machines, Core Automation) or moves into labs OpenAlex
doesn't index (Anthropic). Those are exactly the highest-value, most actionable
moves. This agent fills that gap with a small LLM spend.

Discipline (mirrors ``dossier.agent``):
  * every turn goes through ``LLMCaller.complete_turn`` — budget gate + itemized
    ledger row, so the spend of an N-person sweep is fully attributable;
  * the model reads the world only through the server-side ``web_search`` tool;
  * a claimed move is DROPPED unless it carries an http(s) ``source_url`` — the
    "never from memory" guarantee lives in ``_resolve``, not in trust;
  * ``moved=false`` is a valid terminal answer, so the loop is bounded and cheap.

Live liveness is a caller concern (``make_live_caller`` + ``--live``), never
inferred here; tests inject a scripted completion_fn exactly as the dossier
tests do.
"""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from typing import Any

from frontier_intel.llm.client import LLMCaller
from frontier_intel.llm.sanitize import sanitize_schema
from frontier_intel.moves.schemas import AgentMove

logger = logging.getLogger(__name__)

PROMPT_VERSION = "v1"
TASK = "moves"
MAX_TURNS = 4
SUBMIT_TOOL_NAME = "submit_move"

# Anthropic server-side web search. The type string tracks the current models
# (Opus 4.8); it is passed straight through complete_turn -> litellm, and the
# search executes on Anthropic's side (no client handler). If a litellm/provider
# build rejects the tool, that surfaces on the FIRST live turn as an API error
# row — the spike gate — and the pure loop + tests below never depend on it.
WEB_SEARCH_TOOL: dict[str, Any] = {
    "type": "web_search_20260209",
    "name": "web_search",
    "max_uses": 4,
}

SYSTEM_PROMPT = """\
You track the career moves of researchers at frontier AI labs for a technology \
equity fund. For ONE named person, determine whether they have RECENTLY (roughly \
the last ~18 months) changed labs or founded/joined a company.

Rules:
- Use the web_search tool to check. NEVER answer from memory or prior knowledge.
- A move counts only if you can cite a specific source URL (news story, the \
person's own post, a company/lab announcement). No source -> moved=false.
- When done, call submit_move EXACTLY ONCE:
  * if you found a sourced move: moved=true with from_lab (if known), to, an \
approximate ISO date (e.g. 2025-07), source_url, confidence, and a one-line note;
  * otherwise: moved=false (this is a perfectly good answer — most people have \
not moved recently).
- Do not keep searching once you can answer. Do not name tickers."""


@dataclass(frozen=True)
class CitedMove:
    """A move that survived resolution: it has a destination and an http source."""

    person: str
    from_lab: str | None
    to: str
    date: str | None
    source_url: str
    confidence: str
    note: str | None


@dataclass
class PersonVerdict:
    person: str
    # moved | no_move | uncited | no_submit | error | budget
    status: str
    move: CitedMove | None
    turns: int
    cost_usd: float


@dataclass
class MovesAgentResult:
    verdicts: list[PersonVerdict]

    @property
    def moves(self) -> list[CitedMove]:
        return [v.move for v in self.verdicts if v.move is not None]

    @property
    def cost_usd(self) -> float:
        return sum(v.cost_usd for v in self.verdicts)


def _submit_tool_spec() -> dict:
    return {
        "type": "function",
        "function": {
            "name": SUBMIT_TOOL_NAME,
            "description": "Submit the move verdict for this person. Call EXACTLY once. "
            "moved=true requires a destination and a source_url; else moved=false.",
            "parameters": sanitize_schema(AgentMove.model_json_schema()),
        },
    }


def tools() -> list[dict]:
    """Server-side web_search + the terminal submit tool. web_search runs on
    Anthropic's side, so the only client-executed call is submit_move."""
    return [WEB_SEARCH_TOOL, _submit_tool_spec()]


def _assistant_msg(message: Any) -> dict:
    """Rebuild the assistant turn (with tool_calls) for the next request."""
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


def _resolve(person: str, sub: AgentMove, turn: int, cost: float) -> PersonVerdict:
    """The cite-or-drop gate: a claimed move survives only with a destination and
    an http(s) source. Everything else is a clean non-move verdict."""
    if not sub.moved:
        return PersonVerdict(person, "no_move", None, turn, cost)
    url = (sub.source_url or "").strip()
    if not url.lower().startswith(("http://", "https://")) or not (sub.to or "").strip():
        # Model asserted a move but couldn't cite it (or named no destination) —
        # exactly the memory-guess this lane must refuse.
        logger.info("moves %s: uncited move claim dropped", person)
        return PersonVerdict(person, "uncited", None, turn, cost)
    return PersonVerdict(
        person,
        "moved",
        CitedMove(person, sub.from_lab, sub.to.strip(), sub.date, url, sub.confidence, sub.note),
        turn,
        cost,
    )


def _run_one(caller: LLMCaller, person: str, model: str, max_turns: int) -> PersonVerdict:
    from frontier_intel.llm.budget import BudgetExceededError

    messages: list[dict[str, Any]] = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {
            "role": "user",
            "content": f"Has {person} recently changed labs or founded/joined a company? "
            "Search the web, then call submit_move.",
        },
    ]
    total = 0.0
    for turn in range(1, max_turns + 1):
        try:
            resp, _run_id, cost = caller.complete_turn(
                task=TASK, subject_id=person, model=model, messages=messages, tools=tools()
            )
        except BudgetExceededError:
            logger.error("moves %s: budget ceiling hit at turn %d", person, turn)
            return PersonVerdict(person, "budget", None, turn - 1, total)
        total += cost
        if resp is None:  # error/truncation already recorded on the ledger row
            return PersonVerdict(person, "error", None, turn, total)

        message = resp.choices[0].message
        tool_calls = message.tool_calls or []
        if not tool_calls:
            # Bare text turn: nudge once toward a decision, then give up.
            messages.append({"role": "assistant", "content": message.content or ""})
            messages.append(
                {
                    "role": "user",
                    "content": "Call submit_move with your finding (moved=false if none). "
                    "Cite a source_url for any move.",
                }
            )
            continue

        messages.append(_assistant_msg(message))
        for tc in tool_calls:
            if tc.function.name == SUBMIT_TOOL_NAME:
                try:
                    sub = AgentMove.model_validate(json.loads(tc.function.arguments or "{}"))
                except Exception as exc:  # malformed submission — record and stop
                    logger.error("moves %s: invalid submission: %s", person, exc)
                    return PersonVerdict(person, "error", None, turn, total)
                return _resolve(person, sub, turn, total)
            # web_search is server-side and should never surface as a client call;
            # if some other/unknown tool call appears, hand back an error result
            # and let the bounded loop continue rather than crash the sweep.
            messages.append(
                {
                    "role": "tool",
                    "tool_call_id": tc.id,
                    "content": json.dumps({"error": f"unknown tool {tc.function.name}"}),
                }
            )

    logger.warning("moves %s: hit turn cap without submitting", person)
    return PersonVerdict(person, "no_submit", None, max_turns, total)


def run_moves_agent(
    caller: LLMCaller,
    *,
    people: list[str],
    model: str,
    max_turns: int = MAX_TURNS,
) -> MovesAgentResult:
    """Run the bounded cited loop once per person. Sequential (the budget gate is
    not concurrency-safe) and ordered, so a mid-sweep budget stop leaves a clean
    prefix of verdicts."""
    verdicts = [_run_one(caller, p, model, max_turns) for p in people]
    return MovesAgentResult(verdicts)
