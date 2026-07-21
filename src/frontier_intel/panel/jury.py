"""[HTTP/LLM] Cross-vendor jury — blind pairwise "who matters more?" verdicts.

Three cheap jurors from three vendors (Claude Haiku, Gemini flash-lite, GPT-4o-
mini) each judge a pair from the two ANONYMIZED, fame-stripped dossiers. Majority
vote is the panel verdict. Two honesty guards live here:

  * Position bias — A/B presentation order is randomized per (pair, juror),
    seeded and deterministic; `presented_a` records what was shown first so the
    stored `choice` is always canonical (A = entity_a).
  * Cross-vendor triangulation — three independent model families; a majority
    vote cancels a single vendor's idiosyncratic noise (NOT shared bias, which
    the fame-blind dossier is what guards against).

Budget-gated + ledgered via LLMCaller; a BudgetExceededError aborts cleanly with
whatever verdicts already persisted.
"""

from __future__ import annotations

import hashlib
import sqlite3
from datetime import UTC, datetime
from typing import Literal

from pydantic import BaseModel, Field

from frontier_intel.llm.budget import BudgetExceededError
from frontier_intel.llm.client import LLMCaller
from frontier_intel.llm.models_config import task_model
from frontier_intel.panel.dossier import build_dossier, render

PROMPT_VERSION = "panel-v1"

JURORS: dict[str, str] = {
    "claude": "juror_claude",
    "gemini": "juror_gemini",
    "openai": "juror_openai",
}

SYSTEM = (
    "You are one judge on a panel deciding which of two AI researchers has been the "
    "more important technical contributor to frontier model development. You see ONLY "
    "anonymized evidence about their work — no names, no follower counts, no scores. "
    "Weigh the WORK: how significant the reports are, and how central each person's role "
    "was (a lead/first author of a small team is a stronger individual signal than a "
    "middle-of-the-list contributor on a 500-author report). Do not reward raw report "
    "count over depth of contribution. If the evidence is genuinely balanced, answer "
    "'tie'. Answer with a single choice and one sentence of evidence-based reasoning."
)


class Verdict(BaseModel):
    choice: Literal["A", "B", "tie"] = Field(description="Which researcher matters more")
    reason: str = Field(description="One sentence, grounded in the shown evidence only")


def _present_first_is_a(pair_id: str, judge: str) -> bool:
    """Deterministic, seedless coin per (pair, juror) — stable across processes
    (Python's hash() is salted, so use a digest)."""
    h = hashlib.sha256(f"{pair_id}|{judge}".encode()).digest()
    return h[0] % 2 == 0


def _user_text(dossier_first: str, dossier_second: str) -> str:
    return (
        "Compare these two researchers and decide who has been the more important "
        "technical contributor.\n\n"
        f"{dossier_first}\n\n{dossier_second}\n\n"
        "Answer: choice = A, B, or tie (A = the first researcher shown, B = the second), "
        "plus one sentence of reasoning from the evidence above."
    )


def _now() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def judge_pairs(
    conn: sqlite3.Connection, caller: LLMCaller, *, limit: int | None = None
) -> dict[str, int]:
    """Run all three jurors over the sampled pairs in `panel_pairs`. Skips a
    (pair, judge) already recorded (idempotent re-runs). Returns a small tally."""
    rows = conn.execute(
        "SELECT pair_id, entity_a, entity_b FROM panel_pairs ORDER BY pair_id"
        + (f" LIMIT {int(limit)}" if limit else "")
    ).fetchall()
    done = {
        (r["pair_id"], r["judge"])
        for r in conn.execute("SELECT pair_id, judge FROM panel_verdicts")
    }
    tally = {"verdicts": 0, "errors": 0, "skipped": 0, "pairs": len(rows)}
    dossiers: dict[int, str] = {}

    def card(entity_id: int, label: str) -> str:
        # cache the raw text; relabel per presentation
        if entity_id not in dossiers:
            dossiers[entity_id] = render(build_dossier(conn, entity_id), "?")
        return dossiers[entity_id].replace("Researcher ?", f"Researcher {label}", 1)

    try:
        for r in rows:
            pair_id, ea, eb = r["pair_id"], r["entity_a"], r["entity_b"]
            for judge, task in JURORS.items():
                if (pair_id, judge) in done:
                    tally["skipped"] += 1
                    continue
                first_is_a = _present_first_is_a(pair_id, judge)
                shown_first = ea if first_is_a else eb
                shown_second = eb if first_is_a else ea
                user_text = _user_text(
                    card(shown_first, "A"), card(shown_second, "B")
                )
                model = task_model(task)
                verdict, run_id = caller.call(
                    task=f"panel_{judge}",
                    subject_id=pair_id,
                    model=model,
                    prompt_version=PROMPT_VERSION,
                    system=SYSTEM,
                    user_text=user_text,
                    schema=Verdict,
                    max_tokens=512,
                    est_output_tokens=120,
                )
                if verdict is None:
                    tally["errors"] += 1
                    continue
                # decode presentation -> canonical (A = entity_a)
                if verdict.choice == "tie":
                    choice = "tie"
                else:
                    winner = shown_first if verdict.choice == "A" else shown_second
                    choice = "A" if winner == ea else "B"
                conn.execute(
                    """INSERT OR IGNORE INTO panel_verdicts
                       (pair_id, judge, choice, reason, model, run_id, presented_a, created_at)
                       VALUES (?,?,?,?,?,?,?,?)""",
                    (pair_id, judge, choice, verdict.reason, model, run_id, shown_first, _now()),
                )
                conn.commit()
                tally["verdicts"] += 1
    except BudgetExceededError:
        conn.commit()
        tally["aborted"] = 1
    return tally
