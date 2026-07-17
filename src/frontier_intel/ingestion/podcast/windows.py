"""[PURE] Build the text windows the transcript LLM pass reads.

The layer-2 discipline (spend scales with the specificity of the question): the
model never reads a 150k-char transcript at ingest. A free string-scan finds the
spans that could answer our two standing questions — WHO is this person here
(host/guest/mentioned) and DID ANYONE MOVE — and only those spans are sent:

  * one window around the FIRST mention of each register-matched name (intros are
    where hosts state who the guest is and their affiliation);
  * one window around every co-occurrence of a matched name with a move verb.

THREE HARD BOUNDS, because merging alone is not a bound (review: a speaker-
labelled transcript where the guest's full name prefixes every turn coalesced
into ONE 23k-char window — the full transcript by the back door):
  * a merged window never exceeds MAX_SPAN_CHARS (merge splits instead of
    growing unboundedly);
  * at most MAX_WINDOWS windows, with MOVE-VERB windows prioritized over plain
    first-mention windows when truncating (moves are the higher-value signal);
  * total sent text never exceeds MAX_TOTAL_CHARS.
stdlib only.
"""

from __future__ import annotations

import re

from frontier_intel.ingestion.podcast.parse import _flatten

WINDOW_RADIUS = 500  # chars either side of a hit
MAX_SPAN_CHARS = 1_600  # a single (merged) window never exceeds this
MAX_WINDOWS = 6  # per episode
MAX_TOTAL_CHARS = 6_000  # hard per-episode budget of text actually sent
MOVE_VERBS = (
    "left",
    "leave",
    "leaving",
    "joined",
    "joining",
    "founded",
    "founding",
    "co-founded",
    "cofounded",
    "started",
    "departed",
    "departing",
    "moved to",
    "moving to",
    "now at",
    "quit",
)
_MOVE_RE = re.compile(r"\b(" + "|".join(re.escape(v) for v in MOVE_VERBS) + r")\b", re.IGNORECASE)


def _name_positions(flat_text: str, flat_name: str) -> list[int]:
    out, start = [], 0
    needle = flat_name.strip()
    while True:
        i = flat_text.find(f" {needle} ", start)
        if i < 0:
            return out
        out.append(i + 1)
        start = i + 1


def _merge_capped(spans: list[tuple[int, int]], max_span: int) -> list[tuple[int, int]]:
    """Overlap-merge, but a span never grows beyond max_span — an overlapping
    hit that would exceed the cap starts a NEW span after the previous end
    (dropping the already-covered overlap) instead of inflating the old one."""
    merged: list[tuple[int, int]] = []
    for a, b in sorted(spans):
        b = min(b, a + max_span)
        if merged and a <= merged[-1][1]:
            pa, pb = merged[-1]
            if max(b, pb) - pa <= max_span:
                merged[-1] = (pa, max(pb, b))
            elif b > pb:
                na = pb
                merged.append((na, min(b, na + max_span)))
        else:
            merged.append((a, b))
    return merged


def build_windows(transcript: str, matched_names: list[str]) -> list[str]:
    """Windows worth an LLM's attention: width-capped, move-prioritized,
    count- and total-capped, returned in document order.

    NB the offsets are computed on the FLATTENED text and applied to it too —
    the model reads flattened prose (lowercase, accents folded, punctuation as
    spaces), so quotes it returns verify against these windows directly and
    against the stored raw transcript after re-flattening."""
    flat = _flatten(transcript)
    spans: list[tuple[int, int]] = []
    for name in matched_names:
        needle = _flatten(name).strip()
        positions = _name_positions(flat, needle)
        if not positions:
            continue
        spans.append((max(0, positions[0] - WINDOW_RADIUS), positions[0] + WINDOW_RADIUS))
        for pos in positions:
            lo, hi = max(0, pos - WINDOW_RADIUS), pos + WINDOW_RADIUS
            if _MOVE_RE.search(flat[lo:hi]):
                spans.append((lo, hi))
    merged = _merge_capped(spans, MAX_SPAN_CHARS)
    # prioritize move-verb windows when truncating (stable within each class)
    ranked = sorted(
        merged, key=lambda ab: (0 if _MOVE_RE.search(flat[ab[0] : ab[1]]) else 1, ab[0])
    )
    picked: list[tuple[int, int]] = []
    total = 0
    for a, b in ranked:
        if len(picked) >= MAX_WINDOWS or total + (b - a) > MAX_TOTAL_CHARS:
            continue
        picked.append((a, b))
        total += b - a
    return [flat[a:b].strip() for a, b in sorted(picked)]
