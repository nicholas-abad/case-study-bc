"""[PURE] Reference extraction from LaTeX e-print contents.

No HTTP, no LLM — this module must stay deterministic and replayable
(enforced by tests/test_zones.py). Input is the already-extracted file
contents of an e-print; output is an ordered list of structured references.

Strategy (in priority order; SPIKE-INFORMED, see PR):
  1. .bbl files          — compiled \bibitem bibliographies
  2. thebibliography env — inline \bibitem bibliographies in .tex
  3. .bib files          — BibTeX sources (the spike found ~70% of papers
                           ship .bib without a parseable .bbl; .bib entries
                           are richer: explicit title= and eprint= fields)
"""

from __future__ import annotations

import re
from dataclasses import dataclass

BIBITEM = re.compile(r"\\bibitem(?:\[(?:[^\[\]]|\[[^\]]*\])*\])?\{[^}]*\}")
THEBIB_ENV = re.compile(r"\\begin\{thebibliography\}.*?\\end\{thebibliography\}", re.DOTALL)
# Entry start does NOT require a trailing comma: @string{acl = "ACL"} and
# @comment{...} must match here so the type filter below actually sees them
# (comma-required matching absorbed them into the previous entry's body).
BIB_ENTRY_START = re.compile(r"@(\w+)\s*[{(]\s*([^,\s{}()=]*)", re.MULTILINE)
# Generic \...cite... matcher: cite/citep/citet/citealt/citeauthor/citeyearpar/
# shortcite/nocite, biblatex parencite/textcite/autocite incl. capitalized
# \Cite forms, optional [..][..] args, and whitespace before the brace
# (`\cite {key}` is legal LaTeX).
CITE_COMMAND = re.compile(r"\\[a-zA-Z]*[cC]ite[a-zA-Z]*\*?\s*(?:\[[^\]]*\]\s*){0,2}\{([^}]+)\}")
COMMENT_LINE = re.compile(r"(?<!\\)%.*$", re.MULTILINE)
WHITESPACE = re.compile(r"\s+")

NON_REFERENCE_BIB_TYPES = {"comment", "preamble", "string"}

# v2: .bib parsing (spike-informed)
# v3: .bib entries filtered to keys actually \cite'd in the tex — .bib files
#     are reference LIBRARIES and may contain never-cited entries that would
#     poison attention counts with phantom citations
# v4: deep-dive fixes — generic cite-command matcher, real @string/@comment
#     filtering, zero-yield fall-through between priority levels
PARSER_VERSION = 4


@dataclass(frozen=True)
class EprintFiles:
    """Decoded text contents of an e-print, keyed by role."""

    tex: tuple[str, ...]  # all .tex/.ltx file contents
    bbl: tuple[str, ...]  # all .bbl file contents
    bib: tuple[str, ...] = ()  # all .bib file contents


@dataclass(frozen=True)
class RawReference:
    """One bibliography entry, as structured as the source allows."""

    raw: str  # cleaned full entry text
    title: str | None  # explicit title= field (bib) or None (bbl/inline)
    eprint: str | None  # explicit eprint= field content, if any


def extract_references(files: EprintFiles) -> list[RawReference]:
    """Return ordered references for one paper.

    Each priority level falls through on zero YIELD (not mere file absence):
    a present-but-empty .bbl must not suppress the inline or .bib fallbacks.
    """
    # Priority 1: .bbl files
    refs = _bibitem_refs([_strip_comments(b) for b in files.bbl])
    if refs:
        return refs

    # Priority 2: inline thebibliography environments in .tex
    inline_blobs: list[str] = []
    for tex in files.tex:
        inline_blobs.extend(THEBIB_ENV.findall(_strip_comments(tex)))
    refs = _bibitem_refs(inline_blobs)
    if refs:
        return refs

    # Priority 3: .bib sources, filtered to actually-cited keys. A .bib is a
    # reference LIBRARY — without this filter, never-cited entries become
    # phantom citation edges.
    cited_keys = _cited_keys(files.tex)
    for bib in files.bib:
        refs.extend(_parse_bib(bib, cited_keys))
    return refs


def _bibitem_refs(blobs: list[str]) -> list[RawReference]:
    refs: list[RawReference] = []
    for blob in blobs:
        for item in BIBITEM.split(blob)[1:]:  # text before first \bibitem is preamble
            cleaned = WHITESPACE.sub(" ", item).strip()
            cleaned = cleaned.split("\\end{thebibliography}")[0].strip()
            if cleaned:
                refs.append(RawReference(raw=cleaned[:1000], title=None, eprint=None))
    return refs


def _cited_keys(tex_files: tuple[str, ...]) -> set[str] | None:
    """All keys referenced by \\cite-family commands. None if no tex to check."""
    if not tex_files:
        return None
    keys: set[str] = set()
    for tex in tex_files:
        for m in CITE_COMMAND.finditer(_strip_comments(tex)):
            keys.update(k.strip() for k in m.group(1).split(",") if k.strip())
    return keys or None


def _parse_bib(bib_text: str, cited_keys: set[str] | None) -> list[RawReference]:
    """Parse BibTeX entries into RawReferences (regex-based, tolerant).

    If cited_keys is a set, only entries whose key appears in it are kept;
    if None (no tex available to harvest \\cite commands), keep everything
    as a best-effort fallback.
    """
    refs: list[RawReference] = []
    starts = list(BIB_ENTRY_START.finditer(bib_text))
    for i, m in enumerate(starts):
        entry_type = m.group(1).lower()
        if entry_type in NON_REFERENCE_BIB_TYPES:
            continue
        entry_key = m.group(2).strip()
        if cited_keys is not None and entry_key not in cited_keys:
            continue
        end = starts[i + 1].start() if i + 1 < len(starts) else len(bib_text)
        body = bib_text[m.end() : end]
        title = _bib_field(body, "title")
        eprint = _bib_field(body, "eprint")
        cleaned = WHITESPACE.sub(" ", body).strip()
        if cleaned:
            refs.append(RawReference(raw=cleaned[:1000], title=title, eprint=eprint))
    return refs


def _bib_field(entry_body: str, field: str) -> str | None:
    """Extract one field's value from a BibTeX entry body (balanced braces)."""
    m = re.search(rf"\b{field}\s*=\s*", entry_body, re.IGNORECASE)
    if not m:
        return None
    idx = m.end()
    if idx >= len(entry_body):
        return None
    open_char = entry_body[idx]
    if open_char == "{":
        value = _read_balanced(entry_body, idx, "{", "}")
    elif open_char == '"':
        close = entry_body.find('"', idx + 1)
        value = entry_body[idx + 1 : close] if close != -1 else None
    else:  # bare value (numbers, macros)
        m2 = re.match(r"[^,\n]+", entry_body[idx:])
        value = m2.group(0) if m2 else None
    if value is None:
        return None
    value = WHITESPACE.sub(" ", value).strip().strip("{}")
    return value[:500] or None


def _read_balanced(text: str, open_idx: int, open_char: str, close_char: str) -> str | None:
    depth = 0
    for i in range(open_idx, min(len(text), open_idx + 3000)):
        if text[i] == open_char:
            depth += 1
        elif text[i] == close_char:
            depth -= 1
            if depth == 0:
                return text[open_idx + 1 : i]
    return None


def _strip_comments(latex: str) -> str:
    """Remove LaTeX comments (unescaped % to end of line)."""
    return COMMENT_LINE.sub("", latex)
