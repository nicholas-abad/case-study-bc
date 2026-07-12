"""Render harness results into eval/reports/backtest_v1.md.

NOT a pure module: stamps git rev + wall-clock time (deliberately — the
report must say when and from what code it was generated).

Framing rules come from protocol.yaml (+ its dated amendments): sensitivity
surface headline with the pre-registered WIN CONDITION applied (fire within
[anchor, latest-defensible breakout] — late fires are misses); gate ON/OFF
2x2; leave-one-out recall; expected-null-fires next to observed; lead-time
ranges; curated controls as alert-allocation; GRPO excluded from
acceleration recall (design case).
"""

from __future__ import annotations

import subprocess
from datetime import UTC, datetime

from frontier_intel.detection.detectors import ACCEL_COUNT_FLOOR

COHORT_BUDGET = 0.05
GRPO_ID = "grpo-r1"


def _git_rev() -> str:
    try:
        return subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True, check=True
        ).stdout.strip()
    except Exception:
        return "unknown"


def _wins(entry: dict, accel: bool) -> list[str]:
    """Labels that fired IN-WINDOW (the pre-registered win condition), with
    GRPO asterisked under acceleration configs (design case)."""
    out = []
    for lid, r in entry["labels"].items():
        if r is None or not r["in_window"]:
            continue
        out.append(f"{lid}*" if lid == GRPO_ID and accel else lid)
    return out


def _late(entry: dict) -> list[str]:
    return [lid for lid, r in entry["labels"].items() if r is not None and not r["in_window"]]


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
        "**Read this first:** every number is the S2-BASED VARIANT "
        "(cohort-relative counts; live computes share-of-attention). These are "
        "5 pre-registered case studies plus a false-alarm calibration — NOT a "
        "validated recall claim. Fire dates use the END-OF-WEEK convention "
        "(the day after the triggering week's bin closes — no post-t evidence "
        "inside any lead time). The 0-day lag column is an optimistic bound. "
        "GRPO is the acceleration detector's design case, excluded from its "
        "recall. 'fired (win)' applies the pre-registered win condition: "
        "fire on or before the latest-defensible breakout; later fires are "
        "listed as late, i.e. misses."
    )
    add("")
    add(
        f"Data: {meta.get('n_edges', '?')} citation edges "
        f"({meta.get('n_missing_v1', '?')} undated, excluded). Cohort: "
        f"{meta['n_cohort']} papers (frozen sample); curves from strictly-"
        "prior year-cohorts. Effective curve n by scored year: "
        + ", ".join(f"{y}→{n}" for y, n in meta.get("curve_n_by_year", {}).items())
        + ". Papers with an empty prior cohort are excluded (2022 cohort scores nothing)."
    )
    add("")

    # ---- sensitivity surface ------------------------------------------------
    add("## Sensitivity surface (headline result)")
    add("")
    add(
        "| config | lag | cohort flag rate (52wk) | budget (<=5%)? | "
        "E[null fires] | wins (in-window) | late fires | controls fired |"
    )
    add("|---|---|---|---|---|---|---|---|")
    for (name, lag), entry in sorted(results["configs"].items()):
        n = entry["cohort_n"]
        rate = entry["cohort_flags"] / n if n else float("nan")
        accel = name.startswith("accel")
        # expected null fires: rank-check cells x (1 - rank quantile)
        if accel and entry.get("rank_tests"):
            q = float(name.split("-q")[1].split("-")[0])
            enull = f"{entry['rank_tests'] * (1 - q):.1f}"
        else:
            enull = "—"
        wins = _wins(entry, accel)
        late = _late(entry)
        controls_fired = [cid for cid, w in entry["controls"].items() if w is not None]
        budget_ok = "YES" if (n and rate <= COHORT_BUDGET) else "no"
        add(
            f"| {name} | {lag}d | {entry['cohort_flags']}/{n} ({rate:.1%}) | {budget_ok} "
            f"| {enull} | {', '.join(wins) or '—'} | {', '.join(late) or '—'} "
            f"| {', '.join(controls_fired) or '—'} |"
        )
    add("")
    add(
        "`*` = GRPO under an acceleration config: design case, excluded from "
        "recall. Gated rows apply the backward-only HN gate at the first "
        "statistical fire (the mandated 2x2 is gated-vs-ungated per config)."
    )
    add("")

    # ---- leave-one-out ------------------------------------------------------
    loo = results.get("loo", {})
    add("## Leave-one-out recall (protocol threshold_selection.reporting)")
    add("")
    add(f"**LOO recall: {loo.get('recall', 'n/a')}** — per fold (config chosen on the other 4):")
    add("")
    add("| held-out label | config selected | in-window hit? |")
    add("|---|---|---|")
    for lid, fold in loo.get("folds", {}).items():
        add(f"| {lid} | {fold['config'] or '—'} | {'YES' if fold['hit'] else 'no'} |")
    add("")

    # ---- per-label case studies --------------------------------------------
    add("## Case studies (budget-eligible ungated configs, lag=7d)")
    add("")
    eligible = [
        (name, lag)
        for (name, lag), e in results["configs"].items()
        if lag == 7
        and "gated" not in name
        and e["cohort_n"]
        and e["cohort_flags"] / e["cohort_n"] <= COHORT_BUDGET
    ]
    if not eligible:
        add("_No config met the ex-ante cohort budget at lag=7d._")
    for name, lag in sorted(eligible):
        entry = results["configs"][(name, lag)]
        add(f"### {name} (lag {lag}d)")
        add("")
        add(
            "| label | fire date | anchor | age (wk) | in window? | "
            "lead vs earliest | lead vs registered | lead vs latest |"
        )
        add("|---|---|---|---|---|---|---|---|")
        for lid, r in entry["labels"].items():
            if r is None:
                add(f"| {lid} | — no fire — | | | | | | |")
                continue
            star = "*" if lid == GRPO_ID and name.startswith("accel") else ""
            add(
                f"| {lid}{star} | {r['fire_date']} | {r['anchor']} | {r['week']} "
                f"| {'YES' if r['in_window'] else 'NO (late = miss)'} "
                f"| {r['lead_vs_earliest']}d | {r['lead_vs_registered']}d "
                f"| {r['lead_vs_latest']}d |"
            )
        add("")
    add("")
    add("## Caveats (pre-registered; protocol.yaml + dated amendments)")
    add("")
    add(
        "- S2 graph is today's vintage replayed into the past: optimistic "
        "bias, magnitude bounded by the recall bridge (separate doc). This "
        "includes citations added only in later paper versions being dated "
        "at the citing paper's v1."
    )
    add(
        "- Citing-paper v1 dates: citations are not knowable at v1 (indexing "
        "lag) — hence the lag columns; 0d is the bound, 7d/14d the honest rows."
    )
    add("- arXiv-only citers everywhere: S2 headline citation counts are ~2x the series used here.")
    add(
        "- The acceleration rank quantile is NON-BINDING at these cohort "
        "sizes: q0.95 and q0.99 rows are identical because the count floor "
        f"(>{ACCEL_COUNT_FLOOR}) and surge conditions dominate — the rank "
        "check passes whenever they do. The floor+surge pair is the real "
        "operating threshold; the duplicate rows are kept to show it."
    )
    add(
        "- Curated non-winners measure alert allocation, not correctness — "
        "several genuinely burst (that's why they were chosen)."
    )
    add(
        "- Cohort sampling is chunked (20-paper runs at random offsets), so "
        "the sample is clustered rather than iid, and overdrawn quarters "
        "truncate deterministically; disclosed rather than resampled."
    )
    add(
        "- n=5 labels: even 5/5 in-window has a Clopper-Pearson 95% lower "
        "bound of ~48%. Case studies, not a recall estimate."
    )
    add("")
    return "\n".join(lines)
