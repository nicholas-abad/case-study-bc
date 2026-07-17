"""[PURE] Name normalization for registry identities.

v1 resolution is deliberately conservative: exact normalized-name equality
only. Same-name authors therefore share an entity — a DOCUMENTED limitation
(the "Wei Wang problem"); proper disambiguation needs OpenAlex author IDs /
coauthor-graph corroboration and is a later branch. No fuzzy merging: a
wrong merge poisons every downstream signal for both people, and unmerging
is harder than merging.

Accents ARE folded (see normalize_person): the namesake defense is author-ID
clustering, NOT accent spelling (the two Wei Wangs share no accent to tell
them apart), so preserving accents bought no precision and silently split the
same person spelled two ways across sources — measured live when gold
"Baptiste Rozière" failed to match detected "baptiste roziere" and zeroed a
real move. One flattener, so ER / moves / coverage all agree.
"""

from __future__ import annotations

import re
import unicodedata

_WS = re.compile(r"\s+")
_DOTS = re.compile(r"\.(?=\S)")  # "J.Smith" -> "J. Smith" spacing aid


def _swap_surname_first(n: str) -> str:
    """"Trout, Coty Austin" -> "Coty Austin Trout". Report author lists (DeepSeek
    et al.) print surname-first; the same person written "given surname" elsewhere
    must converge. Only a SINGLE comma with non-empty sides swaps — multi-comma
    strings are ambiguous (joined lists, suffixes) and left alone."""
    if n.count(",") != 1:
        return n
    surname, given = (p.strip() for p in n.split(","))
    return f"{given} {surname}" if surname and given else n


def normalize_person(name: str) -> str:
    """Canonical form for arXiv author strings.

    Unicode-normalized (NFKC), accents FOLDED (NFD + drop combining marks) so
    "Rozière" and "Roziere" converge — the same person spelled two ways across
    arXiv/OpenAlex/news must match, and accents don't distinguish real
    namesakes (that's author-ID clustering's job). Surname-first "Last, First"
    is swapped to "First Last" (report lists print it either way). Whitespace
    collapsed, cased differences dropped (arXiv casing is noise, so casefold).
    """
    n = unicodedata.normalize("NFKC", name)
    n = _DOTS.sub(". ", n)
    n = _WS.sub(" ", n).strip()
    n = _swap_surname_first(n)
    n = unicodedata.normalize("NFD", n)
    n = "".join(c for c in n if unicodedata.category(c) != "Mn")
    return n.casefold()


def display_person(name: str) -> str:
    """Human-facing form: normalized spacing + surname-first swap, accents and
    original casing preserved."""
    n = unicodedata.normalize("NFKC", name)
    n = _DOTS.sub(". ", n)
    n = _WS.sub(" ", n).strip()
    return _swap_surname_first(n)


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
