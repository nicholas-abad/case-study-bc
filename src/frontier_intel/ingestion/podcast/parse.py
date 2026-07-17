"""[PURE] Parse a podcast RSS feed into episodes; match register names in titles.

Podcasting is an open-RSS medium — Apple/Spotify are directories over publisher-
hosted feeds, so one GET per show returns full metadata + the audio enclosure
(often the complete archive: Lex 499 episodes). Substack-hosted shows (Dwarkesh,
Latent Space) additionally carry the FULL speaker-labeled transcript inline in
<content:encoded> — detected here by size, stored as a flag (the text itself is
layer-3 material, read on demand).

The register-gated prefilter lives here too: an episode is people-relevant iff a
register entity's canonical name appears in its title (measured ~2% of episodes;
this is also the shortlist for the windowed LLM transcript pass). Match-don't-
create: names are matched against the register, never minted. stdlib only.
"""

from __future__ import annotations

import re
import unicodedata
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from email.utils import parsedate_to_datetime
from functools import cache

from frontier_intel.registry.resolution import normalize_person

CONTENT_ENCODED = "{http://purl.org/rss/1.0/modules/content/}encoded"
# Inline transcript detector: interview transcripts run 100k+ chars; show notes and
# essay posts sit far below. 20k is the measured separator (smoke, 2026-07-16).
TRANSCRIPT_MIN_CHARS = 20_000


@dataclass(frozen=True)
class Episode:
    show: str
    title: str
    natural_key: str  # guid > link > audio_url — Megaphone feeds REUSE one <link>
    #                   across items, so the guid is the only per-episode identity
    url: str | None  # episode link (display; may be shared across episodes)
    published: str | None  # raw feed date string
    audio_url: str | None
    transcript_available: bool


def _iso_date(raw: str | None) -> str | None:
    """RFC-2822 pubDate -> ISO-8601 so recency ORDER BY works (raw strings sort
    by weekday name — review). Unparseable dates fall back to the raw string."""
    if not raw:
        return None
    try:
        return parsedate_to_datetime(raw).strftime("%Y-%m-%dT%H:%M:%SZ")
    except (TypeError, ValueError):
        return raw


def parse_podcast_feed(xml_text: str, *, show: str, require_audio: bool = True) -> list[Episode]:
    """RSS 2.0 → episodes (Atom feeds yield [] here and trip the pipeline's yield
    floor — all 8 curated shows are RSS; add an <entry> branch if one migrates).
    `require_audio` drops enclosure-less items (e.g. Latent Space's text-only
    [AINews] posts sharing the feed). [] on malformed XML."""
    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError:
        return []
    episodes: list[Episode] = []
    for item in root.iter("item"):
        title = (item.findtext("title") or "").strip()
        url = (item.findtext("link") or "").strip()
        guid = (item.findtext("guid") or "").strip()
        enclosure = item.find("enclosure")
        audio_url = enclosure.attrib.get("url") if enclosure is not None else None
        if require_audio and not audio_url:
            continue
        natural_key = guid or url or audio_url
        if not natural_key:
            continue
        enc = item.find(CONTENT_ENCODED)
        inline_len = len(enc.text or "") if enc is not None else 0
        episodes.append(
            Episode(
                show=show,
                title=title,
                natural_key=natural_key,
                url=url or None,
                published=_iso_date((item.findtext("pubDate") or "").strip() or None),
                audio_url=audio_url,
                transcript_available=inline_len >= TRANSCRIPT_MIN_CHARS,
            )
        )
    return episodes


_NON_ALNUM = re.compile(r"[^a-z0-9]+")


@cache
def _flatten_name(name: str) -> str | None:
    """Cached needle for a register name (None = unusable single-token name).
    The register is scanned against EVERY title (1.4k names x thousands of
    episodes) — caching the name side turns millions of regex passes into one
    per name."""
    n = normalize_person(name)
    if len(n.split()) < 2:
        return None
    return _flatten(n)


def _flatten(text: str) -> str:
    """Lowercase, fold accents (NFD, drop combining marks), strip everything
    non-alphanumeric to single spaces — applied to BOTH sides so 'Jean-Baptiste'
    meets 'jean-baptiste' at 'jean baptiste' and the ASCII-spelled title
    'Francois Chollet' meets the accented register name 'françois chollet'
    (normalize_person preserves accents; titles routinely drop them — review)."""
    text = unicodedata.normalize("NFD", text.lower())
    text = "".join(c for c in text if unicodedata.category(c) != "Mn")
    return " " + _NON_ALNUM.sub(" ", text).strip() + " "


def match_register_names(title: str, canonical_names: list[str]) -> list[str]:
    """Register names appearing in an episode title, word-boundary-ish (the name
    must sit between non-alphanumeric boundaries — 'sam altman' must not match
    inside 'balsam altmann'). Only FULL canonical names (>= 2 tokens) are
    considered: single tokens ('sam') would be noise."""
    hay = _flatten(title)
    out: list[str] = []
    for name in canonical_names:
        needle = _flatten_name(name)
        if needle is not None and needle in hay:
            out.append(normalize_person(name))
    return out
