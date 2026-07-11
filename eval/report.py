"""[PURE] Render harness results into eval/reports/backtest_v1.md.

Framing rules come from protocol.yaml (threshold_selection.reporting/framing):
the sensitivity surface is the headline; the ex-ante operating rule picks
configs by cohort budget alone; label outcomes are case studies with
lead-time RANGES; curated controls are an alert-allocation ratio, never an
FPR; GRPO is excluded from acceleration recall (design case).
"""

from __future__ import annotations

import subprocess
from datetime import UTC, datetime

from frontier_intel.detection.detectors import ACCEL_COUNT_FLOOR  # noqa: F401 (documented)

COHORT_BUDGET = 0.05
GRPO_ID = "grpo-r1"


def _git_rev() -> str:
    try:
        return subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True, check=True
        ).stdout.strip()
    except Exception:
        return "unknown"


def render(results: dict, *, command: str) -> str:
    meta = results["meta"]
    lines: list[str] = []
    add = lines.append
    add("# Backtest v1 — S2-reconstructed citation streams")
    add("")
    add(
        f"Generated {datetime.now(UTC).strftime('%Y-%m-%d %H:%M UTC')} · "
        f"git `{_git_rev()}` · command `{command}`"
    )
    add("")
    add(
        "**Read this first:** every number here is the S2-BASED VARIANT "
        "(cohort-relative counts; the live system computes share-of-attention — "
        "protocol.yaml: cohort.statistic_variant). Results are 5 pre-registered "
        "case studies plus a false-alarm calibration on the random cohort — "
        "NOT a validated recall claim. The 0-day availability-lag column is an "
        "optimistic bound. GRPO is the acceleration detector's design case and "
        "is excluded from its recall (footnoted where it fires)."
    )
    add("")
    add(
        f"Cohort: {meta['n_cohort']} random papers (frozen sample, "
        "eval/labels/cohort_ids.txt); curves from strictly-prior year-cohorts; "
        "papers whose prior-cohort is empty are excluded from that column "
        "(effective n varies and is shown)."
    )
    add("")

    # ---- sensitivity surface ------------------------------------------------
    add("## Sensitivity surface (headline result)")
    add("")
    add(
        "| config | lag | cohort flag rate (52wk) | within budget (<=5%)? | "
        "labels fired | controls fired |"
    )
    add("|---|---|---|---|---|---|")
    for (name, lag), entry in sorted(results["configs"].items()):
        n = entry["cohort_n"]
        rate = entry["cohort_flags"] / n if n else float("nan")
        fired = [lid for lid, r in entry["labels"].items() if r is not None]
        # GRPO exclusion for acceleration configs (protocol: design case)
        display_fired = [
            f"{lid}*" if lid == GRPO_ID and name.startswith("accel") else lid for lid in fired
        ]
        controls_fired = [cid for cid, w in entry["controls"].items() if w is not None]
        budget_ok = "YES" if (n and rate <= COHORT_BUDGET) else "no"
        add(
            f"| {name} | {lag}d | {entry['cohort_flags']}/{n} ({rate:.1%}) | {budget_ok} "
            f"| {', '.join(display_fired) or '—'} | {', '.join(controls_fired) or '—'} |"
        )
    add("")
    add("`*` = GRPO under an acceleration config: design case, excluded from recall.")
    add("")

    # ---- per-label case studies --------------------------------------------
    add("## Case studies (budget-eligible configs only, lag=7d)")
    add("")
    eligible = [
        (name, lag)
        for (name, lag), e in results["configs"].items()
        if lag == 7 and e["cohort_n"] and e["cohort_flags"] / e["cohort_n"] <= COHORT_BUDGET
    ]
    if not eligible:
        add("_No config met the ex-ante cohort budget at lag=7d — reported as-is._")
    for name, lag in sorted(eligible):
        entry = results["configs"][(name, lag)]
        add(f"### {name} (lag {lag}d)")
        add("")
        add(
            "| label | fire date | anchor | age (wk) | lead vs earliest | "
            "lead vs registered | lead vs latest |"
        )
        add("|---|---|---|---|---|---|---|")
        for lid, r in entry["labels"].items():
            if r is None:
                add(f"| {lid} | — no fire — | | | | | |")
                continue
            star = "*" if lid == GRPO_ID and name.startswith("accel") else ""
            add(
                f"| {lid}{star} | {r['fire_date']} | {r['anchor']} | {r['week']} "
                f"| {r['lead_vs_earliest']}d | {r['lead_vs_registered']}d "
                f"| {r['lead_vs_latest']}d |"
            )
        add("")
    add("")
    add("## Caveats (pre-registered; protocol.yaml)")
    add("")
    add(
        "- S2 graph is today's vintage replayed into the past: optimistic bias, "
        "direction known, magnitude bounded by the recall bridge (separate doc)."
    )
    add(
        "- Citing-paper v1 dates: citations are not knowable at v1 (indexing "
        "lag) — hence the lag columns; 0d is the bound, 7d/14d the honest rows."
    )
    add("- arXiv-only citers everywhere: S2 headline citation counts are ~2x the series used here.")
    add(
        "- Curated non-winners measure alert allocation, not correctness — "
        "several of them genuinely burst (that's why they were chosen)."
    )
    add(
        "- n=5 labels: a 5/5 recall has a Clopper-Pearson 95% lower bound of "
        "~48%. These are case studies, not a recall estimate."
    )
    add("")
    return "\n".join(lines)
