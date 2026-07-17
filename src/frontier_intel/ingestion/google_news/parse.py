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
_MOVE_CUES = (
    "joins", "joined", "to join", "will join", "joining",
    "leaves", "leaving", "left", "departs", "departing", "exits", "exit",
    "hires", "hired", "poaches", "poached", "recruits", "recruited",
    "founded", "founding", "co-founded", "co-founds", "launches", "starts",
    "moves to", "jumps to", "defects",
)
# A lab right AFTER one of these is the DESTINATION ("joins OpenAI", "for OpenAI").
_DEST_CUES = (
    "to join", "joins", "joined", "will join", "joining", "for", "to", "at",
    "founds", "founded", "founding", "co-founded", "co-founds", "launches", "starts",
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


def _flat(text: str) -> str:
    return " " + _NON_ALNUM.sub(" ", normalize_person(text)).strip() + " "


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
        if any(before.endswith(c) for c in _DEST_CUES):  # "joins OpenAI"
            score += 3
        if first_after in _HIRE_CUES:  # "Anthropic hires …" — the hirer is the destination
            score += 3
        if any(before.endswith(c) for c in _ORIGIN_CUES):  # "former OpenAI", "leaving OpenAI"
            score -= 3
        # tiebreak: a destination usually trails the origin in a headline
        rank = (score, idx)
        if best_rank is None or rank > best_rank:
            best_rank, best_key = rank, key
    # a lab mentioned ONLY as an origin (net-negative score) is not a destination
    if best_rank is not None and best_rank[0] < 0:
        return None
    return best_key


def detect_leads(items: list[NewsItem], register_names: list[str]) -> list[NewsLead]:
    """Register-gated move leads: a headline naming a register person, a move cue,
    and a destination lab. One lead per (person, to_org, link)."""
    norm_names = {normalize_person(n): n for n in register_names}
    seen: set[tuple[str, str]] = set()
    out: list[NewsLead] = []
    for it in items:
        ft = _flat(it.title)
        if not any(cue in ft for cue in _MOVE_CUES):
            continue
        to_org = _destination_lab(ft)
        if to_org is None:
            continue
        for nkey in norm_names:
            if f" {nkey} " in ft and (nkey, to_org) not in seen:
                seen.add((nkey, to_org))
                out.append(NewsLead(nkey, to_org, it.title, it.link, it.published))
    return out
