"""[PURE] Dossier schemas — the LLM-facing shape and the resolved/persisted one.

`Dossier` is what the agent emits via the terminal submit_dossier tool: it
cites evidence by `claim_id` and papers by `paper_id`, never by free text, so
the model selects DB rows rather than asserting facts. `ResolvedDossier` is
what we persist and render: the agent loop resolves each claim_id to its
DB-backed verbatim span and drops anything that doesn't check out. The split
is the containment boundary — a model-authored quote can never reach a reader.
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

Confidence = Literal["high", "medium", "low"]


# --- LLM-facing (submit_dossier tool input) --------------------------------
# Deliberately free of ge/le/length constraints: these become a tool
# input_schema, and we keep it within what the Anthropic tool path accepts
# without needing client-side re-validation of bounds.


class KeyPaper(BaseModel):
    paper_id: str = Field(description="arXiv id; MUST be one of the movement's papers")
    contribution: str = Field(
        description="One sentence: what THIS paper contributes to the movement"
    )


class Evidence(BaseModel):
    claim_id: int = Field(
        description="id of a grounded claim from get_grounded_claims. The verbatim "
        "quote is filled from the database — do not paraphrase or invent it."
    )
    significance: str = Field(description="One sentence: why this result matters for the thesis")


class Dossier(BaseModel):
    thesis: str = Field(description="2-3 sentences: the sharpened thesis for this movement")
    what_changed: str = Field(description="The specific technical shift these papers represent")
    key_papers: list[KeyPaper]
    strongest_evidence: list[Evidence]
    investment_read: str = Field(
        description="Which value-chain layers benefit or suffer and the DIRECTION of the "
        "read (tailwind/deflationary/reallocation). Do NOT name tickers."
    )
    competitive_angle: str = Field(
        description="Which labs/players lead; open- vs closed-weights dynamics"
    )
    risks_and_limitations: list[str] = Field(
        description="Drawn from the papers' own stated limitations where possible"
    )
    confidence: Confidence
    open_questions: list[str] = Field(description="What the fund should watch next")


# --- Resolved / persisted --------------------------------------------------
# claim_id -> the DB-backed span it points to; author never supplies the quote.


class ResolvedEvidence(BaseModel):
    claim_id: int
    paper_id: str
    claim_type: str
    claim_text: str
    span_text: str  # verbatim, from the DB (not the model)
    significance: str


class ResolvedDossier(BaseModel):
    cluster_key: str
    movement_name: str
    thesis: str
    what_changed: str
    key_papers: list[KeyPaper]
    strongest_evidence: list[ResolvedEvidence]
    investment_read: str
    competitive_angle: str
    risks_and_limitations: list[str]
    confidence: Confidence
    open_questions: list[str]
    dropped_evidence: int = 0  # claim_ids the model cited that failed grounding
    dropped_papers: int = 0  # paper_ids the model cited that weren't in the movement
