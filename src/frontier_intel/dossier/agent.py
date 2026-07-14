"""The dossier agent loop: a bounded read->submit cycle over the DB tools.

Every turn goes through LLMCaller.complete_turn (budget gate + itemized
ledger row). The loop appends the model's tool calls and our tool results
until the model calls the terminal submit_dossier tool, then resolves the
submission against the DB: evidence cited by claim_id is replaced with the
DB's verbatim span (invalid ids dropped), and key papers must belong to the
movement (others dropped). The model selects rows; it never authors a fact.
"""

from __future__ import annotations

import json
import logging
import sqlite3
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from frontier_intel.dossier.schemas import (
    Dossier,
    KeyPaper,
    ResolvedDossier,
    ResolvedEvidence,
)
from frontier_intel.dossier.tools import (
    HANDLERS,
    SUBMIT_TOOL_NAME,
    ToolContext,
    all_tool_specs,
)
from frontier_intel.llm.client import LLMCaller

logger = logging.getLogger(__name__)

PROMPT_VERSION = "v1"
MAX_TURNS = 12
TASK = "dossier"

SYSTEM_PROMPT = """\
You are a research analyst at a technology-focused equity fund. You write a tight, \
decision-useful DOSSIER on one surging AI research movement, for two readers: the \
investment team (what it means for positions) and the AI team (what to adopt/investigate).

You have read-only tools over an internal database of span-grounded claims. Rules:
- Gather facts with the tools before writing. Start with get_movement, then read the \
grounded claims of the movement's key papers.
- Cite EVERY piece of evidence by its claim_id (from get_grounded_claims). Do not \
paraphrase or invent quotes — the verbatim span is filled from the database.
- key_papers must be papers that belong to THIS movement.
- Draw risks_and_limitations from the papers' own stated limitations where you can.
- Do NOT name tickers. Describe which value-chain layer benefits or suffers and the \
direction; the system maps layers to tickers deterministically.
- Be honest about confidence; prefer "medium"/"low" when evidence is thin or historical.
- When done, call submit_dossier EXACTLY ONCE. Do not keep exploring after you can \
write a grounded dossier."""


@dataclass
class DossierResult:
    status: str  # ok | no_submit | error | budget
    resolved: ResolvedDossier | None
    terminal_run_id: int | None
    turns: int
    cost_usd: float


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


def _resolve(
    conn: sqlite3.Connection, ctx: ToolContext, movement_name: str, dossier: Dossier
) -> ResolvedDossier:
    """Ground the submission against the DB: claim_ids -> verbatim spans (drop
    invalid), key papers -> movement membership (drop foreign ones)."""
    member_ids = {
        r[0]
        for r in conn.execute(
            "SELECT paper_id FROM burst_clusters WHERE run_at=? AND cluster_key=?",
            (ctx.run_at, ctx.target_cluster_key),
        ).fetchall()
    }

    resolved_ev: list[ResolvedEvidence] = []
    dropped_ev = 0
    for ev in dossier.strongest_evidence:
        row = conn.execute(
            """SELECT paper_id, claim_type, claim_text, span_text FROM claims
               WHERE id=? AND grounded=1""",
            (ev.claim_id,),
        ).fetchone()
        if row is None or row[0] not in member_ids:
            dropped_ev += 1
            continue
        resolved_ev.append(
            ResolvedEvidence(
                claim_id=ev.claim_id,
                paper_id=row[0],
                claim_type=row[1],
                claim_text=row[2],
                span_text=row[3],
                significance=ev.significance,
            )
        )

    kept_papers: list[KeyPaper] = []
    dropped_papers = 0
    for kp in dossier.key_papers:
        if kp.paper_id in member_ids:
            kept_papers.append(kp)
        else:
            dropped_papers += 1

    return ResolvedDossier(
        cluster_key=ctx.target_cluster_key,
        movement_name=movement_name,
        thesis=dossier.thesis,
        what_changed=dossier.what_changed,
        key_papers=kept_papers,
        strongest_evidence=resolved_ev,
        investment_read=dossier.investment_read,
        competitive_angle=dossier.competitive_angle,
        risks_and_limitations=dossier.risks_and_limitations,
        confidence=dossier.confidence,
        open_questions=dossier.open_questions,
        dropped_evidence=dropped_ev,
        dropped_papers=dropped_papers,
    )


def run_dossier(
    caller: LLMCaller,
    ctx: ToolContext,
    *,
    movement_name: str,
    model: str,
    max_turns: int = MAX_TURNS,
) -> DossierResult:
    """Drive the read->submit loop for one movement."""
    from frontier_intel.llm.budget import BudgetExceededError

    tools = all_tool_specs(Dossier)
    messages: list[dict[str, Any]] = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {
            "role": "user",
            "content": f"Build a dossier for the movement '{movement_name}' "
            f"(cluster_key '{ctx.target_cluster_key}'). Begin by calling get_movement.",
        },
    ]
    total_cost = 0.0
    for turn in range(1, max_turns + 1):
        try:
            resp, run_id, cost = caller.complete_turn(
                task=TASK,
                subject_id=ctx.target_cluster_key,
                model=model,
                messages=messages,
                tools=tools,
            )
        except BudgetExceededError:
            logger.error("dossier %s: budget ceiling hit at turn %d", ctx.target_cluster_key, turn)
            return DossierResult("budget", None, None, turn - 1, total_cost)
        total_cost += cost
        if resp is None:  # error already recorded on the ledger row
            return DossierResult("error", None, run_id, turn, total_cost)

        message = resp.choices[0].message
        tool_calls = message.tool_calls or []
        if not tool_calls:
            # No tool call and no submission: nudge once, then give up.
            messages.append({"role": "assistant", "content": message.content or ""})
            messages.append(
                {
                    "role": "user",
                    "content": "Call a tool to gather more evidence, or call "
                    "submit_dossier if you have enough.",
                }
            )
            continue

        messages.append(_assistant_msg(message))
        for tc in tool_calls:
            name = tc.function.name
            try:
                args = json.loads(tc.function.arguments or "{}")
            except json.JSONDecodeError:
                args = {}
            if name == SUBMIT_TOOL_NAME:
                try:
                    dossier = Dossier.model_validate(args)
                except Exception as exc:  # malformed submission — record and stop
                    logger.error("dossier %s: invalid submission: %s", ctx.target_cluster_key, exc)
                    return DossierResult("error", None, run_id, turn, total_cost)
                resolved = _resolve(ctx.conn, ctx, movement_name, dossier)
                logger.info(
                    "dossier %s: submitted in %d turns, $%.3f (dropped %d evidence, %d papers)",
                    ctx.target_cluster_key,
                    turn,
                    total_cost,
                    resolved.dropped_evidence,
                    resolved.dropped_papers,
                )
                return DossierResult("ok", resolved, run_id, turn, total_cost)
            handler = HANDLERS.get(name)
            if handler is None:
                result = json.dumps({"error": f"unknown tool {name}"})
            else:
                # A bad tool call (missing/extra kwarg, truncated args) must not
                # abort the whole batch — hand the error back as a tool result so
                # the model can recover and the loop stays bounded (review C1).
                try:
                    result = handler(ctx, **args)
                except Exception as exc:
                    logger.warning(
                        "dossier %s: tool %s failed: %s", ctx.target_cluster_key, name, exc
                    )
                    result = json.dumps({"error": f"{name} failed: {exc}"})
            messages.append({"role": "tool", "tool_call_id": tc.id, "content": result})

    logger.error("dossier %s: hit turn cap without submitting", ctx.target_cluster_key)
    return DossierResult("no_submit", None, None, max_turns, total_cost)


def persist_dossier(
    conn: sqlite3.Connection, ctx: ToolContext, result: DossierResult, model: str
) -> None:
    """Idempotent-with-respend: a re-run replaces the prior dossier row."""
    if result.resolved is None or result.terminal_run_id is None:
        return
    conn.execute(
        """INSERT OR REPLACE INTO dossiers
           (run_at, cluster_key, prompt_version, run_id, model, content_json, turns,
            cost_usd, observed_at)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (
            ctx.run_at,
            ctx.target_cluster_key,
            PROMPT_VERSION,
            result.terminal_run_id,
            model,
            result.resolved.model_dump_json(),
            result.turns,
            result.cost_usd,
            datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        ),
    )
    conn.commit()
