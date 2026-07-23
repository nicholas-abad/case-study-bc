"""Reddit search client — the OFFICIAL OAuth API (oauth.reddit.com).

Reddit hard-403s anonymous `.json` reads from datacenter IPs (verified), so this
uses app-only OAuth (client_credentials), the ToS-sanctioned path. Set
REDDIT_CLIENT_ID + REDDIT_CLIENT_SECRET (a free "script" app) in .env. With no
creds — or if the token/search call errors — `search` returns None, exactly like
HNClient, so the pipeline records an error and moves on rather than raising.

Deliberately read-only + low-volume (one search per probed person, throttled).
"""

from __future__ import annotations

import logging
import os
import time

import httpx

logger = logging.getLogger(__name__)

_TOKEN_URL = "https://www.reddit.com/api/v1/access_token"
_API = "https://oauth.reddit.com"
_UA = "frontier-intel-research/0.1 (move-chatter rumor probe; low-volume, read-only)"
_MIN_INTERVAL_S = 1.1  # polite throttle (Reddit asks <= 60 req/min for OAuth)


class RedditClient:
    def __init__(self) -> None:
        self._token: str | None = None
        self._client = httpx.Client(timeout=20, headers={"User-Agent": _UA})
        self._last = 0.0

    def _throttle(self) -> None:
        wait = _MIN_INTERVAL_S - (time.monotonic() - self._last)
        if wait > 0:
            time.sleep(wait)
        self._last = time.monotonic()

    def _auth(self) -> str | None:
        if self._token:
            return self._token
        cid, secret = os.environ.get("REDDIT_CLIENT_ID"), os.environ.get("REDDIT_CLIENT_SECRET")
        if not cid or not secret:
            logger.warning("reddit: no REDDIT_CLIENT_ID/SECRET in env — search unavailable")
            return None
        try:
            r = self._client.post(
                _TOKEN_URL,
                data={"grant_type": "client_credentials"},
                auth=(cid, secret),
            )
            r.raise_for_status()
            self._token = r.json().get("access_token")
        except (httpx.HTTPError, ValueError) as exc:
            logger.warning("reddit: token fetch failed (%s)", type(exc).__name__)
            return None
        return self._token

    def search(
        self, query: str, *, subreddit: str = "LocalLLaMA", limit: int = 15
    ) -> list[dict] | None:
        """Search a subreddit; returns raw post dicts (title/permalink/score/…) or
        None on auth/HTTP failure (caller counts it as an error, like HNClient)."""
        token = self._auth()
        if not token:
            return None
        self._throttle()
        try:
            r = self._client.get(
                f"{_API}/r/{subreddit}/search",
                params={"q": query, "restrict_sr": 1, "sort": "relevance", "limit": limit},
                headers={"Authorization": f"bearer {token}"},
            )
            r.raise_for_status()
            return [c.get("data", {}) for c in r.json().get("data", {}).get("children", [])]
        except (httpx.HTTPError, ValueError) as exc:
            logger.warning("reddit: search %r failed (%s)", query, type(exc).__name__)
            return None

    def close(self) -> None:
        self._client.close()
