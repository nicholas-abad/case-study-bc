"""[PURE] Wayback-snapshot parsing — recover rosters from pages now gone/changed.

The xAI case: x.ai no longer publishes its team, but the 2023 founding /about
snapshot lists every founder as a `class=team-member` anchor carrying the name
AND an X handle in the href. This turns that archived markup into (name, handle)
pairs — the only free way to populate xAI, a lab invisible to every other source.

Pure HTML/string work; the archived-page fetch lives in client.py. Handles are a
free identity bonus from xAI's OWN page (we never scrape X itself).
"""

from __future__ import annotations

import re
from dataclasses import dataclass

# <a class=team-member href=…x.com/ibab_ml…> <img alt="Igor Babuschkin"…> Igor Babuschkin </a>
_MEMBER = re.compile(
    r'<a[^>]*class=["\']?team-member[^>]*href=["\']?([^"\'\s>]+)[^>]*>(.*?)</a>',
    re.DOTALL | re.IGNORECASE,
)
_ALT = re.compile(r'alt=["\']([^"\']+)["\']')
_TAG = re.compile(r"<[^>]+>")
_WS = re.compile(r"\s+")
_X_HANDLE = re.compile(r"(?:x|twitter)\.com/([A-Za-z0-9_]+)", re.IGNORECASE)


@dataclass(frozen=True)
class TeamMember:
    name: str
    x_handle: str | None  # e.g. "ibab_ml" (from the page's own link), or None


def parse_team_members(html: str) -> list[TeamMember]:
    """(name, x_handle) for each team-member anchor. Name prefers the <img alt>
    (clean) and falls back to the anchor's visible text; handle from the href."""
    out: list[TeamMember] = []
    seen: set[str] = set()
    for href, inner in _MEMBER.findall(html):
        alt = _ALT.search(inner)
        name = (alt.group(1) if alt else _WS.sub(" ", _TAG.sub(" ", inner))).strip()
        if not name or name in seen:
            continue
        seen.add(name)
        h = _X_HANDLE.search(href)
        out.append(TeamMember(name=name, x_handle=h.group(1) if h else None))
    return out
