"""[PURE] Resolved dossier -> Markdown. Pure function of the model; no I/O."""

from __future__ import annotations

from frontier_intel.dossier.schemas import ResolvedDossier


def _cite(ev) -> str:
    return f"arXiv:{ev.paper_id}"


def render(dossier: ResolvedDossier) -> str:
    d = dossier
    lines = [
        f"# Dossier — {d.movement_name}",
        "",
        f"*Confidence: **{d.confidence}*** · cluster `{d.cluster_key}`",
        "",
        "## Thesis",
        "",
        d.thesis,
        "",
        "## What changed",
        "",
        d.what_changed,
        "",
    ]

    if d.key_papers:
        lines += ["## Key papers", ""]
        for kp in d.key_papers:
            lines.append(f"- **arXiv:{kp.paper_id}** — {kp.contribution}")
        lines.append("")

    if d.strongest_evidence:
        lines += ["## Strongest evidence", ""]
        for ev in d.strongest_evidence:
            lines += [
                f"- **[{ev.claim_type}]** {ev.significance}",
                f"  > {ev.span_text}",
                f"  — {_cite(ev)} (claim #{ev.claim_id})",
            ]
        lines.append("")

    lines += [
        "## Investment read",
        "",
        d.investment_read,
        "",
        "## Competitive angle",
        "",
        d.competitive_angle,
        "",
    ]

    if d.risks_and_limitations:
        lines += ["## Risks & limitations", ""]
        lines += [f"- {r}" for r in d.risks_and_limitations]
        lines.append("")

    if d.open_questions:
        lines += ["## Open questions to watch", ""]
        lines += [f"- {q}" for q in d.open_questions]
        lines.append("")

    if d.dropped_evidence or d.dropped_papers:
        lines += [
            "---",
            "",
            f"_Grounding: {d.dropped_evidence} cited claim(s) and {d.dropped_papers} "
            "paper(s) were dropped for not resolving to this movement's grounded data._",
            "",
        ]
    return "\n".join(lines).rstrip() + "\n"
