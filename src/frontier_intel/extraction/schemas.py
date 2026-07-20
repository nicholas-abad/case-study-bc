"""[PURE] Extraction schema — structured, attributed, quote-grounded insights.

The brief: turn raw content into structured insights, attributed, every one
traceable to its primary source. Two anti-hallucination design choices live in
this schema:

  * ATTRIBUTION is NOT the model's job. The entity (lab/person) and source_url
    come from the INGESTED content's provenance (a DeepSeek model card is already
    lab=deepseek, url=…), so the model can't misattribute an insight to the wrong
    lab. It only extracts WHAT the development is.
  * every insight carries a VERBATIM `quote` from the source. Downstream
    (extraction.agent) drops any insight whose quote isn't actually in the source
    text — the concrete hallucination gate. A claim with no grounding quote dies.

Pydantic only; no HTTP/LLM imports.
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

InsightKind = Literal[
    "capability", "release", "benchmark", "efficiency", "architecture", "safety", "other"
]


class Insight(BaseModel):
    """One development extracted from a single source, grounded by a quote."""

    summary: str = Field(
        description="One-line statement of the development, in your own words "
        "(what happened / what's new). Neutral, specific, no hype."
    )
    quote: str = Field(
        description="A SHORT VERBATIM span copied exactly from the source text that "
        "supports the summary. Must appear word-for-word in the source — it is the "
        "evidence the claim is real, not invented."
    )
    kind: InsightKind = Field(description="The type of development.")
    confidence: Literal["high", "med", "low"] = Field(
        default="med", description="How clearly the source supports this insight."
    )


class InsightBatch(BaseModel):
    """The terminal submission: all insights extracted from one source (may be
    empty — a routine source with nothing material is a fine answer)."""

    insights: list[Insight] = Field(default_factory=list)
