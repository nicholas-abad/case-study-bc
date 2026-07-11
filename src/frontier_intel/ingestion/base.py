"""Source adapter protocol + yield-floor alerting.

Every ingestion source implements SourceAdapter. The yield floor guards the
deadliest silent failure: a source that returns zero items because its
endpoint changed shape must ALERT, not masquerade as a quiet day.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Protocol

logger = logging.getLogger(__name__)

# Costliness hierarchy for the corroboration gate: cheap signals (chatter)
# may only AMPLIFY a burst; costly signals (working code) can anchor one.
# Single source of truth — upsert_signal() refuses sources not listed here,
# so a new adapter cannot silently enter the gate untiered.
SOURCE_TIERS: dict[str, str] = {
    "hn": "cheap",
    "hf_papers": "cheap",
    "bluesky": "cheap",  # future
    "github_impl": "costly",  # future: repos implementing a paper
}


@dataclass(frozen=True)
class IngestResult:
    source: str
    items_seen: int  # items the source returned
    items_new: int  # items not previously ingested (natural-key misses)
    errors: int


class SourceAdapter(Protocol):
    """A scheduled pull from one source."""

    name: str
    expected_yield_floor: int  # below this, the adapter is presumed broken

    def ingest(self) -> IngestResult: ...


def check_yield_floor(result: IngestResult, floor: int) -> bool:
    """Return True if healthy; log an alert-level message if not.

    Alerts route to a delivery channel in a later branch; for now the
    contract is: zero-or-low yield is an ERROR, never silence.
    """
    if result.items_seen < floor:
        logger.error(
            "YIELD FLOOR VIOLATION source=%s seen=%d floor=%d — "
            "endpoint may have changed shape; do NOT interpret as a quiet day",
            result.source,
            result.items_seen,
            floor,
        )
        return False
    return True
