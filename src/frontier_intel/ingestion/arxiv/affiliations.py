"""[PURE] Affiliation + acknowledgement span extraction from LaTeX.

Extracts RAW SPANS only. Classification (current/former/internship/visiting)
is LLM work belonging to the extraction layer in a later branch; keeping this
module deterministic keeps it inside the replayable zone.
"""

from __future__ import annotations

import re

# Affiliation-bearing macros across common ML templates (ICML, NeurIPS,
# ICLR, ACL, IEEE, plain \author blocks).
AFFIL_MACROS = [
    re.compile(r"\\affiliation\s*(?:\[[^\]]*\])?\{", re.IGNORECASE),
    re.compile(r"\\affil\s*(?:\[[^\]]*\])?\{", re.IGNORECASE),
    re.compile(r"\\institute\s*\{", re.IGNORECASE),
    re.compile(r"\\icmlaffiliation\s*\{[^}]*\}\s*\{", re.IGNORECASE),
    re.compile(r"\\institution\s*\{", re.IGNORECASE),
]

ACK_SECTION = re.compile(
    r"\\section\*?\{\s*acknowledg[^}]*\}(.{0,5000}?)(?=\\section|\\begin\{thebibliography\}|\\bibliography|\Z)",
    re.IGNORECASE | re.DOTALL,
)
ACK_ENV = re.compile(
    r"\\begin\{ack(?:nowledgements?)?\}(.{0,5000}?)\\end\{ack(?:nowledgements?)?\}",
    re.IGNORECASE | re.DOTALL,
)
WHITESPACE = re.compile(r"\s+")


def extract_affiliation_spans(tex_files: tuple[str, ...]) -> list[str]:
    """Return raw affiliation spans found in the preamble/author blocks.

    Spans are returned in document order. Alignment to specific authors is
    best-effort downstream work; here we only harvest the raw material.
    """
    spans: list[str] = []
    for tex in tex_files:
        for macro in AFFIL_MACROS:
            for m in macro.finditer(tex):
                span = _read_braced(tex, m.end() - 1)
                if span:
                    cleaned = WHITESPACE.sub(" ", span).strip()
                    if 3 <= len(cleaned) <= 300 and cleaned not in spans:
                        spans.append(cleaned)
    return spans


def extract_acknowledgements(tex_files: tuple[str, ...]) -> str | None:
    """Return the acknowledgements block text, if present."""
    for tex in tex_files:
        for pattern in (ACK_ENV, ACK_SECTION):
            m = pattern.search(tex)
            if m:
                text = WHITESPACE.sub(" ", m.group(1)).strip()
                if len(text) > 20:
                    return text[:5000]
    return None


def _read_braced(text: str, open_brace_idx: int) -> str | None:
    """Read a balanced {...} group starting at open_brace_idx ('{')."""
    if open_brace_idx >= len(text) or text[open_brace_idx] != "{":
        return None
    depth = 0
    for i in range(open_brace_idx, min(len(text), open_brace_idx + 2000)):
        c = text[i]
        if c == "{":
            depth += 1
        elif c == "}":
            depth -= 1
            if depth == 0:
                return text[open_brace_idx + 1 : i]
    return None
