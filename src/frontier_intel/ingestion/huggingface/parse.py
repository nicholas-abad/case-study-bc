"""[PURE] Parse HuggingFace daily-papers pages into signals.

Contracts encoded here (live-probed):
  * TRAP: top-level publishedAt varies per item and is NOT the featured
    date — never read it. paper.submittedOnDailyAt equals the queried date
    for every item; a mismatch is logged as a WARNING (cheap shape-drift
    canary), not a skip.
  * Malformed entries and non-arXiv ids (HF also features model/dataset
    slugs) are skipped and counted — a bad entry never fails the day.
  * A paper repeated within a day collapses to one signal (last wins).
"""

from __future__ import annotations

import hashlib
import json
import logging
from datetime import date

from frontier_intel.ingestion.arxiv.resolve import BARE_NEW_ID, VALID_YYMM
from frontier_intel.storage.queries import Signal

logger = logging.getLogger(__name__)


def _is_count(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _extract(item: object) -> tuple[str, int, int] | None:
    """(versionless arxiv_id, upvotes, numComments), or None if malformed/non-arXiv."""
    if not isinstance(item, dict):
        return None
    paper = item.get("paper")
    if not isinstance(paper, dict):
        return None
    raw_id = paper.get("id")
    if not isinstance(raw_id, str):
        return None
    m = BARE_NEW_ID.match(raw_id.strip())
    if not m or not VALID_YYMM.match(m.group(1)):
        return None  # non-arXiv id (model/dataset slug) or garbage
    upvotes = paper.get("upvotes")
    comments = item.get("numComments")
    if not _is_count(upvotes) or not _is_count(comments):
        return None
    return m.group(1), upvotes, comments


def _items(page: bytes) -> list | None:
    try:
        data = json.loads(page)
    except (json.JSONDecodeError, UnicodeDecodeError):
        return None
    return data if isinstance(data, list) else None


def parse_day(pages: list[bytes], day: date) -> tuple[list[Signal], int]:
    """One Signal per featured paper. Returns (signals, skipped_count)."""
    day_iso = day.isoformat()
    by_paper: dict[str, Signal] = {}
    skipped = 0
    for page in pages:
        items = _items(page)
        if items is None:
            logger.warning("hf_papers unparseable page for %s — counted as one skip", day_iso)
            skipped += 1
            continue
        for item in items:
            extracted = _extract(item)
            if extracted is None:
                skipped += 1
                continue
            arxiv_id, upvotes, comments = extracted
            featured = item["paper"].get("submittedOnDailyAt")
            if not (isinstance(featured, str) and featured.startswith(day_iso)):
                logger.warning(
                    "hf_papers shape drift? submittedOnDailyAt=%r != queried day %s (id=%s)",
                    featured,
                    day_iso,
                    arxiv_id,
                )
            by_paper[arxiv_id] = Signal(  # repeat within a day: last wins
                source="hf_papers",
                external_id=day_iso,
                arxiv_id=arxiv_id,
                kind="feature",
                value=upvotes,
                comments=comments,
                event_at=f"{day_iso}T00:00:00Z",
                url=f"https://huggingface.co/papers/{arxiv_id}",
            )
    return list(by_paper.values()), skipped


def entry_count(pages: list[bytes]) -> int:
    """Entries the source returned (pre-skip, pre-dedup) — feeds items_seen."""
    return sum(len(items) for page in pages if (items := _items(page)) is not None)


def drift_hash(page: bytes) -> str:
    """Hash of the READ fields only: sorted (arxiv_id, upvotes, numComments) tuples.

    Hashing raw bytes would mint a new raw_items snapshot whenever volatile
    unread fields (ai_summary, githubStars, ...) wiggle; this hash changes
    only when data we actually consume changes.
    """
    items = _items(page) or []
    rows = sorted(e for e in (_extract(i) for i in items) if e is not None)
    return hashlib.sha256(json.dumps(rows).encode()).hexdigest()
