"""[PURE] Structured output for the podcast transcript pass. Pydantic only."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class PersonRole(BaseModel):
    name: str = Field(description="One of the register names given in the prompt, verbatim.")
    role: Literal["host", "guest", "mentioned"] = Field(
        description="guest = interviewed on THIS episode; host = hosts it; "
        "mentioned = only talked about."
    )


class MoveMention(BaseModel):
    person: str = Field(description="Register name the move statement is about.")
    from_org: str | None = Field(default=None, description="Origin org if stated.")
    to_org: str = Field(description="Destination org / company as stated.")
    when_hint: str | None = Field(
        default=None, description="Any timing stated ('last month', 'in 2025'), verbatim-ish."
    )
    quote: str = Field(
        description="EXACT substring of one provided window supporting the move. "
        "A move without a verbatim quote is discarded."
    )


class PodcastExtraction(BaseModel):
    people: list[PersonRole] = Field(default_factory=list)
    moves: list[MoveMention] = Field(default_factory=list)
