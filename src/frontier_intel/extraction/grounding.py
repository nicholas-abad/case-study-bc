"""[PURE] Span grounding: does the model's quote exist in the canonical text?

Hallucination control for claim extraction. Both sides pass through
match_normalize (the ONLY tolerated difference class: whitespace/quote/dash
drift), then:

  exact substring  -> grounded, with offsets into the canonical doc
  high-similarity  -> rejected as NEAR_MISS (matcher/normalizer artifact,
                      reported separately so it can't masquerade as model
                      honesty or dishonesty — review fix M4)
  otherwise        -> rejected as HALLUCINATED

Offsets are computed on the match-normalized canonical text and stored with
the doc hash, so provenance survives re-normalization.
"""

from __future__ import annotations

from dataclasses import dataclass
from difflib import SequenceMatcher

from frontier_intel.extraction.normalize import match_normalize

NEAR_MISS_RATIO = 0.85  # difflib ratio above this = near-miss, not hallucination
MIN_SPAN_CHARS = 15  # shorter quotes match too easily to mean anything

HALLUCINATED = "hallucinated"
NEAR_MISS = "near_miss"
NO_SPAN = "no_span"


@dataclass(frozen=True)
class GroundingResult:
    grounded: bool
    reject_reason: str | None  # None iff grounded
    span_start: int | None  # offsets into match_normalize(canonical_text)
    span_end: int | None


def _best_window_ratio(span: str, doc: str) -> float:
    """Max similarity of `span` against same-length windows of `doc`.

    difflib against the whole doc dilutes the ratio; comparing against
    span-sized windows anchored at plausible starts keeps it meaningful.
    """
    n = len(span)
    if n == 0 or len(doc) < n:
        return SequenceMatcher(None, span, doc).ratio()
    anchor = span[: min(12, n)]
    best = 0.0
    start = 0
    while True:
        pos = doc.find(anchor[:6], start)
        if pos == -1:
            break
        # span-length window (drift replaces words) and a slightly longer one
        # (drift inserts words); a much longer window would dilute the ratio.
        for extra in (0, 12):
            window = doc[pos : pos + n + extra]
            best = max(best, SequenceMatcher(None, span, window).ratio())
        start = pos + 1
        if best > 0.99:
            break
    return best


def ground_span(span_text: str, canonical_text: str) -> GroundingResult:
    span = match_normalize(span_text)
    doc = match_normalize(canonical_text)
    if len(span) < MIN_SPAN_CHARS:
        return GroundingResult(False, NO_SPAN, None, None)
    pos = doc.find(span)
    if pos != -1:
        return GroundingResult(True, None, pos, pos + len(span))
    ratio = _best_window_ratio(span, doc)
    if ratio >= NEAR_MISS_RATIO:
        return GroundingResult(False, NEAR_MISS, None, None)
    return GroundingResult(False, HALLUCINATED, None, None)
