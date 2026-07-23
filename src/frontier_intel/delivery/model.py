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
    midlarge_tickers: tuple[str, ...] = ()  # BIT-mandate-band names ($2-100bn), same mechanism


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
class MoveItem:
    """A person move — the flagship people signal. status is EPISTEMIC, not
    cosmetic: 'verified' passed the citation gate; 'rumor' is an unverified lead
    (rendered only under a clearly-labeled rumor-tier heading, never interleaved —
    labeled, never laundered)."""

    person: str
    from_org: str | None
    to_org: str
    when: str | None  # best-known date (when_hint or first_seen)
    status: str  # verified | rumor
    n_sources: int  # distinct lanes that saw this (person, to_org) — corroboration
    attention: int  # crowd weight where a lane measured it (HN points+comments)
    evidence_url: str | None
    tickers: tuple[str, ...]  # destination lab's public proxies ('' dest -> empty + watch note)
    note: str  # persona-neutral one-liner (renderers frame it per audience)
    from_name: str | None = None  # resolved display names (fall back to the raw keys)
    to_name: str | None = None
    subject_score: float = 0.0  # the person's contributor score — the "who matters"
    # weight; rumors rank by materiality = f(subject_score, attention), so a
    # top-contributor's departure surfaces even with zero web crowd-attention.
    alt_destinations: tuple[str, ...] = ()  # other candidate destinations seen for
    # this person — the rumor tier shows ONE card per person (one move story), with
    # competing destinations listed here rather than as duplicate cards.
    review: str = ""  # non-empty = NEEDS MANUAL REVIEW before trusting, with the
    # reason (e.g. a LinkedIn source we can't verify + can't scrape + namesake-prone).
    # Surfaced loudly in every view; never silently trusted or dropped.


@dataclass(frozen=True)
class LeadValueChain:
    """A recent development's value-chain read (Option B): the value_chain family
    it implies and the non-obvious mid-cap names one layer down. Empty near/
    midlarge (family 'other') means classified-but-no-edge (product/PR)."""

    family: str
    family_name: str
    accrues: str
    direction: str
    near: tuple[str, ...]
    midlarge: tuple[str, ...]
    thesis: str
    confidence: str  # high | med | low (low = technique inferred, not stated)
    # the LLM's per-development classification reasoning — the LINK from THIS
    # development to the family (thesis is the family's generic mechanism; this is
    # why this specific launch/result maps onto it). Makes the tickers non-magic.
    rationale: str = ""


@dataclass(frozen=True)
class VendorVerdict:
    """One blind judge's materiality call on a development, for one persona."""

    vendor: str  # sonnet | openai
    score: int  # 1..5
    verdict: str  # investment: watch|thesis-relevant|actionable; ai_team: ignore|investigate|adopt
    rationale: str  # two sentences, grounded in the development only


@dataclass(frozen=True)
class LeadMateriality:
    """The cross-vendor materiality read for one development × one persona (Option
    B judgment layer). Holds BOTH vendors' verbatim answers plus the question asked
    — the report/dashboard show all of it, so the judgment is auditable, never a
    black box. `contested` = the vendors disagree by ≥2 on the 1-5 scale; a contested
    item is FLAGGED, never asserted, and its consensus score is the conservative
    (lower) of the two so one model's high call can't jump it up the lead."""

    persona: str  # investment | ai_team
    question: str  # the concise question posed to both models (transparency)
    verdicts: tuple[VendorVerdict, ...]  # one per vendor that scored (blind)
    score: int  # consensus (conservative — the lower when contested) — drives re-rank
    verdict: str  # consensus verdict label (the lower-scored vendor's when contested)
    agree: bool  # ≥2 vendors present AND within 1 on the scale
    contested: bool  # ≥2 vendors present AND ≥2 apart on the scale


@dataclass(frozen=True)
class InsightItem:
    """One scored, quote-grounded lab development (registry/insight_scoring)."""

    lab_key: str
    lab_name: str
    kind: str  # capability|release|benchmark|efficiency|architecture|safety|corporate_event|other
    summary: str
    quote: str  # verbatim span (F4) — for corporate_event items, the headline itself
    source_url: str
    source_tier: str  # system_card | model_card | x_org | x_person | newsroom
    event_date: str | None
    score: float
    corroboration: int
    # Lab-level public proxies (registry.yaml public_proxies) — the COARSE
    # fallback: rendered investment-only, "direction unassessed", only when the
    # development has NO value-chain read below.
    tickers: tuple[str, ...] = ()
    # The per-development value-chain read (Option B): LLM technique tag ->
    # value_chain family -> the non-obvious mid-cap beneficiary one layer down.
    # None = untagged (fall back to lab proxies); family 'other' = classified but
    # no compute shift (product/PR — honest no-edge).
    value_chain: LeadValueChain | None = None
    # per-signal score contributions (engagement/recency/authority/corroboration +
    # confidence_mult) — so a reader can see WHY an item scored what it did, not an
    # opaque number. Empty for the newsroom lane (partial recipe).
    breakdown: dict[str, float] = field(default_factory=dict)
    # per-persona cross-vendor materiality verdict (Option B judgment layer). Empty
    # until scored by scripts/score_recent_materiality.py; when present, drives the
    # lead re-rank and the report/dashboard "what to do" (both vendors' answers).
    materiality: dict[str, LeadMateriality] = field(default_factory=dict)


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
    move_items: tuple[MoveItem, ...] = field(default_factory=tuple)
    insights: tuple[InsightItem, ...] = field(default_factory=tuple)
    # ticker -> company name (config/value_chain.yaml companies:) — lets the renderer
    # name a value-chain beneficiary in words ("MOD (Modine)"), not a bare symbol.
    companies: dict[str, str] = field(default_factory=dict)
