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
    InsightItem,
    MoveItem,
    Movement,
    Mover,
    ReportBundle,
    TickerImplication,
)

# Only movers whose |momentum| clears this read as a move, not noise (mirrors F2).
# MUST match the dashboard's MOVER_NOISE_FLOOR (dashboard/lib/constants.ts) so the
# rendered report and the UI agree on "how many models moved" (was 0.05 vs 0.15).
_MOVER_FLOOR = 0.15
_ARROW = {"rising": "▲ rising", "falling": "▼ falling", "flat": "• flat"}

# Lab-signal ordering per persona (the _CLAIM_PRIORITY idiom, applied to insight
# kinds): investment leads with corporate events + releases (ticker-relevant);
# the AI team leads with capabilities and what they'd have to rebuild.
_INSIGHT_PRIORITY = {
    "investment": (
        "corporate_event",
        "release",
        "efficiency",
        "benchmark",
        "capability",
        "safety",
        "architecture",
        "other",
    ),
    "ai_team": (
        "capability",
        "release",
        "benchmark",
        "architecture",
        "efficiency",
        "safety",
        "corporate_event",
        "other",
    ),
}
_INSIGHTS_SHOWN = 8  # per report; the rest counted, not printed (F2)
_RUMOR_SHOWN = 5  # rumor-tier leads in the (concise) report; dashboard shows all
_PER_KIND_CAP = 3  # diversity guard: one chatty kind can't fill every slot
_PER_LAB_CAP = 2  # diversity guard: one chatty lab (product+dev accounts) can't either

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
    """F3: never a bare ticker. Layer + direction gloss + names + thesis. Mega-cap
    proxies and BIT-mandate-band ($2-100bn) names render as separate lines — the
    fund's stated tilt is OUTSIDE the mega-cap index, so the distinction is the
    actionable part."""
    gloss = _DIRECTION_GLOSS.get(imp.direction, imp.direction)
    if imp.tickers:
        names = ", ".join(imp.tickers)
        head = f"- **{imp.value_accrues}** — {gloss} — mega-cap proxies: {names}"
    else:
        # 'other' family: honest unknown, never silently mapped to tickers.
        head = f"- **{imp.value_accrues}** — {gloss} — *no liquid names mapped (manual review)*"
    lines = [head]
    if imp.midlarge_tickers:
        lines.append(f"  - mid/large-growth exposure: {', '.join(imp.midlarge_tickers)}")
    lines.append(f"  - _{imp.thesis}_")
    return lines


def _header(bundle: ReportBundle, persona: str) -> list[str]:
    lines = [
        f"# {_PERSONA_TITLE[persona]}",
        "",
        f"*{_PERSONA_QUESTION[persona]}*",
        "",
    ]
    # Framing (only when a live lead exists): the lead is the current window;
    # the citation-burst movements live in the methodology appendix. Worded
    # without the lead section's heading phrase so tests can anchor on "## ...".
    if bundle.insights:
        lines += [
            "_The sections below lead with the live window — dated, quote-grounded "
            "items from lab channels, people moves, and adoption shifts. The "
            "citation-burst movement analysis is preserved as a methodology "
            "appendix at the end._",
            "",
        ]
    return lines


def _render_movement(movement: Movement, persona: str, rank: int) -> list[str]:
    take = movement.take(persona)
    assert take is not None  # guaranteed by _cleared
    lines = [
        # ### not ##: movements render inside the appendix section, so the
        # document outline keeps them under one "## Appendix" heading
        f"### {rank}. {movement.name}  ·  {take.score}/5 · {take.verdict}",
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


def _render_move(m: MoveItem, persona: str) -> list[str]:
    from_disp = m.from_name or m.from_org
    to_disp = m.to_name or m.to_org
    frm = f"{from_disp} → {to_disp}" if from_disp else f"→ {to_disp}"
    when = f" · {m.when}" if m.when else ""
    corrob = f" · {m.n_sources} sources" if m.n_sources > 1 else ""
    attn = f" · attention {m.attention}" if m.attention else ""
    # the who-matters weight — why a zero-attention lead can still rank (a top
    # contributor's departure is material even with no crowd buzz)
    matters = f" · contributor {m.subject_score:.2f}" if m.subject_score else ""
    head = f"- **{m.person}** {frm}{when}{corrob}{attn}{matters}"
    lines = [head]
    if m.alt_destinations:  # competing candidate destinations (one move story, many claims)
        lines.append(f"  - also reported → {', '.join(m.alt_destinations)} (unconfirmed)")
    if persona == "investment":
        if m.tickers:
            lines.append(f"  - {', '.join(m.tickers)} — _{m.note}_")
        else:
            lines.append(f"  - _{m.note}_")  # private/unknown dest: watch, never a bare guess
    else:
        lines.append(f"  - _who to watch: {m.note}_")
    if m.evidence_url:
        lines.append(f"  - source: {m.evidence_url}")
    if m.review:
        lines.append(f"  - ⚠ **NEEDS MANUAL REVIEW** — {m.review}")
    return lines


def _render_moves(bundle: ReportBundle, persona: str) -> list[str]:
    verified = [m for m in bundle.move_items if m.status == "verified"]
    rumors = [m for m in bundle.move_items if m.status == "rumor"]
    if not verified and not rumors:
        return []
    lines = ["## People moves", ""]
    if verified:
        lines.append(f"_{len(verified)} verified moves (citation-gated)._")
        lines.append("")
        for m in verified:
            lines += _render_move(m, persona)
        lines.append("")
    if rumors:
        # labeled, never laundered: rumors live under their own banner, apart from
        # verified items, with the promotion criteria stated. The report is concise
        # (top few by materiality); the dashboard shows the full watch-list.
        shown = rumors[:_RUMOR_SHOWN]
        more = (
            f" (top {len(shown)} of {len(rumors)} — full watch-list in the dashboard)"
            if len(rumors) > len(shown)
            else ""
        )
        lines += [
            "### ⚠️ Unconfirmed signals (rumor tier)",
            "",
            f"_{len(shown)} of {len(rumors)} unverified leads shown{more}, ranked by "
            "MATERIALITY (the subject's contributor score blended with crowd-attention) — so a "
            "top-contributor's departure surfaces even with no web buzz, not just the loudest "
            "name. These become moves only after the citation gate confirms a primary source — "
            "act as WATCH items, not facts._",
            "",
        ]
        for m in shown:
            lines += _render_move(m, persona)
        lines.append("")
    return lines


def _render_materiality(i: InsightItem, persona: str) -> list[str]:
    """The cross-vendor "what to do" — the exact question asked and BOTH vendors'
    verbatim verdicts + rationale, then a concord/contested marker. A contested
    item (the two judges ≥2 apart) is FLAGGED for review, never asserted."""
    m = i.materiality.get(persona)
    if not m:
        return []
    lines = [f"  What to do — asked: _{m.question}_"]
    for v in m.verdicts:
        lines.append(f"    · {v.vendor}: **{v.verdict}** ({v.score}/5) — {v.rationale}")
    others = " vs ".join(v.verdict for v in m.verdicts)
    if m.contested:
        lines.append(
            f"    ⚠ **Contested** — the judges disagree by a wide margin ({others}); flagged "
            f"for review, shown at the conservative call (**{m.verdict}**), not asserted."
        )
    elif m.agree:
        lines.append(f"    ✓ Both judges agree: **{m.verdict}**.")
    elif len(m.verdicts) > 1:  # one-notch difference — honest, not a false "concur"
        lines.append(
            f"    ~ Judges differ by one notch ({others}); shown at the conservative "
            f"call (**{m.verdict}**)."
        )
    return lines


def _render_insight(
    i: InsightItem, persona: str, *, show_tickers: bool, companies: dict[str, str] | None = None
) -> list[str]:
    date = f" · {i.event_date}" if i.event_date else ""
    corrob = f" · {i.corroboration} sources" if i.corroboration > 1 else ""
    lines = [
        f"- **[{i.kind}] {i.lab_name}**{date}{corrob} · score {i.score:.2f} ({i.source_tier})",
        f"  {i.summary}",
    ]
    if i.quote and i.quote != i.summary:
        lines.append(f"  > {i.quote}")
    lines.append(f"  — {i.source_url}")
    lines += _render_materiality(i, persona)
    if persona == "investment":
        # For an investor the model release is just the trigger; the payload is the
        # value chain IN WORDS — who one layer down actually captures the economics,
        # and why. So lead with the thesis prose, name the beneficiary, and only then
        # the mechanism tag. (Each development maps to its own family, so NOT deduped.)
        vc = i.value_chain
        names = companies or {}

        def _named(t: str) -> str:
            return f"{t} ({names[t]})" if names.get(t) else t

        if vc and (vc.midlarge or vc.near):
            mids = "; ".join(_named(t) for t in vc.midlarge)
            near = ", ".join(_named(t) for t in vc.near if t not in vc.midlarge)
            gloss = _DIRECTION_GLOSS.get(vc.direction, vc.direction)
            beneficiary = mids or near or "—"
            large = f" Large-cap exposure: {near}." if (mids and near) else ""
            if vc.thesis:
                lines.append(f"  **Investment read.** {vc.thesis}")
            # the LINK: why THIS development maps onto that family (the step between
            # the summary and the names). thesis = family mechanism; this = this dev.
            if vc.rationale:
                lines.append(f"  Why this development maps here: {vc.rationale}")
            lines.append(
                f"  Value accrues to **{vc.accrues}** ({gloss}); the non-obvious "
                f"beneficiary is **{beneficiary}**.{large} "
                f"[{vc.family_name}, confidence {vc.confidence}]"
            )
        elif vc:  # classified but no compute edge (family 'other')
            lines.append(
                "  **Investment read.** No distinct value-chain edge — this is "
                "product/packaging, not a compute shift. Watch, don't trade."
            )
        elif show_tickers and i.tickers:
            # fallback for UNtagged developments: the coarse lab proxy, deduped
            # per lab, direction explicitly unassessed (not a call).
            lines.append(f"  Lab proxies (direction unassessed): {', '.join(i.tickers)}")
    return lines


def select_lead(insights: tuple[InsightItem, ...], persona: str) -> list[InsightItem]:
    """THE lead selection — persona kind-priority + score, with per-kind and
    per-lab diversity caps, capped at _INSIGHTS_SHOWN. Public and pure so the
    dashboard export uses the SAME definition as the rendered reports: what a
    reader sees in the UI is exactly the report lead, one selection rule."""
    priority = _INSIGHT_PRIORITY[persona]
    rank = {k: i for i, k in enumerate(priority)}

    # Re-rank by the per-persona MATERIALITY verdict (Option B) FIRST, then the
    # persona kind-priority, then the deterministic signal score. A judged item
    # (consensus 1-5) leads over kind/score alone, so a buried-but-material
    # development (DeepSeek-V4-class) rises over engagement buzz. Unjudged items
    # (consensus 0 — e.g. before a scoring pass, or a --top slice's tail) fall
    # back to the prior kind+score ordering, so behavior is unchanged until scored.
    def _mat_score(i: InsightItem) -> int:
        m = i.materiality.get(persona)
        return m.score if m else 0

    ordered = sorted(
        insights,
        key=lambda i: (-_mat_score(i), rank.get(i.kind, len(priority)), -i.score),
    )
    shown: list[InsightItem] = []
    per_kind: dict[str, int] = {}
    per_lab: dict[str, int] = {}
    for item in ordered:  # diversity caps: no kind and no lab monopolizes the lead
        if per_kind.get(item.kind, 0) >= _PER_KIND_CAP:
            continue
        if per_lab.get(item.lab_key, 0) >= _PER_LAB_CAP:
            continue
        per_kind[item.kind] = per_kind.get(item.kind, 0) + 1
        per_lab[item.lab_key] = per_lab.get(item.lab_key, 0) + 1
        shown.append(item)
        if len(shown) >= _INSIGHTS_SHOWN:
            break
    return shown


def _render_insights(bundle: ReportBundle, persona: str) -> list[str]:
    if not bundle.insights:
        return []
    shown = select_lead(bundle.insights, persona)
    lines = [
        "## Recent developments — last 90 days",
        "",
        # truthful denominator (review fix): bundle.insights IS the full
        # quality-gated pool; selection here = persona kind-priority + score +
        # per-kind/per-lab diversity caps — say so, don't imply a bigger filter.
        f"_{len(shown)} shown of {len(bundle.insights)} quality-gated developments "
        "(dated, in-window, above the score floor) — selected by persona-ordered "
        "kind priority and score, with per-kind and per-lab diversity caps; every "
        "item carries its verbatim source span._",
        "",
    ]
    seen_labs: set[str] = set()
    for i in shown:
        first_for_lab = i.lab_key not in seen_labs
        seen_labs.add(i.lab_key)
        lines += _render_insight(i, persona, show_tickers=first_for_lab, companies=bundle.companies)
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


def _render_movements_appendix(bundle: ReportBundle, persona: str) -> list[str]:
    """The citation-burst movements, demoted to a methodology appendix (F5: the
    live lead is current; this analysis is preserved, vintage-stamped, at the
    end). Skipped entirely when the bundle carries no movements. The banner,
    count line, and empty-case notice moved here VERBATIM from the header."""
    ctx = bundle.context
    if ctx.total_movements == 0:
        return []
    shown = _cleared(bundle, persona)
    lines = ["## Appendix — movements (citation-burst detector)", ""]
    if ctx.is_backtest:
        lines += [
            "> ⚠️ **Backtest demonstration, not a live feed.** Every movement below "
            "was surfaced by replaying the 2023–24 citation record through the detector "
            "(channel `s2`). It shows what the system *would* have flagged in-window; "
            "the insights are real but historical.",
            "",
        ]
    lines += [
        f"**{len(shown)} of {ctx.total_movements}** movements cleared the materiality bar "
        f"(persona score ≥ {MATERIALITY_FLOOR}); the rest are tracked but withheld as noise.",
        "",
    ]
    if not shown:
        lines.append("_No movements cleared the materiality bar for this persona._")
        lines.append("")
    for i, movement in enumerate(shown, start=1):
        lines += _render_movement(movement, persona, i)
    return lines


def render(bundle: ReportBundle, persona: str) -> str:
    """Render one persona report to Markdown. Order: current intelligence leads
    (recent developments, moves, adoption movers); the citation-burst movement
    analysis closes as a methodology appendix."""
    if persona not in PERSONAS:
        raise ValueError(f"unknown persona: {persona!r} (known: {PERSONAS})")
    lines = _header(bundle, persona)
    lines += _render_insights(bundle, persona)
    lines += _render_moves(bundle, persona)
    lines += _render_movers(bundle, persona)
    lines += _render_movements_appendix(bundle, persona)
    lines += _footer(bundle)
    return "\n".join(lines).rstrip() + "\n"
