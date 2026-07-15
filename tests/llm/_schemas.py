"""Example structured-output schemas for the LLM client + sanitizer contract tests.

These mirror the constraint-bearing shapes the LLM layer must handle (list caps,
ge/le score bounds, enum keys) — they exist to exercise the *shared* client and
sanitizer (`frontier_intel.llm.*`), which are architecture-agnostic. They are
copies of the v1 extraction task schemas (now archived under `legacy/`); the
client/sanitizer contract they verify is unchanged by the register-first pivot,
so the fixtures live here rather than depending on archived code.
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

TechniqueKey = Literal[
    "efficient_architectures",
    "test_time_compute",
    "alignment_post_training",
    "rl_reasoning_training",
    "fast_decoding",
    "quantization_compression",
    "moe_sparsity",
    "long_context_memory",
    "retrieval_grounding",
    "agents_tool_use",
    "multimodal",
    "synthetic_data",
    "other",
]

ClaimType = Literal["contribution", "novelty", "result", "method", "resource", "deployment"]
Confidence = Literal["high", "medium", "low"]


class ExtractedClaim(BaseModel):
    claim_type: ClaimType
    claim_text: str = Field(description="One-sentence restatement of the claim")
    span_text: str = Field(description="VERBATIM quote from the source supporting the claim")


class ClaimExtraction(BaseModel):
    claims: list[ExtractedClaim] = Field(max_length=10)


class TechniqueClassification(BaseModel):
    technique: TechniqueKey
    confidence: Confidence
    rationale: str = Field(description="One sentence; cite the deciding evidence")


class SplitGroup(BaseModel):
    theme: str = Field(description="Short research-movement name for this group")
    member_ids: list[str] = Field(description="arXiv ids belonging to this group")


class ClusterSplit(BaseModel):
    groups: list[SplitGroup] = Field(min_length=1, max_length=8)


class ClusterName(BaseModel):
    name: str = Field(description="3-6 word movement name an investor would recognize")
    summary: str = Field(description="Two sentences: what the movement is, why it is surging")


InvestmentVerdict = Literal["watch", "thesis-relevant", "actionable"]
AiTeamVerdict = Literal["ignore", "investigate", "adopt"]


class InvestmentMateriality(BaseModel):
    score: int = Field(ge=1, le=5)
    verdict: InvestmentVerdict
    rationale: str = Field(description="Two sentences grounded in the provided claims only")


class AiTeamMateriality(BaseModel):
    score: int = Field(ge=1, le=5)
    verdict: AiTeamVerdict
    rationale: str = Field(description="Two sentences grounded in the provided claims only")
