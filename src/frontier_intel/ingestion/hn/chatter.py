"""[PURE] HN move-chatter detection — founder-exits to UNKNOWN destinations.

Community chatter is the earliest public trace of a move ("Mira Murati leaves
OpenAI" hit HN day-of at 823 points; Ilya-is-invisible chatter ran six months
ahead of SSI). Known-lab destinations are already caught by the google_news
detector (detect_leads — reused verbatim by the chatter pipeline, since an HN
story maps onto NewsItem). This module adds the case that detector can't see:
a register person founding / leaving for an org that is NOT one of our labs —
the brief's "stealth startups they keep leaving to found". The destination is
the TitleCase phrase after the founding verb, or the literal 'new_venture'
placeholder when the org is unnamed ("to start a new company").

Everything lands in move_leads as status='unverified' (a RUMOR, never a fact):
promotion requires the citation gate; the eval only ever scores confirmed moves.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from frontier_intel.ingestion.google_news.parse import LAB_ALIASES, NewsItem, _fold

# Verbs that signal a founding/venture exit (title-level precision beats recall:
# fuzzy anomaly chatter — "X has gone quiet" — is deliberately out of scope here).
_FOUNDING_VERBS = (
    "founds", "founded", "founding", "to found", "cofounds", "co founds",
    "launches", "launching", "starts", "starting", "to start",
)
# Unnamed-venture cues: a founding exit where the org has no name yet.
_UNNAMED_CUES = (
    "new startup", "new company", "own company", "own startup", "new venture",
    "stealth startup", "stealth company", "a startup",
)
NEW_VENTURE = "new_venture"  # placeholder destination; the verifier resolves the real name

# TitleCase org phrase following a founding verb in the RAW title (1-4 words).
_ORG_AFTER_VERB = re.compile(
    r"(?:founds?|founded|founding|co-?founds?|launche[sd]|launching|start(?:s|ed|ing)?)\s+"
    r"((?:[A-Z][\w'&.-]*(?:\s|$)){1,4})"
)
_KNOWN_ALIASES = tuple(alias for alias, _ in LAB_ALIASES)


@dataclass(frozen=True)
class FoundingLead:
    person: str  # register name (as passed in)
    to_org: str  # extracted org name, or NEW_VENTURE
    title: str
    link: str
    published: str | None


def _extract_org(title: str) -> str | None:
    """The TitleCase phrase after a founding verb, cleaned; None if absent or if
    it resolves to a KNOWN lab alias (those belong to the google_news detector)."""
    m = _ORG_AFTER_VERB.search(title)
    if not m:
        return None
    org = m.group(1).strip().rstrip(".,;:!?")
    if not org or org.lower() in ("a", "an", "the", "his", "her", "their", "its"):
        return None
    folded = _fold(org).strip()
    if any(folded == a or folded.startswith(a + " ") for a in _KNOWN_ALIASES):
        return None  # a known lab — detect_leads' territory, not a stealth org
    return org


def detect_founding(items: list[NewsItem], register_names: list[str]) -> list[FoundingLead]:
    """Founding-exit leads: a register person in the TITLE (subject precision —
    body mentions are too noisy) + a founding verb -> the new org, or NEW_VENTURE
    when the venture is unnamed. One lead per (person, to_org)."""
    folded_names = {name: _fold(name).strip() for name in register_names}
    seen: set[tuple[str, str]] = set()
    out: list[FoundingLead] = []
    for it in items:
        ft = _fold(it.title)
        has_verb = any(f" {v} " in ft for v in _FOUNDING_VERBS)
        if not has_verb:
            continue
        org = _extract_org(it.title)
        to_org = org or (NEW_VENTURE if any(c in ft for c in _UNNAMED_CUES) else None)
        if to_org is None:
            continue
        for name, fname in folded_names.items():
            if fname and f" {fname} " in ft and (name, to_org) not in seen:
                seen.add((name, to_org))
                out.append(FoundingLead(name, to_org, it.title, it.link, it.published))
    return out


def attention_of(hit: dict) -> int:
    """Crowd attention on a story: points + comments (how much the community
    cares about this move — the materiality weight the leads queue lacks)."""
    return int(hit.get("points") or 0) + int(hit.get("num_comments") or 0)
