"""[PURE] Name normalization for registry identities.

v1 resolution is deliberately conservative: exact normalized-name equality
only. Same-name authors therefore share an entity — a DOCUMENTED limitation
(the "Wei Wang problem"); proper disambiguation needs OpenAlex author IDs /
coauthor-graph corroboration and is a later branch. No fuzzy merging: a
wrong merge poisons every downstream signal for both people, and unmerging
is harder than merging.
"""

from __future__ import annotations

import re
import unicodedata

_WS = re.compile(r"\s+")
_DOTS = re.compile(r"\.(?=\S)")  # "J.Smith" -> "J. Smith" spacing aid


def normalize_person(name: str) -> str:
    """Canonical form for arXiv author strings.

    Unicode-normalized (NFKC), accents preserved (dropping them merges
    distinct people), whitespace collapsed, title-cased words left as given
    (case differences in arXiv metadata are noise, so compare casefolded).
    """
    n = unicodedata.normalize("NFKC", name)
    n = _DOTS.sub(". ", n)
    n = _WS.sub(" ", n).strip()
    return n.casefold()


def display_person(name: str) -> str:
    """Human-facing form: normalized spacing, original casing."""
    n = unicodedata.normalize("NFKC", name)
    n = _DOTS.sub(". ", n)
    return _WS.sub(" ", n).strip()


def _surname_key(name: str) -> str:
    """Sort key for alphabetical-order detection: last whitespace token,
    casefolded (large lab reports order by surname)."""
    parts = normalize_person(name).split()
    return parts[-1] if parts else ""


def is_alphabetical(names: list[str], *, min_authors: int = 8, threshold: float = 0.9) -> bool:
    """Heuristic: is this author list ordered alphabetically (by surname)?

    Big lab reports (Gemini, Llama, ...) list authors alphabetically, which
    makes first/last-author POSITION meaningless — the scorer must not read
    seniority into it. Small lists are never flagged (position IS meaningful,
    and short lists sort alphabetically by chance too often). Returns True when
    at least `threshold` of adjacent surname pairs are non-decreasing.
    """
    if len(names) < min_authors:
        return False
    keys = [_surname_key(n) for n in names]
    in_order = sum(1 for a, b in zip(keys, keys[1:], strict=False) if a <= b)
    return in_order / (len(keys) - 1) >= threshold
