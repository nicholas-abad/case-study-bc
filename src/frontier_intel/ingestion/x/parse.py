"""[PURE] X API v2 user-lookup response parsing -> visibility metrics.

The X (Twitter) signal is VISIBILITY, not contribution — for AI researchers,
follower reach + engagement is where reputation lives. It feeds a SEPARATE
visibility axis, never the contribution score (which deliberately measures lab
work, not fame). This turns a GET /2/users/by response into per-handle metrics;
the paid HTTP call lives in client.py.

Data provenance: the official, LICENSED X API (pay-per-use) — NOT scraping. That
is the whole point: scraping X violates ToS (our long-standing gap); the paid API
is the compliant door, same logic as PDL for employment data.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class XProfile:
    handle: str  # lowercased username (no '@')
    user_id: str | None
    name: str | None
    followers: int | None
    following: int | None
    tweets: int | None
    listed: int | None  # # of public lists — a strong curation/authority proxy
    verified: bool


def parse_users(resp: dict) -> list[XProfile]:
    """XProfiles from a users/by response `data[]`. Handles missing metrics and
    the `errors[]` block (not-found / suspended handles) gracefully — a bad handle
    yields no profile, never a crash."""
    out: list[XProfile] = []
    for u in resp.get("data") or []:
        if not isinstance(u, dict):
            continue
        m = u.get("public_metrics") or {}
        handle = (u.get("username") or "").strip().lstrip("@").lower()
        if not handle:
            continue
        out.append(
            XProfile(
                handle=handle,
                user_id=u.get("id"),
                name=u.get("name"),
                followers=m.get("followers_count"),
                following=m.get("following_count"),
                tweets=m.get("tweet_count"),
                listed=m.get("listed_count"),
                verified=bool(u.get("verified", False)),
            )
        )
    return out


def not_found(resp: dict) -> list[str]:
    """Handles the API couldn't resolve (errors[].value) — reported, never silent."""
    return [
        e.get("value", "")
        for e in (resp.get("errors") or [])
        if isinstance(e, dict) and e.get("value")
    ]


@dataclass(frozen=True)
class XPost:
    post_id: str
    text: str
    created_at: str | None  # ISO8601 from the API
    likes: int | None
    reposts: int | None


def parse_posts(resp: dict) -> list[XPost]:
    """XPosts from a users/{id}/tweets response `data[]`. This is CONTENT (org
    announcements -> the extraction layer), unlike parse_users' metrics."""
    out: list[XPost] = []
    for t in resp.get("data") or []:
        if not isinstance(t, dict) or not t.get("id") or not t.get("text"):
            continue
        m = t.get("public_metrics") or {}
        out.append(
            XPost(
                post_id=str(t["id"]),
                text=t["text"],
                created_at=t.get("created_at"),
                likes=m.get("like_count"),
                reposts=m.get("retweet_count"),
            )
        )
    return out
