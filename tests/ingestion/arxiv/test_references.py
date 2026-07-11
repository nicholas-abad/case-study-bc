"""Reference extraction across the three bibliography formats the spike found."""

from frontier_intel.ingestion.arxiv.references import EprintFiles, extract_references

BBL = r"""
\begin{thebibliography}{10}
\bibitem[Gu and Dao(2023)]{gu2023mamba}
Albert Gu and Tri Dao.
\newblock Mamba: Linear-time sequence modeling with selective state spaces.
\newblock \emph{arXiv preprint arXiv:2312.00752}, 2023.
\bibitem{vaswani2017}
Ashish Vaswani et~al.
\newblock Attention is all you need.
\newblock In \emph{NeurIPS}, 2017.
\end{thebibliography}
"""

INLINE_TEX = r"""
\section{Conclusion}
Text.
\begin{thebibliography}{9}
\bibitem{a} First reference, arXiv:2402.03300.
\bibitem{b} Second reference, no id.
\end{thebibliography}
\end{document}
"""

BIB = r"""
@inproceedings{niu2024ragtruth,
  title={Ragtruth: A hallucination corpus for developing trustworthy models},
  author={Niu, Cheng and Wu, Yuanhao},
  booktitle={Proceedings of ACL},
  year={2024}
}
@article{gu2023mamba,
  title={Mamba: Linear-Time Sequence Modeling with Selective State Spaces},
  author={Gu, Albert and Dao, Tri},
  eprint={2312.00752},
  year={2023}
}
@string{acl = "ACL"}
@comment{this is not an entry}
"""

CJK_BBL = """
\\begin{thebibliography}{1}
\\bibitem{zh} 王伟 and 李明. 大规模语言模型研究. arXiv:2401.12345, 2024.
\\end{thebibliography}
"""


def test_bbl_takes_priority():
    files = EprintFiles(tex=(INLINE_TEX,), bbl=(BBL,), bib=(BIB,))
    refs = extract_references(files)
    assert len(refs) == 2  # from .bbl, not inline or bib
    assert "Mamba" in refs[0].raw
    assert refs[0].title is None  # bbl entries carry no structured title


def test_inline_thebibliography_fallback():
    files = EprintFiles(tex=(INLINE_TEX,), bbl=())
    refs = extract_references(files)
    assert len(refs) == 2
    assert "2402.03300" in refs[0].raw


def test_bib_fallback_with_structured_fields():
    tex = "\\documentclass{article} We cite \\cite{niu2024ragtruth} and \\citep{gu2023mamba}."
    files = EprintFiles(tex=(tex,), bbl=(), bib=(BIB,))
    refs = extract_references(files)
    assert len(refs) == 2  # @string/@comment excluded
    titles = [r.title for r in refs]
    assert "Ragtruth: A hallucination corpus for developing trustworthy models" in titles
    mamba = next(r for r in refs if r.eprint)
    assert mamba.eprint == "2312.00752"


def test_bib_library_entries_not_cited_are_excluded():
    """A .bib is a reference LIBRARY: never-cited entries must not become
    phantom citation edges (caught in E2E verification, parser v3)."""
    tex = "\\documentclass{article} Only \\cite{gu2023mamba} is cited."
    files = EprintFiles(tex=(tex,), bbl=(), bib=(BIB,))
    refs = extract_references(files)
    assert len(refs) == 1
    assert refs[0].eprint == "2312.00752"


def test_bib_without_tex_keeps_all_entries():
    """No tex to harvest \\cite keys from -> best-effort: keep everything."""
    files = EprintFiles(tex=(), bbl=(), bib=(BIB,))
    refs = extract_references(files)
    assert len(refs) == 2


def test_multi_key_cite_commands():
    tex = "\\documentclass{article} \\cite{niu2024ragtruth, gu2023mamba}"
    files = EprintFiles(tex=(tex,), bbl=(), bib=(BIB,))
    assert len(extract_references(files)) == 2


def test_cite_variants_and_spacing():
    """Deep-dive S3: \\shortcite, capitalized \\Cite, and `\\cite {key}`
    (space before brace) are all legal and must be harvested."""
    tex = "\\documentclass{article} \\shortcite{niu2024ragtruth} and \\Parencite {gu2023mamba}."
    files = EprintFiles(tex=(tex,), bbl=(), bib=(BIB,))
    assert len(extract_references(files)) == 2


def test_string_and_comment_entries_actually_filtered():
    """Deep-dive S4: @string/@comment must be filtered by TYPE — the old
    comma-required start regex never matched them, so their text (including
    stray title= fields) was absorbed into the previous entry's body."""
    bib = (
        "@article{real2024, title={A Real Paper}, year={2024}}\n"
        '@string{fake = "x"}\n'
        "@comment{ title={Absorbed Phantom Title} }\n"
    )
    tex = "\\cite{real2024}"
    refs = extract_references(EprintFiles(tex=(tex,), bbl=(), bib=(bib,)))
    assert len(refs) == 1
    assert refs[0].title == "A Real Paper"
    assert "Absorbed Phantom" not in refs[0].raw


def test_empty_bbl_falls_through_to_inline():
    """Deep-dive S10: a present-but-empty .bbl must not suppress fallbacks."""
    files = EprintFiles(tex=(INLINE_TEX,), bbl=("% just a comment, no items",))
    refs = extract_references(files)
    assert len(refs) == 2  # from the inline thebibliography


def test_cjk_content_survives():
    files = EprintFiles(tex=(), bbl=(CJK_BBL,))
    refs = extract_references(files)
    assert len(refs) == 1
    assert "大规模语言模型研究" in refs[0].raw


def test_empty_eprint_yields_no_refs():
    assert extract_references(EprintFiles(tex=(), bbl=())) == []


def test_percent_comments_stripped_but_escaped_percent_kept():
    bbl = (
        "\\begin{thebibliography}{1}\n% a comment \\bibitem{x} hidden\n"
        "\\bibitem{real} 100\\% real ref.\n\\end{thebibliography}"
    )
    refs = extract_references(EprintFiles(tex=(), bbl=(bbl,)))
    assert len(refs) == 1
    assert "real ref" in refs[0].raw
