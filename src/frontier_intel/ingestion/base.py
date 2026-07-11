"""Source adapter protocol + yield-floor alerting.

Every ingestion source implements SourceAdapter. The yield floor guards the
deadliest silent failure: a source that returns zero items because its
endpoint changed shape must ALERT, not masquerade as a quiet day.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Protocol

# Re-exported from storage (its true home — keeps dependency direction
# ingestion -> storage) so adapters can import it from either layer.
from frontier_intel.storage.queries import SOURCE_TIERS  # noqa: F401  (re-export)

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class IngestResult:
    """Per-run ingest accounting.

    UNITS ARE PER-SOURCE: items_seen counts what the source returned (arXiv:
    papers; HN: hits; HF: featured entries), while items_new counts newly
    inserted rows in the source's primary table (signals rows for HN/HF) —
    one HN post linking two papers legitimately yields new > seen. Never
    compare these fields across sources or compute cross-source ratios.
    """

    source: str
    items_seen: int  # items the source returned (per-source unit)
    items_new: int  # newly inserted rows (per-source unit)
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
