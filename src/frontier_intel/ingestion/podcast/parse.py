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
import xml.etree.ElementTree as ET
from dataclasses import dataclass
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
    url: str
    published: str | None  # raw feed date string
    audio_url: str | None
    transcript_available: bool


def parse_podcast_feed(xml_text: str, *, show: str, require_audio: bool = True) -> list[Episode]:
    """RSS → episodes. `require_audio` drops enclosure-less items (e.g. Latent
    Space's text-only [AINews] posts sharing the feed). [] on malformed XML."""
    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError:
        return []
    episodes: list[Episode] = []
    for item in root.iter("item"):
        title = (item.findtext("title") or "").strip()
        url = (item.findtext("link") or "").strip()
        enclosure = item.find("enclosure")
        audio_url = enclosure.attrib.get("url") if enclosure is not None else None
        if require_audio and not audio_url:
            continue
        if not url and not audio_url:
            continue
        enc = item.find(CONTENT_ENCODED)
        inline_len = len(enc.text or "") if enc is not None else 0
        episodes.append(
            Episode(
                show=show,
                title=title,
                url=url or audio_url,
                published=(item.findtext("pubDate") or "").strip() or None,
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
    """Lowercase, strip everything non-alphanumeric to single spaces — applied to
    BOTH sides so 'Jean-Baptiste' (title) and 'jean-baptiste' (name) meet at
    'jean baptiste'."""
    return " " + _NON_ALNUM.sub(" ", text.lower()).strip() + " "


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
