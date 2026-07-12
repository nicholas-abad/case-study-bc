"""Section selection from e-print tex files."""

from frontier_intel.extraction.sections import extract_sections

MAIN = r"""
\documentclass{article}
\begin{document}
\begin{abstract}
We introduce a fast method.
\end{abstract}
\section{Introduction}
Transformers are slow. We fix this with tricks.
\section{Related Work}
Many papers exist.
\section{Conclusion}
Our method is fast and cheap.
\bibliography{refs}
\end{document}
"""


def test_extracts_all_three_sections():
    doc = extract_sections((MAIN,))
    assert doc.abstract == "We introduce a fast method."
    assert "Transformers are slow" in doc.intro
    assert "Many papers exist" not in doc.intro  # stops at next \section
    assert doc.conclusion == "Our method is fast and cheap."
    assert doc.has_body


def test_main_file_detected_among_includes():
    style_file = r"\newcommand{\foo}{bar}"
    doc = extract_sections((style_file, MAIN))
    assert doc.abstract == "We introduce a fast method."


def test_missing_sections_degrade_gracefully():
    doc = extract_sections((r"\begin{document}no sections here\end{document}",))
    assert not doc.has_body
    assert doc.canonical_text("db abstract") == "ABSTRACT: db abstract"


def test_canonical_text_prefers_eprint_abstract():
    doc = extract_sections((MAIN,))
    text = doc.canonical_text("db abstract")
    assert text.startswith("ABSTRACT: We introduce a fast method.")
    assert "INTRODUCTION:" in text and "CONCLUSION:" in text


def test_empty_input():
    doc = extract_sections(())
    assert doc.canonical_text() == ""
