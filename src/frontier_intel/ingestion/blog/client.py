"""[HTTP] Fetch a lab blog's RSS/Atom feed.

Blogs rarely advertise their feed URL uniformly, so given a blog base we probe a
short list of conventional feed paths and return the first response that looks like
a feed. Polite: a single client, a real UA, a small inter-request interval. No
parsing here — parse.py (pure) shapes whatever XML we return.
"""

from __future__ import annotations

import logging
import time

import httpx

logger = logging.getLogger(__name__)

USER_AGENT = "frontier-intel/0.1 (register discovery; polite; contact via repo)"

# Tried in order against a blog base; the first that returns feed-shaped XML wins.
FEED_SUFFIXES = ("/rss.xml", "/feed.xml", "/feed", "/rss", "/atom.xml", "/index.xml")


def _looks_like_feed(text: str) -> bool:
    """Feed-shaped = an actual <rss>/<feed> root tag in the first 400 chars — a
    mere '<?xml' + the word 'feed' (an XML error page) does not qualify."""
    head = text.lstrip()[:400].lower()
    return "<rss" in head or "<feed" in head


class BlogClient:
    def __init__(self, http: httpx.Client | None = None, min_interval: float = 0.3) -> None:
        self._http = http or httpx.Client(
            follow_redirects=True,
            timeout=12.0,
            headers={
                "User-Agent": USER_AGENT,
                "Accept": "application/rss+xml, application/atom+xml, application/xml, text/xml",
            },
        )
        self._min_interval = min_interval
        self._last = 0.0

    def _throttle(self) -> None:
        wait = self._min_interval - (time.monotonic() - self._last)
        if wait > 0:
            time.sleep(wait)
        self._last = time.monotonic()

    def _get(self, url: str, headers: dict | None = None) -> str | None:
        self._throttle()
        try:
            resp = self._http.get(url, headers=headers)
        except httpx.HTTPError as exc:
            logger.debug("blog: GET %s failed: %s", url, exc)
            return None
        if resp.status_code >= 400:
            return None
        return resp.text

    def fetch_feed(self, blog_or_feed_url: str, *, probe: bool = True) -> str | None:
        """Return feed XML. If the URL is already a feed it's used as-is; with
        `probe` (default), conventional suffixes are then tried — pass probe=False
        for EXACT feed URLs (the podcast lane) so a transient failure costs one
        request, not seven (review). None if nothing feed-shaped responds."""
        direct = self._get(blog_or_feed_url)
        if direct and _looks_like_feed(direct):
            return direct
        if not probe:
            logger.info("feed: %s returned nothing feed-shaped", blog_or_feed_url)
            return None
        base = blog_or_feed_url.rstrip("/")
        for suffix in FEED_SUFFIXES:
            text = self._get(base + suffix)
            if text and _looks_like_feed(text):
                logger.info("blog: feed for %s at %s", blog_or_feed_url, base + suffix)
                return text
        logger.info("blog: no feed found for %s (coverage gap)", blog_or_feed_url)
        return None

    def fetch_page(self, url: str, headers: dict | None = None) -> str | None:
        """Fetch a page's raw HTML (for feed-less blogs whose bylines live on the
        server-rendered post pages). `headers` overlays the client defaults —
        some sites (Meta) 400 without browser-shaped Sec-Fetch headers. None on
        error/4xx."""
        return self._get(url, headers=headers)

    def close(self) -> None:
        self._http.close()
