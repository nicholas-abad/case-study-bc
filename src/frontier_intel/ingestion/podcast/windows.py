"""[PURE] Build the text windows the transcript LLM pass reads.

The layer-2 discipline (spend scales with the specificity of the question): the
model never reads a 150k-char transcript at ingest. A free string-scan finds the
spans that could answer our two standing questions — WHO is this person here
(host/guest/mentioned) and DID ANYONE MOVE — and only those spans are sent:

  * one window around the FIRST mention of each register-matched name (intros are
    where hosts state who the guest is and their affiliation);
  * one window around every co-occurrence of a matched name with a move verb.

Windows are merged when they overlap and hard-capped, so an episode costs ~$0.01
instead of ~$0.15 for a full read — and every extracted claim quotes a span we
actually sent. stdlib only.
"""

from __future__ import annotations

import re

from frontier_intel.ingestion.podcast.parse import _flatten

WINDOW_RADIUS = 500  # chars either side of a hit
MAX_WINDOWS = 6  # per episode — keeps the call bounded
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


def _merge(spans: list[tuple[int, int]]) -> list[tuple[int, int]]:
    merged: list[tuple[int, int]] = []
    for a, b in sorted(spans):
        if merged and a <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(merged[-1][1], b))
        else:
            merged.append((a, b))
    return merged


def build_windows(transcript: str, matched_names: list[str]) -> list[str]:
    """Windows worth an LLM's attention, in document order, merged + capped.

    NB the offsets are computed on the FLATTENED text and applied to it too —
    the model reads flattened prose (lowercase, accents folded, punctuation as
    spaces). That is deliberate: quotes returned against these windows are for
    HUMAN verification against the stored raw transcript, and flattening keeps
    the name/verb scan and the sent text in one coordinate space."""
    flat = _flatten(transcript)
    spans: list[tuple[int, int]] = []
    for name in matched_names:
        needle = _flatten(name).strip()
        positions = _name_positions(flat, needle)
        if not positions:
            continue
        # first mention (the intro window)
        spans.append((max(0, positions[0] - WINDOW_RADIUS), positions[0] + WINDOW_RADIUS))
        # move-verb co-occurrences
        for pos in positions:
            lo, hi = max(0, pos - WINDOW_RADIUS), pos + WINDOW_RADIUS
            if _MOVE_RE.search(flat[lo:hi]):
                spans.append((lo, hi))
    merged = _merge(spans)[:MAX_WINDOWS]
    return [flat[a:b].strip() for a, b in merged]
