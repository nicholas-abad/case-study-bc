"""[PURE] Shape a conference virtual-site JSON payload into talks + speakers.

The {neurips,icml,iclr}.cc virtual sites publish one machine-readable JSON per
venue-year (`/static/virtual/data/<conf>-<year>-orals-posters.json`) with every
accepted paper: title, `eventtype` (Oral/Poster), `decision` ("Accept (spotlight
poster)" — spotlights hide HERE, not in eventtype), and authors each carrying a
`fullname` + **`institution`** — a dated affiliation snapshot, months fresher than
publication-lagged OpenAlex, and it covers labs OpenAlex can't see (13 Anthropic +
26 OpenAI author rows measured on ICML 2025 alone).

Volume control is a RELEVANCE FILTER, not a cap: keep a paper iff (a) any author's
institution maps to a tracked lab, or (b) it's an oral/spotlight/keynote (the
prominence surface). Everything else is out-of-world academia. No HTTP here — the
client fetches; this shapes. Pure: stdlib only.
"""

from __future__ import annotations

import re
from dataclasses import dataclass


@dataclass(frozen=True)
class Speaker:
    name: str
    affiliation: str | None  # institution as stated AT the conference (dated snapshot)
    position: int


@dataclass(frozen=True)
class Talk:
    conference: str
    year: int
    title: str
    session_type: str  # oral | spotlight | poster | keynote
    decision: str | None
    topic: str | None
    url: str  # absolute virtual-site URL (natural key)
    paper_url: str | None
    date: str | None
    speakers: tuple[Speaker, ...]


def compile_lab_patterns(patterns: dict[str, str]) -> dict[str, re.Pattern]:
    """lab_key -> word-boundary regex. Boundaries matter: a bare substring 'meta'
    would match 'Metabolomics Institute'."""
    return {k: re.compile(rf"\b{re.escape(v)}\b", re.IGNORECASE) for k, v in patterns.items()}


def lab_of_institution(institution: str | None, compiled: dict[str, re.Pattern]) -> str | None:
    if not institution:
        return None
    for lab_key, rx in compiled.items():
        if rx.search(institution):
            return lab_key
    return None


def session_type_of(decision: str | None, eventtype: str | None) -> str:
    """Spotlights live in `decision` ("Accept (spotlight poster)") while their
    eventtype stays Poster — decision outranks eventtype. Unknown eventtypes
    ("Expo Talk Panel", "Tutorial") collapse to 'other' so the stored values stay
    within the schema's documented enum (oral|spotlight|poster|keynote|other)."""
    d = (decision or "").lower()
    if "oral" in d:
        return "oral"
    if "spotlight" in d:
        return "spotlight"
    e = (eventtype or "").lower()
    return e if e in ("oral", "poster", "keynote") else ("poster" if not e else "other")


def shape_talks(
    payload: dict | list,
    *,
    conference: str,
    year: int,
    base_url: str,
    compiled_patterns: dict[str, re.Pattern],
) -> list[Talk]:
    """Payload -> lab-relevant talks. A paper survives the filter iff any author's
    institution maps to a tracked lab OR its session_type is oral/spotlight."""
    papers = payload.get("results", payload) if isinstance(payload, dict) else payload
    talks: list[Talk] = []
    for p in papers:
        if not isinstance(p, dict) or not p.get("name"):
            continue
        stype = session_type_of(p.get("decision"), p.get("eventtype"))
        # a malformed (non-dict) author entry must not sink the venue-year (review)
        authors = [a for a in (p.get("authors") or []) if isinstance(a, dict)]
        lab_hit = any(lab_of_institution(a.get("institution"), compiled_patterns) for a in authors)
        if not lab_hit and stype not in ("oral", "spotlight", "keynote"):
            continue
        rel = p.get("virtualsite_url") or ""
        url = base_url + rel if rel.startswith("/") else (rel or p.get("paper_url") or "")
        if not url:
            continue
        talks.append(
            Talk(
                conference=conference,
                year=year,
                title=str(p["name"]).strip(),
                session_type=stype,
                decision=p.get("decision"),
                topic=p.get("topic") or None,
                url=url,
                paper_url=p.get("paper_url") or None,
                # str(None) is "None", not falsy — coalesce BEFORE stringifying
                date=str(p.get("starttime") or "")[:10] or None,
                speakers=tuple(
                    Speaker(
                        name=str(a.get("fullname", "")).strip(),
                        affiliation=(a.get("institution") or "").strip() or None,
                        position=i,
                    )
                    for i, a in enumerate(authors)
                    if a.get("fullname")
                ),
            )
        )
    return talks
