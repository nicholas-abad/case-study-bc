"""[PURE] Google News RSS parsing + register-gated move detection.

The always-on moves watch: for each register person we query Google News and
scan HEADLINES for a lab move. A headline is only a LEAD (unverified) — the
cited moves-agent confirms it. So detection can be loose-but-honest: match a
register person + a move verb + a destination lab, emit a candidate lead with
the headline as the evidence quote, and let the verifier establish truth.

Pure string work; the HTTP fetch lives in client.py.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass

from frontier_intel.registry.resolution import normalize_person

_ITEM = re.compile(r"<item>(.*?)</item>", re.DOTALL)
_TITLE = re.compile(r"<title>(.*?)</title>", re.DOTALL)
_LINK = re.compile(r"<link>(.*?)</link>", re.DOTALL)
_DATE = re.compile(r"<pubDate>(.*?)</pubDate>", re.DOTALL)
_SOURCE = re.compile(r"<source[^>]*>(.*?)</source>", re.DOTALL)
_CDATA = re.compile(r"<!\[CDATA\[(.*?)\]\]>", re.DOTALL)
_NON_ALNUM = re.compile(r"[^a-z0-9]+")

# Move-language in a headline (any one is enough to flag the item for scanning).
# NB cues are matched against the FOLDED title, which collapses hyphens to spaces,
# so write multi-word forms with spaces ("co founded"), never hyphens.
_MOVE_CUES = (
    "joins", "joined", "to join", "will join", "joining",
    "leaves", "leaving", "left", "departs", "departing", "exits", "exit",
    "hires", "hired", "poaches", "poached", "recruits", "recruited",
    "founded", "founding", "co founded", "co founds", "launches", "starts",
    "moves to", "jumps to", "defects",
)
# A lab right AFTER one of these is the DESTINATION ("joins OpenAI", "for OpenAI").
_DEST_CUES = (
    "to join", "joins", "joined", "will join", "joining", "for", "to", "at",
    "founds", "founded", "founding", "co founded", "co founds", "launches", "starts",
)
# A lab right BEFORE one of these is the DESTINATION (the hirer): "Anthropic hires …".
_HIRE_CUES = ("hires", "hired", "recruits", "recruited", "poaches", "poached")
# A lab adjacent to one of these is the ORIGIN, not the destination — demote it.
_ORIGIN_CUES = ("leaves", "leaving", "left", "from", "former", "ex", "departs", "quits", "quit")

# Destination-lab aliases -> lab_key. Order matters: check longer/more specific first.
LAB_ALIASES: tuple[tuple[str, str], ...] = (
    ("safe superintelligence", "ssi"), ("thinking machines", "thinking_machines"),
    ("google deepmind", "google_deepmind"), ("deepmind", "google_deepmind"),
    ("openai", "openai"), ("anthropic", "anthropic"),
    ("meta superintelligence", "meta_msl"), ("meta ai", "meta_fair"), ("fair", "meta_fair"),
    ("xai", "xai"), ("mistral", "mistral"), ("deepseek", "deepseek"),
    ("qwen", "qwen"), ("alibaba", "qwen"),
)


@dataclass(frozen=True)
class NewsItem:
    title: str
    link: str
    published: str | None
    source: str | None


@dataclass(frozen=True)
class NewsLead:
    person: str  # normalized register name
    to_org: str  # detected destination lab_key
    title: str
    link: str
    published: str | None


def _clean(text: str) -> str:
    m = _CDATA.search(text)
    return (m.group(1) if m else text).strip()


def _fold(text: str) -> str:
    """Title-safe flatten for substring matching: lowercase, accents folded,
    non-alnum -> space, space-wrapped. Deliberately NOT normalize_person: that
    surname-swaps on a single comma, which REORDERS a one-comma headline ("At
    OpenAI, X departs for Anthropic") and flips the order-dependent destination
    heuristic. Folding must preserve word order."""
    t = unicodedata.normalize("NFD", text.lower())
    t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    return " " + _NON_ALNUM.sub(" ", t).strip() + " "


def _ends_with_cue(before: str, cues: tuple[str, ...]) -> bool:
    """True if `before` ends with one of `cues` as a WHOLE word (space-bounded),
    so "at" matches "researcher at" but not "format"/"chat"."""
    return any(before.endswith(f" {c}") or before == c for c in cues)


def parse_feed(xml: str) -> list[NewsItem]:
    """RSS <item>s into NewsItem records (title/link/published/source)."""
    out: list[NewsItem] = []
    for raw in _ITEM.findall(xml):
        t = _TITLE.search(raw)
        if not t:
            continue
        link = _LINK.search(raw)
        date = _DATE.search(raw)
        src = _SOURCE.search(raw)
        out.append(
            NewsItem(
                title=_clean(t.group(1)),
                link=_clean(link.group(1)) if link else "",
                published=_clean(date.group(1)) if date else None,
                source=_clean(src.group(1)) if src else None,
            )
        )
    return out


def _destination_lab(flat_title: str) -> str | None:
    """The destination lab_key in a headline: the alias that sits AFTER a
    destination cue (join/for/to/hires). Falls back to the last alias present.
    Origin-only mentions (behind 'leaves'/'from') don't win."""
    best_rank: tuple[int, int] | None = None
    best_key: str | None = None
    for alias, key in LAB_ALIASES:
        idx = flat_title.find(f" {alias} ")
        if idx < 0:
            continue
        before = flat_title[:idx].rstrip()
        after = flat_title[idx + len(alias) + 2 :].lstrip()
        first_after = after.split(" ", 1)[0] if after else ""
        score = 0
        if _ends_with_cue(before, _DEST_CUES):  # "joins OpenAI"
            score += 3
        if first_after in _HIRE_CUES:  # "Anthropic hires …" — the hirer is the destination
            score += 3
        if _ends_with_cue(before, _ORIGIN_CUES):  # "former OpenAI", "leaving OpenAI"
            score -= 3
        # tiebreak: a destination usually trails the origin in a headline
        rank = (score, idx)
        if best_rank is None or rank > best_rank:
            best_rank, best_key = rank, key
    # A lab with no POSITIVE destination signal is not a destination: net-negative
    # = named only as an origin ("leaving OpenAI"); zero = mentioned with no cue at
    # all (a title-initial origin like "DeepSeek researcher X … left" — the bare-
    # departure case detect_departure owns). Only a positive cue makes a destination.
    if best_rank is not None and best_rank[0] <= 0:
        return None
    return best_key


# Departure cues: a register person LEAVING, with no destination named. This is
# the gap detect_leads (needs a destination) and detect_founding (needs a founding
# verb) both miss — the "X rumored to have left Lab" chatter that is the earliest
# trace of a flight before the destination is known.
_DEPARTURE_CUES = (
    "leaves", "leaving", "left", "departs", "departing", "departed",
    "resigns", "resigned", "resignation", "quits", "quit", "steps down",
    "stepping down", "stepped down", "exits", "out at",
)
DEPARTED = "departed"  # placeholder destination; the verifier resolves where they went


def detect_departure(items: list[NewsItem], register_names: list[str]) -> list[NewsLead]:
    """Departure-to-UNKNOWN leads: a register person in the title + a departure
    cue + NO destination lab (else detect_leads already owns it). to_org=DEPARTED
    (the destination is by definition unknown); the pipeline sets from_org from
    the register. One lead per person. Rumor tier by construction — a flight
    signal, not a confirmed move."""
    folded = {name: _fold(name).strip() for name in register_names}
    seen: set[str] = set()
    out: list[NewsLead] = []
    for it in items:
        ft = _fold(it.title)
        if not any(cue in ft for cue in _DEPARTURE_CUES):
            continue
        if _destination_lab(ft) is not None:
            continue  # a named destination -> detect_leads' territory, not a bare departure
        for name, fname in folded.items():
            person = normalize_person(name)
            if fname and f" {fname} " in ft and person not in seen:
                seen.add(person)
                out.append(NewsLead(person, DEPARTED, it.title, it.link, it.published))
    return out


def detect_leads(items: list[NewsItem], register_names: list[str]) -> list[NewsLead]:
    """Register-gated move leads: a headline naming a register person, a move cue,
    and a destination lab. One lead per (person, to_org, link)."""
    # match on the title-safe fold of BOTH the title and each register name (no
    # surname swap on either side, so news order "First Last" meets the canonical);
    # the stored lead.person is still the canonical register key (record_lead
    # re-normalizes anyway).
    folded = {name: _fold(name).strip() for name in register_names}
    seen: set[tuple[str, str]] = set()
    out: list[NewsLead] = []
    for it in items:
        ft = _fold(it.title)
        if not any(cue in ft for cue in _MOVE_CUES):
            continue
        to_org = _destination_lab(ft)
        if to_org is None:
            continue
        for name, fname in folded.items():
            person = normalize_person(name)
            if fname and f" {fname} " in ft and (person, to_org) not in seen:
                seen.add((person, to_org))
                out.append(NewsLead(person, to_org, it.title, it.link, it.published))
    return out
