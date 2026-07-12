"""[PURE] Span grounding: does the model's quote exist in the canonical text?

Hallucination control for claim extraction. Both sides pass through the same
matching normalization (the ONLY tolerated difference class: whitespace/
quote/dash drift), then:

  exact substring  -> grounded, with offsets into the ORIGINAL canonical
                      text (review fix C1: matching happens in normalized
                      space, but the stored offsets are mapped back so that
                      read(payload_path)[span_start:span_end] — the document
                      source_doc_hash identifies — renders the real quote)
  high-similarity  -> rejected as NEAR_MISS (matcher/normalizer artifact,
                      reported separately so it can't masquerade as model
                      honesty or dishonesty — review fix M4)
  otherwise        -> rejected as HALLUCINATED

The matching normalization is deliberately map-preserving (1:1 character
translations + whitespace-run collapse, no NFKC): every normalized character
knows its source index. Canonical docs are NFKC'd at build time instead
(tasks.build_canonical_docs), so nothing is lost on the document side.
"""

from __future__ import annotations

from dataclasses import dataclass
from difflib import SequenceMatcher

NEAR_MISS_RATIO = 0.85  # difflib ratio above this = near-miss, not hallucination
MIN_SPAN_CHARS = 15  # shorter quotes match too easily to mean anything

HALLUCINATED = "hallucinated"
NEAR_MISS = "near_miss"
NO_SPAN = "no_span"

_TRANSLATE = {"“": '"', "”": '"', "‘": "'", "’": "'", "—": "-", "–": "-"}


def _map_normalize(text: str) -> tuple[str, list[int]]:
    """Matching normalization WITH a source-index map.

    Returns (normalized, idx) where idx[i] is the index in `text` of the
    character that produced normalized[i]. Whitespace runs collapse to one
    space mapped to the run's first character; leading/trailing runs drop.
    """
    out: list[str] = []
    idx: list[int] = []
    pending_ws: int | None = None
    for i, ch in enumerate(text):
        if ch.isspace():
            if pending_ws is None:
                pending_ws = i
            continue
        if pending_ws is not None and out:
            out.append(" ")
            idx.append(pending_ws)
        pending_ws = None
        out.append(_TRANSLATE.get(ch, ch))
        idx.append(i)
    return "".join(out), idx


def match_normalize(text: str) -> str:
    """Light normalization applied to BOTH sides at span-match time — the
    string half of _map_normalize, exposed for callers without offset needs."""
    return _map_normalize(text)[0]


@dataclass(frozen=True)
class GroundingResult:
    grounded: bool
    reject_reason: str | None  # None iff grounded
    span_start: int | None  # offsets into the ORIGINAL canonical text
    span_end: int | None


def _best_window_ratio(span: str, doc: str) -> float:
    """Max similarity of `span` against same-length windows of `doc`.

    difflib against the whole doc dilutes the ratio; comparing against
    span-sized windows anchored at plausible starts keeps it meaningful.
    Anchors are drawn from the span's head AND an interior slice, so drift
    in the first few characters doesn't blind the detector (review fix S4).
    """
    n = len(span)
    if n == 0 or len(doc) < n:
        return SequenceMatcher(None, span, doc).ratio()
    anchors = {span[:6], span[8:14]}
    best = 0.0
    for anchor in anchors:
        if len(anchor) < 4:
            continue
        start = 0
        while True:
            pos = doc.find(anchor, start)
            if pos == -1:
                break
            # window starts where the anchor was found, minus its offset in
            # the span (so interior anchors align the window correctly)
            w0 = max(0, pos - span.find(anchor))
            for extra in (0, 12):
                window = doc[w0 : w0 + n + extra]
                best = max(best, SequenceMatcher(None, span, window).ratio())
            start = pos + 1
            if best > 0.99:
                return best
    return best


def ground_span(span_text: str, canonical_text: str) -> GroundingResult:
    span = match_normalize(span_text)
    doc, idx = _map_normalize(canonical_text)
    if len(span) < MIN_SPAN_CHARS:
        return GroundingResult(False, NO_SPAN, None, None)
    pos = doc.find(span)
    if pos != -1:
        start = idx[pos]
        end = idx[pos + len(span) - 1] + 1
        return GroundingResult(True, None, start, end)
    ratio = _best_window_ratio(span, doc)
    if ratio >= NEAR_MISS_RATIO:
        return GroundingResult(False, NEAR_MISS, None, None)
    return GroundingResult(False, HALLUCINATED, None, None)
