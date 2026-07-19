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


# --- first-person move announcements (the freshest move evidence there is) -----

# Join cues: first-person, present/near-past — "excited to join Anthropic".
_JOIN_CUES = (
    "excited to join", "thrilled to join", "happy to join", "i'm joining",
    "i am joining", "i've joined", "i have joined", "joining the team at",
)
# Departure cues — a destination-less departure is still a first-class event (the
# miss that motivated these: an xAI co-founder's "I resigned from xAI today" post
# sat in pulled data undetected). For 'leave', the org after the cue is the ORIGIN.
_LEAVE_CUES = (
    "i resigned", "i've resigned", "i'm leaving", "i am leaving", "i left",
    "my last day at", "i'm stepping down", "stepping down from", "i'm departing",
    "wrapping up my time at", "after an incredible journey at",
)
# Founding cues: "starting a new company", "we founded …".
_FOUND_CUES = (
    "i'm starting", "i am starting", "we're starting", "we are starting",
    "i'm building", "we're building", "i founded", "we founded", "i'm founding",
    "co-founding", "cofounding", "starting a new company", "my new company",
    "our new company",
)
# The org after a cue: an @handle or a short org-shaped phrase. Allows a leading
# 'from/at' (leave cues) and lowercase-first org names (xAI): a token counts as
# org-shaped if it carries ANY capital letter.
_ORG_AFTER = re.compile(
    r"^\s*(?:from\s+|at\s+)?(?:the\s+)?"
    r"(@\w+|(?:[\w&.'-]*[A-Z][\w&.'-]*(?:\s|$)){1,4})"
)


def detect_self_move(text: str) -> tuple[str, str | None] | None:
    """(kind, org) for a first-person move announcement in a post; kind is
    'join' | 'found' | 'leave'. org is the @handle / org-shaped phrase right
    after the cue — the DESTINATION for join/found, the ORIGIN for leave — or
    None. None when the post isn't a move announcement. Precision-first: cue
    lists are deliberately narrow — this feeds the rumor tier (unverified
    leads), so a miss is recoverable, a flood is not."""
    low = text.lower()
    for cues, kind in ((_JOIN_CUES, "join"), (_FOUND_CUES, "found"), (_LEAVE_CUES, "leave")):
        for cue in cues:
            idx = low.find(cue)
            if idx < 0:
                continue
            after = text[idx + len(cue):]
            m = _ORG_AFTER.match(after)
            org = m.group(1).strip().rstrip(".,;:!?") if m else None
            return kind, org or None
    return None
