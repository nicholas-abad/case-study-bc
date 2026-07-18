"""[PURE] Extract X handles from page text — self-asserted links on pages we fetch.

Handles are pulled ONLY from x.com / twitter.com URLs (a link on someone's own
site / blog byline is self-asserted → high-confidence, namesake-safe), never from
bare @mentions (noisy: @ appears in emails, addressing others, etc.). Reserved
site paths (/share, /intent, /home, /i/…, /hashtag/…) are filtered so a generic
"share on X" button never becomes a handle.

Reusable across any lane that has page HTML/text (blog bylines, personal sites,
archived pages). X handles are ≤15 chars, [A-Za-z0-9_].
"""

from __future__ import annotations

import re

_X_URL = re.compile(
    r"(?:https?://)?(?:www\.|mobile\.)?(?:x|twitter)\.com/(@?[A-Za-z0-9_]{1,15})(?:[/?#\s\"'<)]|$)",
    re.IGNORECASE,
)
# non-account first path segments on x.com/twitter.com
_RESERVED = frozenset({
    "share", "intent", "home", "i", "hashtag", "search", "status", "explore",
    "notifications", "messages", "settings", "login", "signup", "about", "tos",
    "privacy", "compose", "share-article", "widgets", "help",
})


def extract_x_handles(text: str) -> list[str]:
    """Ordered, de-duplicated lowercased X handles found in URLs within `text`.
    Empty if none — a page with no self-linked X account yields nothing, cleanly."""
    out: list[str] = []
    seen: set[str] = set()
    for m in _X_URL.finditer(text or ""):
        handle = m.group(1).lstrip("@").lower()
        if handle and handle not in _RESERVED and handle not in seen:
            seen.add(handle)
            out.append(handle)
    return out
