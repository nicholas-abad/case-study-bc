"""[PURE] Neutral report data model — no DB, no network, no LLM.

build.py assembles these from the database; render.py turns them into
Markdown. Keeping the model in the middle means the renderer is a pure
function of data (golden-file testable) and the DB shape can change without
touching rendering.
"""

from __future__ import annotations

from dataclasses import dataclass, field

# Persona score at or above this clears the noise bar (F2: filter, don't dump).
# 3 = "thesis-relevant" (investment) / "investigate" (ai_team) — the first
# score at which a movement is worth a reader's attention.
MATERIALITY_FLOOR = 3


@dataclass(frozen=True)
class Claim:
    """A grounded claim: span_text is verbatim from the source (F4)."""

    claim_type: str  # contribution | novelty | result | method | resource | deployment
    claim_text: str
    span_text: str
    paper_id: str


@dataclass(frozen=True)
class TickerImplication:
    """A value-chain reading. direction is the demand-side effect on the layer
    where value accrues — never a bare ticker (F3)."""

    family_key: str
    family_name: str
    value_accrues: str  # training-compute | inference-compute | memory-bandwidth | ...
    direction: str  # amplifies | substitutes | shifts
    tickers: tuple[str, ...]
    thesis: str


@dataclass(frozen=True)
class PersonaTake:
    persona: str  # investment | ai_team
    score: int  # 1..5
    verdict: str  # investment: watch|thesis-relevant|actionable; ai_team: ignore|investigate|adopt
    rationale: str


@dataclass(frozen=True)
class Movement:
    cluster_key: str
    name: str
    summary: str
    paper_ids: tuple[str, ...]
    titles: dict[str, str]  # paper_id -> title (for citation)
    claims: tuple[Claim, ...]  # grounded, v2
    implications: tuple[TickerImplication, ...]  # from v1 techniques via value_chain
    takes: dict[str, PersonaTake]  # persona -> take

    @property
    def kind(self) -> str:
        """F2: a multi-paper cluster is a 'movement'; a lone paper is a 'signal'."""
        return "movement" if len(self.paper_ids) > 1 else "signal"

    def take(self, persona: str) -> PersonaTake | None:
        return self.takes.get(persona)


@dataclass(frozen=True)
class Mover:
    """An adoption mover — a model whose real-world usage RANK is rising or falling
    (registry/adoption.py). A move-like, actionable signal attributed to its lab:
    investment reads it through tickers+thesis, the AI team as adopt/investigate."""

    canonical_key: str
    lab_key: str
    lab_name: str
    adoption_pct: float  # 0..1 usage percentile (rank-aggregate OpenRouter + HF)
    momentum: float  # -1..1 Δ percentile over the trailing window
    direction: str  # rising | falling | flat
    tickers: tuple[str, ...]  # lab's public_proxies (config/registry.yaml)
    thesis: str  # investment reading
    ai_team_note: str  # adopt/investigate framing


@dataclass(frozen=True)
class ReportContext:
    """Everything needed to stamp provenance/vintage on a report (F5)."""

    generated_at: str  # wall-clock ISO, when the report was rendered
    git_rev: str
    run_at: str  # clustering-run timestamp the facts are pinned to
    channel: str  # 's2' = historical backtest, 'live' = real-time
    materiality_version: str
    claims_version: str
    techniques_version: str
    total_movements: int  # before the materiality filter (denominator for "N of M")
    movers_as_of: str = ""  # adoption vintage — movers are as-of THIS date, not run_at

    @property
    def is_backtest(self) -> bool:
        return self.channel == "s2"


@dataclass(frozen=True)
class ReportBundle:
    """The full assembled dataset; render.py slices it per persona."""

    context: ReportContext
    movements: tuple[Movement, ...] = field(default_factory=tuple)
    movers: tuple[Mover, ...] = field(default_factory=tuple)
