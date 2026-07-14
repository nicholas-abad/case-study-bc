"""dossier.render: resolved dossier -> Markdown."""

from __future__ import annotations

from frontier_intel.dossier.render import render
from frontier_intel.dossier.schemas import KeyPaper, ResolvedDossier, ResolvedEvidence


def _dossier(**over) -> ResolvedDossier:
    base = dict(
        cluster_key="A",
        movement_name="Efficient architectures",
        thesis="Sub-quadratic models compress the inference bill.",
        what_changed="SSMs reach near-parity at lower FLOPs.",
        key_papers=[KeyPaper(paper_id="2301.00001", contribution="Introduces selective scan.")],
        strongest_evidence=[
            ResolvedEvidence(
                claim_id=2,
                paper_id="2301.00001",
                claim_type="result",
                claim_text="2x faster inference.",
                span_text="we observe a 2x speedup",
                significance="Quantifies the speedup.",
            )
        ],
        investment_read="Deflationary for peak-FLOPs silicon.",
        competitive_angle="Open-weight labs lead.",
        risks_and_limitations=["Parity unproven at scale."],
        confidence="medium",
        open_questions=["Does it hold at 70B+?"],
    )
    base.update(over)
    return ResolvedDossier(**base)


def test_render_has_sections_and_verbatim_span():
    md = render(_dossier())
    assert "# Dossier — Efficient architectures" in md
    assert "Confidence: **medium**" in md
    assert "> we observe a 2x speedup" in md  # verbatim
    assert "claim #2" in md and "arXiv:2301.00001" in md
    for section in ("## Thesis", "## Strongest evidence", "## Investment read", "## Risks"):
        assert section in md


def test_render_notes_dropped_grounding():
    md = render(_dossier(dropped_evidence=2, dropped_papers=1))
    assert "2 cited claim(s) and 1 paper(s) were dropped" in md


def test_render_omits_empty_dropped_note():
    md = render(_dossier())
    assert "were dropped" not in md
