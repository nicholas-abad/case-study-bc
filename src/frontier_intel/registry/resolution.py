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
