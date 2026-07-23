"""A/B the lead verifier across models (config/models.yaml `candidates`) — with stats.

Both arms see the SAME unverified queue and NEITHER flips status (apply=False):
a comparison must not mutate what it measures. Output: per-lead verdict matrix,
agreement rate, and per-model cost/token stats straight from the llm_runs ledger
(which records the model per turn). A markdown report lands (git-ignored, local
only) in docs/examples/verifier_comparison.md.

Applying results is a SEPARATE, explicit step:
  --apply-agreement   confirm leads where ALL candidate models independently said
                      confirmed (dual-model agreement — the strongest signal this
                      harness can produce); everything else stays queued.

SPENDS ONLY WITH --live (hard-capped by llm.budget.CEILING_USD).

  uv run python scripts/verifier_compare.py                 # dry: plan + estimate
  uv run python scripts/verifier_compare.py --live          # run all candidates
  uv run python scripts/verifier_compare.py --live --apply-agreement
"""

from __future__ import annotations

import argparse
import logging
import os
import sys
from datetime import UTC, datetime
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s %(message)s")
logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("LiteLLM").setLevel(logging.WARNING)

from frontier_intel.llm import budget  # noqa: E402
from frontier_intel.llm.models_config import task_candidates  # noqa: E402
from frontier_intel.moves.agent import run_lead_verification  # noqa: E402
from frontier_intel.registry.leads import load_leads, set_status  # noqa: E402
from frontier_intel.storage import connect  # noqa: E402

REPORT = Path("docs/examples/verifier_comparison.md")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--live", action="store_true")
    ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--apply-agreement", action="store_true",
                    help="after comparing, confirm leads where ALL models said confirmed")
    args = ap.parse_args()

    conn = connect()
    models = task_candidates("moves_verify")
    queue = load_leads(conn, status="unverified")
    if args.limit:
        queue = queue[: args.limit]

    if not args.live:
        print(f"DRY RUN — {len(models)} models x {len(queue)} leads:")
        for m in models:
            print(f"  - {m}")
        for r in queue[:15]:
            print(f"  [{r['id']:>4}] {r['person']:26} -> {r['to_org']}")
        print(f"\nestimate: opus ~$0.18/lead, gemini ~$0.05-0.10/lead (unmeasured); "
              f"budget ${budget.spent_usd(conn):.2f}/{budget.CEILING_USD:.2f}")
        return

    from frontier_intel.llm.client import make_live_caller

    caller = make_live_caller(conn)
    spend_before = budget.spent_usd(conn)
    by_model: dict[str, dict[int, object]] = {}
    for model in models:
        print(f"\n=== arm: {model} ===")
        outcomes = run_lead_verification(
            conn, caller, model=model, limit=args.limit, apply=False
        )
        by_model[model] = {o.lead_id: o for o in outcomes}
        for o in outcomes:
            url = f"  {o.source_url[:56]}" if o.source_url else ""
            print(f"  [{o.lead_id:>4}] {o.person:26} {o.verdict.upper():12}{url}")

    # --- stats -------------------------------------------------------------
    lead_ids = sorted({lid for arm in by_model.values() for lid in arm})
    lead_by_id = {r["id"]: r for r in queue}
    agree = sum(
        1 for lid in lead_ids
        if len({arm[lid].verdict for arm in by_model.values() if lid in arm}) == 1
    )
    ledger = {
        m: conn.execute(
            """SELECT COUNT(*) turns, COALESCE(SUM(cost_usd),0) cost,
                      COALESCE(SUM(input_tokens),0) tin, COALESCE(SUM(output_tokens),0) tout
               FROM llm_runs WHERE task='moves_verify' AND model=?""",
            (m,),
        ).fetchone()
        for m in models
    }

    now = datetime.now(UTC).strftime("%Y-%m-%d %H:%M UTC")
    lines = [
        "# Verifier model comparison — move_leads A/B",
        "",
        f"_Run: {now} · {len(models)} models x {len(lead_ids)} leads · "
        "both arms saw the identical unverified queue; neither flipped status "
        "(`apply=False`). Costs from the llm_runs ledger (NB: Google bills grounded "
        "search queries separately server-side; token costs only here)._",
        "",
        "## Verdict matrix",
        "",
        "| lead | person | claim |" + "".join(f" {m.split('/')[-1]} |" for m in models),
        "|---|---|---|" + "---|" * len(models),
    ]
    for lid in lead_ids:
        lead = lead_by_id.get(lid, {})
        claim = f"{lead.get('from_org') or '?'} → {lead.get('to_org')}"
        row = f"| {lid} | {lead.get('person')} | {claim} |"
        for m in models:
            o = by_model[m].get(lid)
            cell = o.verdict if o else "—"
            if o and o.source_url:
                cell += " ✓cited"
            row += f" {cell} |"
        lines.append(row)
    lines += [
        "",
        "## Agreement",
        "",
        f"- **{agree}/{len(lead_ids)} leads with unanimous verdicts** "
        f"({100 * agree / max(len(lead_ids), 1):.0f}%)",
        "",
        "## Cost / tokens (this task, cumulative per model)",
        "",
        "| model | turns | input tok | output tok | cost |",
        "|---|---|---|---|---|",
    ]
    for m in models:
        r = ledger[m]
        lines.append(
            f"| {m} | {r['turns']} | {r['tin']:,} | {r['tout']:,} | ${r['cost']:.3f} |"
        )
    lines += [
        "",
        f"_Total run spend: ${budget.spent_usd(conn) - spend_before:.3f} · "
        f"budget after: ${budget.spent_usd(conn):.2f}/{budget.CEILING_USD:.2f}_",
        "",
        "## Method",
        "",
        "- Anthropic arm: bounded tool-loop with server-side `web_search` + terminal "
        "`submit_verdict` (function tool).",
        "- Gemini arm: single grounded turn (`googleSearch`) with JSON-in-text verdict, "
        "validated client-side against the same schema.",
        "- Both arms pass the SAME downstream gates: cite-or-drop (confirmed/refuted "
        "require a URL) and corroboration (the cited page must fetch and mention the "
        "person, accent-folded).",
        "- `--apply-agreement` confirms only leads where ALL models independently said "
        "confirmed: no single model family both asserts and confirms a fact.",
    ]
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"\nagreement: {agree}/{len(lead_ids)} · report -> {REPORT}")

    if args.apply_agreement:
        applied = 0
        for lid in lead_ids:
            arms = [arm.get(lid) for arm in by_model.values()]
            if all(o and o.verdict == "confirmed" for o in arms):
                best = next(o for o in arms if o.source_url)
                set_status(conn, lid, "confirmed",
                           evidence_url=best.source_url, when_hint=best.date)
                applied += 1
        conn.commit()
        print(f"dual-model agreement applied: {applied} lead(s) confirmed")


if __name__ == "__main__":
    main()
