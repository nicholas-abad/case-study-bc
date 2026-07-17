"""[PURE] Detect lab-to-lab moves from OpenAlex affiliation histories.

A FREE move signal with a documented ceiling: publication affiliations only reveal
transitions between OpenAlex-INDEXED institutions, so founder-exits (to non-indexed
companies) and moves into labs OpenAlex can't see (e.g. Anthropic) are invisible
here — that gap is exactly what the cited moves-agent / PDL cover. Institution-id
fragmentation (Google/DeepMind siblings) further caps recall; the lab map is
best-effort. Pure: the HTTP fetch of affiliations lives in the collector.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass


@dataclass(frozen=True)
class Move:
    person: str
    to: str  # lab_key of the most-recent known-lab affiliation (a lead, not scored)
    # affiliation START year (ISO). NB: a VISIBILITY proxy, not a true detection date —
    # so the harness's "latency" is affiliation-start vs gold move-date (publication
    # lag), not time-to-detect.
    detected_at: str


def merge_moves(*groups: Iterable[Move]) -> list[Move]:
    """Union detected moves across sources (free OpenAlex affiliations + the cited
    agent), deduped by (normalized person, normalized destination) so the same
    transition surfacing in two sources counts once. First occurrence wins, so
    passing the higher-trust source first keeps its date/casing. Distinct moves
    for one person (e.g. xAI→…→Math Inc) are preserved — the key includes the
    destination, not just the name. Pure."""
    seen: set[tuple[str, str]] = set()
    out: list[Move] = []
    for group in groups:
        for m in group:
            key = (m.person.strip().lower(), str(m.to).strip().lower())
            if key in seen:
                continue
            seen.add(key)
            out.append(m)
    return out


def detect_moves(
    person: str,
    affiliations: list[dict],
    lab_of_institution: dict[str, str],
) -> list[Move]:
    """One move (person → most-recent lab) when the affiliation history spans ≥2
    KNOWN labs and the most-recent lab differs from the earliest.

    `affiliations` are OpenAlex rows: {institution_id, institution, years:[int]}.
    Year-ranges of multiple institutions of the SAME lab are merged. If one lab both
    starts earliest and ends latest (it spans the others — a visiting affiliation,
    not a move), no move is emitted."""
    spans: dict[str, tuple[int, int]] = {}  # lab_key -> (first_year, last_year)
    for aff in affiliations:
        lab = lab_of_institution.get(aff.get("institution_id", ""))
        years = aff.get("years") or []
        if not lab or not years:
            continue
        first, last = min(years), max(years)
        cur = spans.get(lab)
        spans[lab] = (min(cur[0], first), max(cur[1], last)) if cur else (first, last)
    if len(spans) < 2:
        return []
    recent_lab, (recent_first, recent_last) = max(
        spans.items(), key=lambda kv: (kv[1][1], kv[1][0])
    )
    earliest_lab, (_ef, earliest_last) = min(spans.items(), key=lambda kv: (kv[1][0], kv[1][1]))
    # Require the destination to end STRICTLY later than the earliest lab — else the
    # two affiliations are concurrent/standing (a dual affiliation, e.g. an academic
    # who also joined industry but never left), not a move. Precision over recall.
    if recent_lab == earliest_lab or recent_last <= earliest_last:
        return []
    return [Move(person=person, to=recent_lab, detected_at=f"{recent_first}-01-01")]


def move_actionability(move: Move, labs_by_key: dict[str, dict]) -> tuple[list[str], str]:
    """The persona payoff for a detected move: (investment tickers of the target lab's
    public proxies, a one-line who→where note for the AI-team read). Pure."""
    lab = labs_by_key.get(move.to, {})
    tickers = [p["ticker"] for p in lab.get("public_proxies", []) if p.get("ticker")]
    return tickers, f"{move.person} → {lab.get('name', move.to)}"
