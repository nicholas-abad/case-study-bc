"""OpenRouter usage ingestion -> model_usage (append-only time-series).

Reconstructs ~2.5 years of per-model adoption from three sources into one dated
series:
  1. live  — the frontend rankings API (view=month), current standing;
  2. wayback_api  — archived API JSON snapshots (~2026+), each a short dated series;
  3. wayback_page — archived /rankings page snapshots (2023-early-2026), which
     embedded a ~year-long dated series server-side before the page went client-
     rendered.

Every row carries its own observed_date. The raw metric changes across the 2026
seam (page ~= daily tokens; API month ~= trailing-30d), so downstream adoption
scoring ranks CROSS-SECTIONALLY PER DATE (percentile), which is invariant to that
scale change — see registry/adoption.py. Idempotent: PK (model_slug, observed_date,
view), so re-ingest refreshes in place.
"""

from __future__ import annotations

import logging
import sqlite3
from datetime import UTC, datetime
from urllib.parse import parse_qs, urlparse

from frontier_intel.ingestion.base import IngestResult
from frontier_intel.ingestion.openrouter.client import (
    API_BASE_URL,
    PAGE_URL,
    OpenRouterClient,
)
from frontier_intel.ingestion.openrouter.parse import (
    UsageRow,
    parse_api_json,
    parse_snapshot,
)
from frontier_intel.ingestion.wayback.client import WaybackClient

logger = logging.getLogger(__name__)
SOURCE = "openrouter"

_UPSERT = """
INSERT INTO model_usage
    (model_slug, canonical_key, lab_key, observed_date, view,
     prompt_tokens, completion_tokens, requests, source, observed_at)
VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
ON CONFLICT(model_slug, observed_date, view) DO UPDATE SET
    prompt_tokens=excluded.prompt_tokens,
    completion_tokens=excluded.completion_tokens,
    requests=excluded.requests,
    canonical_key=excluded.canonical_key,
    lab_key=excluded.lab_key,
    source=excluded.source,
    observed_at=excluded.observed_at
"""


def _persist(conn: sqlite3.Connection, rows: list[UsageRow], source: str, now: str) -> int:
    """Upsert usage rows; returns count written (idempotent, so 'seen', not 'new')."""
    n = 0
    for r in rows:
        conn.execute(
            _UPSERT,
            (r.model_slug, r.canonical_key, r.lab_key, r.observed_date, r.view,
             r.prompt_tokens, r.completion_tokens, r.requests, source, now),
        )
        n += 1
    return n


def _view_of(url: str) -> str:
    """Pull ?view= from an archived API url; default 'month'."""
    q = parse_qs(urlparse(url).query)
    return (q.get("view") or ["month"])[0]


def _cdx_retry(wayback: WaybackClient, url: str, *, attempts: int = 3, **kw) -> list:
    """CDX with retry-on-empty: IA outages answer 200-with-empty-body (which the
    client maps to []) node-by-node, so a couple of retries often land on a
    healthy backend. Empty after all attempts = a real gap the caller reports."""
    for i in range(attempts):
        snaps = wayback.cdx(url, **kw)
        if snaps:
            return snaps
        logger.warning("openrouter: empty CDX for %s (attempt %d/%d)", url, i + 1, attempts)
    return []


def ingest(
    conn: sqlite3.Connection,
    *,
    client: OpenRouterClient | None = None,
    wayback: WaybackClient | None = None,
    deep: bool = True,
    views: tuple[str, ...] = ("month",),
    limit: int = 500,
) -> IngestResult:
    """Live + Wayback reconstruction into model_usage. `deep=False` skips the
    2.5-year page history (fast live-only refresh). Free (no LLM, no auth)."""
    own_client = client is None
    own_wb = wayback is None
    client = client or OpenRouterClient()
    wayback = wayback or WaybackClient()
    now = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    seen = new = errors = 0

    try:
        # 1. live current standing
        for view in views:
            text = client.fetch_rankings(view)
            if text is None:
                errors += 1
                continue
            rows = parse_api_json(text, view)
            seen += _persist(conn, rows, "live", now)
            conn.commit()

        # 2. recent history — archived API JSON snapshots (prefix-match the ?view= variants).
        # Both Wayback legs are deep-gated: --no-deep means LIVE ONLY (fast, IA-free).
        if deep:
            api_snaps = _cdx_retry(wayback, API_BASE_URL, match_type="prefix", limit=limit)
            if not api_snaps:
                # an expected-data GAP, not a quiet day (IA outages return empty gracefully)
                errors += 1
                logger.error("openrouter: CDX returned no API snapshots — history gap this run")
            for ts, original in api_snaps:
                view = _view_of(original)
                if view not in views:
                    continue
                text = wayback.snapshot(ts, original)
                if not text:
                    errors += 1
                    continue
                seen += _persist(conn, parse_api_json(text, view), "wayback_api", now)
                conn.commit()

        # 3. deep history — archived /rankings page snapshots (embedded RSC series)
        if deep:
            page_snaps = _cdx_retry(wayback, PAGE_URL, limit=limit)
            if not page_snaps:
                errors += 1
                logger.error("openrouter: CDX returned no page snapshots — deep gap this run")
            for ts, original in page_snaps:
                html = wayback.snapshot(ts, original)
                if not html:
                    errors += 1
                    continue
                # page-derived rows are tagged view='page' (page-default series, see module doc)
                seen += _persist(conn, parse_snapshot(html, "page"), "wayback_page", now)
                conn.commit()
    finally:
        if own_client:
            client.close()
        if own_wb:
            wayback.close()

    logger.info("openrouter: seen=%d errors=%d (deep=%s)", seen, errors, deep)
    return IngestResult(source=SOURCE, items_seen=seen, items_new=new, errors=errors)
