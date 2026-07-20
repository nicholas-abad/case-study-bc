"""[PURE] Terminal-submission schema for the moves agent.

The agent NEVER authors a move from memory: a claimed move must carry an
http(s) ``source_url`` (enforced at resolution in ``moves.agent``), and the
model reaches that URL only via the server-side web_search tool. ``moved=false``
is a first-class answer — most people have not moved recently — so the bounded
loop always terminates with a clean verdict rather than being coaxed into a
guess. Pydantic only; no HTTP/LLM imports.
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class AgentMove(BaseModel):
    """One person's move verdict, submitted by the agent via the terminal tool."""

    person: str = Field(description="The researcher this verdict is about (as given).")
    moved: bool = Field(
        description="True ONLY if a recent lab change or company founding was found AND "
        "supported by a source_url. If unsure or nothing found, return false."
    )
    from_lab: str | None = Field(default=None, description="Origin org, if known.")
    to: str | None = Field(
        default=None, description="Destination org / company. Required when moved=true."
    )
    date: str | None = Field(
        default=None,
        description="Approx ISO date of the move, e.g. '2025-07'. Required when moved.",
    )
    source_url: str | None = Field(
        default=None,
        description="URL of the evidence for the move. REQUIRED when moved=true — a move "
        "without a citation is dropped.",
    )
    confidence: Literal["high", "med", "low"] = Field(
        default="low", description="Confidence in the move claim."
    )
    note: str | None = Field(default=None, description="One-line summary of the evidence.")


class LeadVerdict(BaseModel):
    """Verification of ONE staged move lead ("person -> org"), submitted via the
    terminal tool. `confirmed` and `refuted` both REQUIRE a source_url (enforced
    at resolution — cite-or-drop); `unsupported` means the search found nothing
    either way and the lead stays in the queue."""

    verdict: Literal["confirmed", "refuted", "unsupported"] = Field(
        description="confirmed = a source states the move happened; refuted = a source "
        "contradicts it; unsupported = nothing found either way (a fine answer)."
    )
    source_url: str | None = Field(
        default=None,
        description="URL of the deciding evidence. REQUIRED for confirmed/refuted — "
        "an uncited verdict is treated as unsupported.",
    )
    date: str | None = Field(
        default=None, description="Approx ISO date of the move if confirmed, e.g. '2025-07'."
    )
    note: str | None = Field(default=None, description="One line on what the source says.")
