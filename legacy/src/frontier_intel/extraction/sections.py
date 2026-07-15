"""[PURE] Section selection from e-print LaTeX: abstract + intro + conclusion.

Claim extraction doesn't need the full body — the abstract states results,
the introduction states contributions, the conclusion states limitations and
deployment claims. Everything else (related work, proofs, experiment grids)
adds tokens without adding extractable claims.

Failure ladder (review fix M3): missing sections degrade gracefully; a paper
with no usable e-print falls back to abstract-only upstream, flagged via
canonical_docs.input_scope.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from frontier_intel.extraction.normalize import normalize_latex

# Cap per section AFTER normalization; keeps the prompt ~<=4k tokens/paper.
MAX_SECTION_CHARS = 6000

_ABSTRACT_ENV = re.compile(r"\\begin\{abstract\}(.*?)\\end\{abstract\}", re.DOTALL)
_ABSTRACT_CMD = re.compile(r"\\abstract\{((?:[^{}]|\{[^{}]*\})*)\}", re.DOTALL)
_SECTION_RE = re.compile(r"\\section\*?\s*\{([^{}]*)\}")
_INTRO_TITLES = re.compile(r"introduction", re.IGNORECASE)
_CONCL_TITLES = re.compile(r"conclusion|discussion|limitations", re.IGNORECASE)


@dataclass(frozen=True)
class SectionedDoc:
    abstract: str  # may be "" — caller substitutes the DB abstract
    intro: str
    conclusion: str

    @property
    def has_body(self) -> bool:
        return bool(self.intro or self.conclusion)

    def canonical_text(self, db_abstract: str = "") -> str:
        """The exact text handed to the LLM and matched against (B1 contract)."""
        parts = []
        abstract = self.abstract or db_abstract
        if abstract:
            parts.append("ABSTRACT: " + abstract)
        if self.intro:
            parts.append("INTRODUCTION: " + self.intro)
        if self.conclusion:
            parts.append("CONCLUSION: " + self.conclusion)
        return "\n\n".join(parts)


def _main_tex(tex_files: tuple[str, ...]) -> str:
    """The file containing \\begin{document}; falls back to the longest."""
    for content in tex_files:
        if "\\begin{document}" in content:
            return content
    return max(tex_files, key=len, default="")


def _section_body(source: str, title_re: re.Pattern[str]) -> str:
    """Raw LaTeX of the first \\section whose title matches, up to the next
    \\section / appendix / bibliography."""
    matches = list(_SECTION_RE.finditer(source))
    for i, m in enumerate(matches):
        if not title_re.search(m.group(1)):
            continue
        start = m.end()
        end = matches[i + 1].start() if i + 1 < len(matches) else len(source)
        for stop in (r"\appendix", r"\bibliography", r"\begin{thebibliography}"):
            pos = source.find(stop, start, end)
            if pos != -1:
                end = pos
        return source[start:end]
    return ""


def extract_sections(tex_files: tuple[str, ...]) -> SectionedDoc:
    """Sectioned, NORMALIZED text from an e-print's .tex contents."""
    main = _main_tex(tex_files)
    if not main:
        return SectionedDoc("", "", "")

    abstract_raw = ""
    m = _ABSTRACT_ENV.search(main) or _ABSTRACT_CMD.search(main)
    if m:
        abstract_raw = m.group(1)

    # Sections may live in \input files; search the concatenation if the
    # main file has no matching section heading.
    intro_raw = _section_body(main, _INTRO_TITLES)
    concl_raw = _section_body(main, _CONCL_TITLES)
    if not (intro_raw or concl_raw) and len(tex_files) > 1:
        joined = "\n".join(tex_files)
        intro_raw = intro_raw or _section_body(joined, _INTRO_TITLES)
        concl_raw = concl_raw or _section_body(joined, _CONCL_TITLES)

    return SectionedDoc(
        abstract=normalize_latex(abstract_raw)[:MAX_SECTION_CHARS],
        intro=normalize_latex(intro_raw)[:MAX_SECTION_CHARS],
        conclusion=normalize_latex(concl_raw)[:MAX_SECTION_CHARS],
    )
