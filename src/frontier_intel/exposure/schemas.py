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


class Competitor(BaseModel):
    """One listed rival in the candidate's exposed segment."""

    name: str = Field(description="Competitor company name.")
    ticker: str | None = Field(
        default=None, description="Ticker if publicly listed; null if private/subsidiary."
    )
    competes_on: str = Field(
        description="How it competes in THIS segment — specific (e.g. 'PCIe retimers "
        "for AI racks'), not 'also does AI'."
    )
    source_url: str = Field(description="A source naming this company as a rival in the segment.")


class CompetitiveComparison(BaseModel):
    """The compare stage's output for ONE discovered candidate: its listed rivals
    and a cited reason it leads (or does not). Staged for human review, exactly
    like a discovery candidate — never auto-promoted."""

    ticker: str = Field(description="The candidate this comparison is about.")
    segment: str = Field(description="The exposed segment being compared within.")
    competitors: list[Competitor] = Field(default_factory=list)
    edge: str = Field(
        default="",
        description="One or two sentences: what puts the candidate ahead of these rivals "
        "in this segment — or an honest statement that it does not clearly lead.",
    )
    edge_source_url: str | None = Field(
        default=None, description="A source supporting the edge claim (filing, IR, analyst note)."
    )
    edge_quotes: list[str] = Field(
        default_factory=list,
        description="Short verbatim spans supporting the edge (e.g. a growth rate, a share stat).",
    )
    none_found_reason: str | None = Field(
        default=None, description="If no listed rival or no citable edge was found, say why."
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
