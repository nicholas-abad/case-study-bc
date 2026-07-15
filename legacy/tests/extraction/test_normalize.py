"""LaTeX -> canonical text: the B1 contract's foundation."""

from frontier_intel.extraction.grounding import match_normalize
from frontier_intel.extraction.normalize import normalize_latex


def test_strips_comments_but_not_escaped_percent():
    out = normalize_latex(r"achieves 95\% accuracy % TODO fix this")
    assert out == "achieves 95% accuracy"


def test_unwraps_nested_formatting():
    out = normalize_latex(r"We propose \textbf{\emph{Mamba}}, a new model.")
    assert out == "We propose Mamba, a new model."


def test_citations_and_refs_dropped():
    out = normalize_latex(r"as shown~\citep{vaswani2017} in Section~\ref{sec:intro}, speed")
    assert "vaswani" not in out and "sec:intro" not in out
    assert "as shown" in out and "speed" in out


def test_display_math_and_floats_dropped_inline_math_kept():
    src = (
        r"Complexity is $O(n^2)$ overall."
        r"\begin{equation}x = \sum_i y_i\end{equation}"
        r"\begin{figure}giant tikz blob\end{figure}"
        "Done."
    )
    out = normalize_latex(src)
    assert "O(n^2)" in out
    assert "sum" not in out and "tikz" not in out


def test_typography_and_whitespace_canonicalized():
    out = normalize_latex("``quoted''  ---  and\n\nwrapped   lines")
    assert out == '"quoted" - and wrapped lines'


def test_deterministic():
    src = r"\section{Intro} We \emph{show} 3$\times$ speedup~\cite{x}. % note"
    assert normalize_latex(src) == normalize_latex(src)


def test_match_normalize_absorbs_llm_typography_drift():
    doc = normalize_latex(r"a 3$\times$ speedup -- ``significant'' gains")
    llm_quote = "a 3× speedup - “significant” gains"
    # unicode multiplication sign vs 'x' is NOT absorbed (honest limitation),
    # but quotes/dashes/whitespace are:
    assert match_normalize('a  "significant"') == 'a "significant"'
    assert match_normalize(llm_quote).endswith('- "significant" gains')
    assert match_normalize(doc).endswith('- "significant" gains')
