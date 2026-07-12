"""[PURE] LaTeX -> canonical plain text.

The grounding contract (review fix B1): the LLM prompt and the span matcher
must see the SAME bytes. This module produces that canonical text; raw LaTeX
is never matched against. NORMALIZER_VERSION mirrors papers.parser_version
semantics — bump it and re-normalize when the rules change.

Deliberately lossy: figures/tables/equations-as-blocks are dropped, inline
math keeps its visible characters. Claims that live only inside display math
are out of scope for v1 grounding (documented limitation).
"""

from __future__ import annotations

import re
import unicodedata

NORMALIZER_VERSION = 1

# Environments whose CONTENT is dropped entirely (floats, display math, code).
_DROP_ENVS = (
    "figure",
    "figure*",
    "table",
    "table*",
    "tabular",
    "algorithm",
    "algorithmic",
    "equation",
    "equation*",
    "align",
    "align*",
    "gather",
    "gather*",
    "eqnarray",
    "lstlisting",
    "verbatim",
    "tikzpicture",
    "thebibliography",
)

# Formatting commands unwrapped to their argument text, iteratively (handles
# nesting like \textbf{\emph{x}}).
_UNWRAP = (
    "emph",
    "textbf",
    "textit",
    "texttt",
    "textsc",
    "textrm",
    "text",
    "mathrm",
    "mathbf",
    "mathit",
    "underline",
    "mbox",
    "hbox",
    "footnote",
    "caption",
    "section",
    "subsection",
    "subsubsection",
    "paragraph",
    "title",
)

# Reference-like commands replaced by a space (their args are keys, not prose).
_DROP_WITH_ARG = (
    "cite",
    "citep",
    "citet",
    "citealp",
    "citeauthor",
    "ref",
    "eqref",
    "autoref",
    "cref",
    "Cref",
    "label",
    "vspace",
    "hspace",
    "includegraphics",
    "input",
    "bibliography",
    "bibliographystyle",
    "usepackage",
    "documentclass",
    "url",
    "href",
)

_COMMENT_RE = re.compile(r"(?<!\\)%.*")
_UNWRAP_RE = re.compile(r"\\(" + "|".join(_UNWRAP) + r")\*?\s*\{([^{}]*)\}")
_DROP_ARG_RE = re.compile(r"\\(" + "|".join(_DROP_WITH_ARG) + r")\*?\s*(\[[^\]]*\])?\s*\{[^{}]*\}")
_BARE_CMD_RE = re.compile(r"\\[a-zA-Z@]+\*?")
_WS_RE = re.compile(r"\s+")


def _drop_environments(text: str) -> str:
    for env in _DROP_ENVS:
        pattern = re.compile(
            r"\\begin\{" + re.escape(env) + r"\}.*?\\end\{" + re.escape(env) + r"\}",
            re.DOTALL,
        )
        text = pattern.sub(" ", text)
    return text


def normalize_latex(text: str) -> str:
    """LaTeX source -> canonical plain text (deterministic, versioned)."""
    text = _COMMENT_RE.sub("", text)
    text = _drop_environments(text)
    # display math blocks \[ ... \] and $$ ... $$
    text = re.sub(r"\\\[.*?\\\]", " ", text, flags=re.DOTALL)
    text = re.sub(r"\$\$.*?\$\$", " ", text, flags=re.DOTALL)
    text = _DROP_ARG_RE.sub(" ", text)
    for _ in range(4):  # nested formatting
        text, n = _UNWRAP_RE.subn(r"\2", text)
        if n == 0:
            break
    # inline math: keep visible characters, drop the $ fences
    text = text.replace("$", "")
    # LaTeX escapes and typography -> plain equivalents
    for src, dst in (
        (r"\%", "%"),
        (r"\&", "&"),
        (r"\_", "_"),
        (r"\#", "#"),
        (r"\$", "$"),
        ("~", " "),
        ("``", '"'),
        ("''", '"'),
        ("---", "-"),
        ("--", "-"),
        (r"\\", " "),
    ):
        text = text.replace(src, dst)
    text = _BARE_CMD_RE.sub(" ", text)
    text = text.replace("{", "").replace("}", "")
    text = unicodedata.normalize("NFKC", text)
    return _WS_RE.sub(" ", text).strip()


def match_normalize(text: str) -> str:
    """Light second normalization applied to BOTH sides at span-match time.

    LLMs re-wrap lines and unify quotes/dashes even when quoting verbatim;
    this absorbs exactly that class of difference and nothing more.
    """
    text = unicodedata.normalize("NFKC", text)
    for src, dst in (
        ("“", '"'),
        ("”", '"'),
        ("‘", "'"),
        ("’", "'"),
        ("—", "-"),
        ("–", "-"),
    ):
        text = text.replace(src, dst)
    return _WS_RE.sub(" ", text).strip()
