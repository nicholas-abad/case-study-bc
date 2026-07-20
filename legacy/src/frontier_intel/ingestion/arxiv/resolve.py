"""[PURE] Resolve references to arXiv IDs.

Resolution ladder (spike-informed; each rung logged distinctly so recall per
rung is measurable):
  1. explicit eprint= field from .bib entries      (highest precision)
  2. arXiv ID regex over the raw entry text
  3. normalized-title lookup against a local index (built by backfill.py
     from the Kaggle snapshot — no HTTP, the index is passed in)

Returns versionless IDs — versions are revisions of the same paper for
attention-counting purposes.
"""

from __future__ import annotations

import re
from collections.abc import Mapping

from frontier_intel.ingestion.arxiv.references import RawReference

# New-style IDs: YYMM.4-5 digits. Require arXiv context (url/label/eprint
# wording) so plain decimals never match.
NEW_ID_URL = re.compile(r"arxiv\.org/(?:abs|pdf)/(\d{4}\.\d{4,5})(?:v\d+)?", re.IGNORECASE)
NEW_ID_HINTED = re.compile(
    r"(?:arxiv[:\s{]*|abs/|eprint[\s={]*)(\d{4}\.\d{4,5})(?:v\d+)?", re.IGNORECASE
)
OLD_ID = re.compile(
    r"(?:arxiv[:\s{]*|arxiv\.org/abs/)([a-z-]+(?:\.[A-Z]{2})?/\d{7})(?:v\d+)?",
    re.IGNORECASE,
)
BARE_NEW_ID = re.compile(r"^(\d{4}\.\d{4,5})(?:v\d+)?$")
VALID_YYMM = re.compile(r"^(9[1-9]|[0-3]\d)(0[1-9]|1[0-2])\.")

LATEX_MARKUP = re.compile(r"[{}\\]")  # deleted, NOT space-replaced: {M}amba -> mamba
TITLE_NOISE = re.compile(r"[^a-z0-9 ]+")
WHITESPACE = re.compile(r"\s+")


def normalize_title(title: str) -> str:
    """Canonical form for title matching: lowercase alnum, single spaces.

    LaTeX markup chars are DELETED before the noise pass — substituting them
    with spaces would split brace-protected words ({M}amba -> "m amba") and
    silently miss the index built from plain Kaggle titles.
    """
    t = LATEX_MARKUP.sub("", title.lower())
    t = TITLE_NOISE.sub(" ", t)
    return WHITESPACE.sub(" ", t).strip()


def resolve_ref(
    ref: RawReference,
    title_index: Mapping[str, str] | None = None,
) -> str | None:
    """Return a versionless arXiv ID for one reference, or None.

    title_index maps normalize_title(title) -> arxiv_id; pass the local
    Kaggle-built index. This function performs no I/O.
    """
    # Rung 1: explicit eprint field
    if ref.eprint:
        m = BARE_NEW_ID.match(ref.eprint.strip())
        if m and VALID_YYMM.match(m.group(1)):
            return m.group(1)
        m = OLD_ID.search(f"arxiv:{ref.eprint.strip()}")
        if m:
            return m.group(1)  # strips arXiv: prefix and version suffix

    # Rung 2: regex over raw text
    for pattern in (NEW_ID_URL, NEW_ID_HINTED):
        m = pattern.search(ref.raw)
        if m and VALID_YYMM.match(m.group(1)):
            return m.group(1)
    m = OLD_ID.search(ref.raw)
    if m:
        return m.group(1)

    # Rung 3: normalized-title lookup
    if title_index is not None and ref.title:
        norm = normalize_title(ref.title)
        if len(norm) >= 20:  # short titles collide too easily
            hit = title_index.get(norm)
            if hit:
                return hit
    return None


def resolve_all(
    refs: list[RawReference],
    title_index: Mapping[str, str] | None = None,
) -> list[tuple[str | None, str]]:
    """Pair every reference with its resolved ID (or None). Order preserved."""
    return [(resolve_ref(r, title_index), r.raw) for r in refs]
