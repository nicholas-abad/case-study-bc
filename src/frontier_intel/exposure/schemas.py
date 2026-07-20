"""[PURE] Structured outputs for the exposure-discovery agent.

The rubric's shape, enforced at the tool-call layer: a candidate without its
citations can't even be SUBMITTED well-formed, and the resolve gate drops
anything that slips through. Candidates are STAGED research leads — they never
enter value_chain.yaml (the only ticker source) without a human promotion.
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class ExposureCandidate(BaseModel):
    """One company the agent claims is exposed to the family's mechanism."""

    ticker: str = Field(description="Exchange ticker symbol, e.g. 'RMBS'.")
    company: str = Field(description="Company name.")
    exchange: str = Field(description="Listing exchange, e.g. 'NASDAQ'.")
    market_cap_usd_bn: float = Field(
        description="Market capitalization in USD billions, from a dated source."
    )
    cap_as_of: str = Field(description="Date of the market-cap figure, YYYY-MM-DD or YYYY-MM.")
    cap_source_url: str = Field(description="URL of the market-cap source.")
    exposed_segment: str = Field(
        description="The NAMED revenue segment / product line exposed to the mechanism — "
        "specific (e.g. 'HBM interface PHY licensing'), never 'does AI'."
    )
    segment_source_url: str = Field(
        description="URL of a filing / IR page / primary doc naming that segment."
    )
    thesis: str = Field(description="One sentence: mechanism -> this company's economics.")
    quotes: list[str] = Field(
        default_factory=list,
        description="Short verbatim spans from the sources supporting the exposure claim.",
    )
    source_urls: list[str] = Field(
        default_factory=list,
        description="All sources consulted for this candidate (>= 2 independent).",
    )


class CandidateBatch(BaseModel):
    """Terminal submission for one family. Empty is a valid, honest answer."""

    candidates: list[ExposureCandidate] = Field(default_factory=list)
    none_found_reason: str | None = Field(
        default=None, description="If no candidate met every criterion, say why."
    )


class CriterionCheck(BaseModel):
    """One rubric criterion's cross-vendor verdict."""

    criterion: Literal["listed", "cap_band", "segment", "direction", "sources"]
    verdict: Literal["upheld", "refuted", "unverifiable"]
    evidence_url: str | None = None
    note: str | None = None


class RefutationVerdict(BaseModel):
    """The Gemini refutation pass over one candidate: per-criterion results."""

    ticker: str
    criteria: list[CriterionCheck] = Field(default_factory=list)

    @property
    def refuted(self) -> bool:
        return any(c.verdict == "refuted" for c in self.criteria)

    @property
    def upheld_count(self) -> int:
        return sum(1 for c in self.criteria if c.verdict == "upheld")
