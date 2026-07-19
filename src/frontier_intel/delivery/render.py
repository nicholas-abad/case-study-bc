"""[PURE] Report model -> Markdown, per persona.

This module is where the case study's delivery judgment lives, encoded as
rules rather than prose:

  F2  filter, don't dump — only movements that cleared the materiality floor
      are shown; the rest are counted, not printed. 'movement' (multi-paper)
      vs 'signal' (single paper) is labelled honestly.
  F3  tickers ALWAYS carry a direction — every ticker line states the
      demand-side effect (tailwind / deflationary / reallocation) and the
      one-line thesis, never a bare symbol.
  F4  cite the verbatim span — every claim shows the quote our grounding step
      string-matched against the source, so a reader can verify it.
  F5  stamp the vintage — a backtest banner and a full provenance footer make
      it impossible to mistake a 2023-24 replay for a live feed.

Pure: takes a ReportBundle, returns a string. No I/O.
"""

from __future__ import annotations

from frontier_intel.delivery.model import (
    MATERIALITY_FLOOR,
    Claim,
    Movement,
    Mover,
    ReportBundle,
    TickerImplication,
)

# Only movers whose |momentum| clears this read as a move, not noise (mirrors F2).
_MOVER_FLOOR = 0.05
_ARROW = {"rising": "▲ rising", "falling": "▼ falling", "flat": "• flat"}

PERSONAS = ("investment", "ai_team")

_PERSONA_TITLE = {
    "investment": "Investment Team Report",
    "ai_team": "AI Team Report",
}
_PERSONA_QUESTION = {
    "investment": "What does this mean for our positions?",
    "ai_team": "What should we adopt or investigate?",
}

# Which claim types lead each persona's evidence, best-first. Investment cares
# about demonstrated results and where they deploy; the AI team cares about the
# contribution and the method they'd have to reimplement.
_CLAIM_PRIORITY = {
    "investment": ("result", "deployment", "resource", "contribution", "novelty", "method"),
    "ai_team": ("contribution", "novelty", "method", "result", "resource", "deployment"),
}
_MAX_CLAIMS = 4

# F3: plain-language reading of the value-chain direction enum. The enum is the
# demand-side effect on the layer where value accrues.
_DIRECTION_GLOSS = {
    "amplifies": "demand tailwind",
    "substitutes": "deflationary (does more with less)",
    "shifts": "reallocates value",
}


def _cleared(bundle: ReportBundle, persona: str) -> list[Movement]:
    """F2: movements at/above the floor, ranked score desc then size desc."""
    kept = [
        m
        for m in bundle.movements
        if (t := m.take(persona)) is not None and t.score >= MATERIALITY_FLOOR
    ]
    return sorted(
        kept,
        key=lambda m: (-m.take(persona).score, -len(m.paper_ids), m.name),
    )


def _ordered_claims(movement: Movement, persona: str) -> list[Claim]:
    priority = _CLAIM_PRIORITY[persona]
    rank = {t: i for i, t in enumerate(priority)}
    ranked = sorted(movement.claims, key=lambda c: rank.get(c.claim_type, len(priority)))
    return ranked[:_MAX_CLAIMS]


def _cite(movement: Movement, paper_id: str) -> str:
    title = movement.titles.get(paper_id, "")
    return f"{title} (arXiv:{paper_id})" if title else f"arXiv:{paper_id}"


def _render_claim(movement: Movement, claim: Claim) -> list[str]:
    """F4: claim restatement + the verbatim span that was grounded against source."""
    return [
        f"- **[{claim.claim_type}]** {claim.claim_text}",
        f"  > {claim.span_text}",
        f"  — {_cite(movement, claim.paper_id)}",
    ]


def _render_implication(imp: TickerImplication) -> list[str]:
    """F3: never a bare ticker. Layer + direction gloss + names + thesis."""
    gloss = _DIRECTION_GLOSS.get(imp.direction, imp.direction)
    if imp.tickers:
        names = ", ".join(imp.tickers)
        head = f"- **{imp.value_accrues}** — {gloss} — {names}"
    else:
        # 'other' family: honest unknown, never silently mapped to tickers.
        head = f"- **{imp.value_accrues}** — {gloss} — *no liquid names mapped (manual review)*"
    return [head, f"  - _{imp.thesis}_"]


def _header(bundle: ReportBundle, persona: str, n_shown: int) -> list[str]:
    ctx = bundle.context
    lines = [
        f"# {_PERSONA_TITLE[persona]}",
        "",
        f"*{_PERSONA_QUESTION[persona]}*",
        "",
    ]
    if ctx.is_backtest:
        lines += [
            "> ⚠️ **Backtest demonstration, not a live feed.** Every movement below "
            "was surfaced by replaying the 2023–24 citation record through the detector "
            "(channel `s2`). It shows what the system *would* have flagged in-window; "
            "the insights are real but historical.",
            "",
        ]
    lines += [
        f"**{n_shown} of {ctx.total_movements}** movements cleared the materiality bar "
        f"(persona score ≥ {MATERIALITY_FLOOR}); the rest are tracked but withheld as noise.",
        "",
    ]
    return lines


def _render_movement(movement: Movement, persona: str, rank: int) -> list[str]:
    take = movement.take(persona)
    assert take is not None  # guaranteed by _cleared
    lines = [
        f"## {rank}. {movement.name}  ·  {take.score}/5 · {take.verdict}",
        "",
        f"_{movement.kind.upper()} · {len(movement.paper_ids)} "
        f"paper{'s' if len(movement.paper_ids) != 1 else ''}_",
        "",
        f"**Why it matters.** {take.rationale}",
        "",
        f"_What it is._ {movement.summary}",
        "",
    ]
    if persona == "investment":
        lines.append("**Market implications** (direction = effect on that layer's demand):")
        if movement.implications:
            for imp in movement.implications:
                lines += _render_implication(imp)
        else:
            lines.append("- _No value-chain family classified for this movement._")
        lines.append("")

    claims = _ordered_claims(movement, persona)
    if claims:
        lines.append("**Evidence** (verbatim, grounded against source):")
        for claim in claims:
            lines += _render_claim(movement, claim)
        lines.append("")
    return lines


def _cleared_movers(bundle: ReportBundle) -> list[Mover]:
    """Movers whose momentum clears the noise floor, biggest move first."""
    kept = [m for m in bundle.movers if abs(m.momentum) >= _MOVER_FLOOR]
    return sorted(kept, key=lambda m: (-abs(m.momentum), -m.adoption_pct, m.canonical_key))


def _render_mover(mover: Mover, persona: str) -> list[str]:
    arrow = _ARROW.get(mover.direction, mover.direction)
    head = (
        f"- **{mover.canonical_key}** ({mover.lab_name}) — {arrow} "
        f"· usage pct {mover.adoption_pct:.2f} · Δ {mover.momentum:+.2f}"
    )
    if persona == "investment":
        names = ", ".join(mover.tickers) if mover.tickers else "*no liquid names mapped*"
        return [head, f"  - {names} — _{mover.thesis}_"]
    return [head, f"  - _{mover.ai_team_note}_"]


def _render_movers(bundle: ReportBundle, persona: str) -> list[str]:
    shown = _cleared_movers(bundle)
    if not shown:
        return []
    as_of = bundle.context.movers_as_of or "current"
    lines = [
        "## Adoption movers",
        "",
        f"_Real-world usage rank moves (OpenRouter + HuggingFace), as of `{as_of}` — a "
        f"separate vintage from the movements above. {len(shown)} of {len(bundle.movers)} "
        f"tracked models moved past the noise floor._",
        "",
    ]
    if persona == "investment":
        lines.append("_Direction = usage trend; tickers are the lab's public proxies._")
        lines.append("")
    for mover in shown:
        lines += _render_mover(mover, persona)
    lines.append("")
    return lines


def _footer(bundle: ReportBundle) -> list[str]:
    ctx = bundle.context
    return [
        "---",
        "",
        "### Provenance",
        "",
        f"- Generated: `{ctx.generated_at}` · code `{ctx.git_rev}`",
        f"- Clustering run: `{ctx.run_at}` · channel `{ctx.channel}`",
        f"- Version pin: materiality `{ctx.materiality_version}` · "
        f"claims `{ctx.claims_version}` · techniques `{ctx.techniques_version}`",
        "- Tickers are illustrative, derived deterministically from "
        "`config/value_chain.yaml`; the LLM never emits a ticker.",
        "",
    ]


def render(bundle: ReportBundle, persona: str) -> str:
    """Render one persona report to Markdown."""
    if persona not in PERSONAS:
        raise ValueError(f"unknown persona: {persona!r} (known: {PERSONAS})")
    shown = _cleared(bundle, persona)
    lines = _header(bundle, persona, len(shown))
    if not shown:
        lines.append("_No movements cleared the materiality bar for this persona._")
        lines.append("")
    for i, movement in enumerate(shown, start=1):
        lines += _render_movement(movement, persona, i)
    lines += _render_movers(bundle, persona)
    lines += _footer(bundle)
    return "\n".join(lines).rstrip() + "\n"
