"""[PURE] Frozen-clock backtest harness.

Replays the pre-registered labels (eval/labels/) against S2-reconstructed
citation streams (backtest_citations), enforcing the protocol frozen in
eval/labels/protocol.yaml:

  * event time = citing paper's arXiv v1 date; availability lags 0/7/14d
    all reported (0-lag is the optimistic bound)
  * curves from STRICTLY PRIOR year-cohorts only (no post-t information)
  * strict-> tie rule (lives in detection/)
  * gate window [-14, 0] (backward only; lives in detection/gates.py)
  * ex-ante operating rule: <=5% of cohort papers flagged in first 52 weeks
  * headline = full sensitivity surface + leave-one-out recall; lead times
    as ranges against pre-registered earliest/latest defensible breakouts
  * GRPO excluded from the acceleration detector's recall (design case)

Reads the SQLite DB and label YAMLs; no HTTP, no LLM (zone contract).
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass, field
from datetime import date, timedelta
from itertools import product
from pathlib import Path

import yaml

from frontier_intel.detection.cohorts import (
    cumulative,
    quantile_curve,
    trailing_window,
)
from frontier_intel.detection.detectors import (
    Fire,
    acceleration,
    acceleration_rank_tests,
    escape_velocity,
    escape_velocity_windowed,
)
from frontier_intel.detection.gates import hn_gate

LABELS_DIR = Path("eval/labels")
MAX_WEEKS = 104
FLAG_HORIZON_WEEKS = 52  # protocol.yaml: metrics.false_burst_unit
COHORT_BUDGET = 0.05  # protocol.yaml: threshold_selection.rule


@dataclass(frozen=True)
class Config:
    detector: str  # 'escape' | 'windowed' | 'accel'
    quantile: float  # curve/rank quantile
    surge_multiple: float | None = None  # accel only
    gate: bool = False

    def name(self) -> str:
        parts = [self.detector, f"q{self.quantile}"]
        if self.surge_multiple:
            parts.append(f"s{self.surge_multiple}")
        if self.gate:
            parts.append("gated")
        return "-".join(parts)


@dataclass
class PaperData:
    arxiv_id: str
    role: str
    label_id: str | None
    v1: date
    year: int
    weekly: dict[int, list[int]] = field(default_factory=dict)  # lag -> series


def load_papers(conn: sqlite3.Connection, lags: tuple[int, ...]) -> dict[str, PaperData]:
    papers: dict[str, PaperData] = {}
    for row in conn.execute(
        "SELECT arxiv_id, role, label_id, v1_date, year_cohort FROM backtest_papers"
        " WHERE v1_date IS NOT NULL"
    ):
        papers[row["arxiv_id"]] = PaperData(
            arxiv_id=row["arxiv_id"],
            role=row["role"],
            label_id=row["label_id"],
            v1=date.fromisoformat(row["v1_date"][:10]),
            year=row["year_cohort"],
        )
    for row in conn.execute(
        "SELECT cited_arxiv_id, citing_v1_date FROM backtest_citations"
        " WHERE citing_v1_date IS NOT NULL"
    ):
        paper = papers.get(row["cited_arxiv_id"])
        if paper is None:
            continue
        d = date.fromisoformat(row["citing_v1_date"][:10])
        for lag in lags:
            paper.weekly.setdefault(lag, [])
            # store dates; bin later (lag shifts availability, not the event)
            paper.weekly[lag].append((d + timedelta(days=lag) - paper.v1).days)
    # bin day-offsets into weekly counts
    for paper in papers.values():
        for lag in lags:
            days = paper.weekly.get(lag, [])
            counts = [0] * MAX_WEEKS
            for day_off in days:
                week = day_off // 7
                if 0 <= week < MAX_WEEKS:
                    counts[week] += 1
            paper.weekly[lag] = counts
    return papers


def hn_dates(conn: sqlite3.Connection, arxiv_id: str) -> list[date]:
    return [
        date.fromisoformat(r["event_at"][:10])
        for r in conn.execute(
            "SELECT event_at FROM signals WHERE arxiv_id = ? AND source = 'hn'", (arxiv_id,)
        )
    ]


def prior_cohort_series(
    papers: dict[str, PaperData], year: int, lag: int, transform
) -> list[list[int]]:
    """Cohort series from STRICTLY PRIOR year-cohorts (protocol)."""
    return [
        transform(p.weekly[lag])
        for p in papers.values()
        if p.role == "cohort" and p.year is not None and p.year < year
    ]


def first_fire(paper: PaperData, cfg: Config, papers, lag: int) -> Fire | None:
    weekly = paper.weekly[lag]
    if cfg.detector == "escape":
        series = prior_cohort_series(papers, paper.year, lag, cumulative)
        if not series:
            return None
        return escape_velocity(weekly, quantile_curve(series, cfg.quantile))
    if cfg.detector == "windowed":
        series = prior_cohort_series(papers, paper.year, lag, trailing_window)
        if not series:
            return None
        # monotone=False: trailing-window quantiles legitimately decline with
        # age; running-max smoothing measured the wrong statistic (C4)
        return escape_velocity_windowed(
            weekly, quantile_curve(series, cfg.quantile, monotone=False)
        )
    if cfg.detector == "accel":
        raw = prior_cohort_series(papers, paper.year, lag, lambda s: s)
        if not raw:
            return None
        return acceleration(
            weekly, raw, rank_quantile=cfg.quantile, surge_multiple=cfg.surge_multiple or 4.0
        )
    raise ValueError(cfg.detector)


def fire_to_date(paper: PaperData, week: int) -> date:
    """END-of-week convention: a week-w fire uses the FULL week-w bin, so the
    earliest honest alert date is the day after the bin closes (PR #4 review,
    C1 — week-start stamping let up to 6 days of post-t evidence into every
    lead time)."""
    return paper.v1 + timedelta(days=7 * (week + 1))


def run(conn: sqlite3.Connection, lags: tuple[int, ...] = (0, 7, 14)) -> dict:
    """Full sweep. Returns a results dict the report renderer consumes."""
    protocol = yaml.safe_load((LABELS_DIR / "protocol.yaml").read_text())
    breakouts = yaml.safe_load((LABELS_DIR / "breakouts.yaml").read_text())
    papers = load_papers(conn, lags)

    # Gate 2x2 (protocol: scoring.corroboration_gate): every accel config —
    # the budget-eligible family — runs gated AND ungated. Gate semantics:
    # applied at the FIRST statistical fire; no HN signal in [-14, 0] of the
    # fire date suppresses the alert entirely (conservative for recall;
    # amendment A3 in protocol.yaml).
    grid: list[Config] = []
    for q in (0.90, 0.95):
        grid.append(Config("escape", q))
        grid.append(Config("windowed", q))
    for q, s in product((0.95, 0.99), (3.0, 4.0, 6.0)):
        grid.append(Config("accel", q, surge_multiple=s))
        grid.append(Config("accel", q, surge_multiple=s, gate=True))

    labels = {lb["id"]: lb for lb in breakouts["labels"]}
    ranges = protocol["breakout_ranges"]
    anchors_by_label: dict[str, list[str]] = {
        lid: [str(a["arxiv"]) for a in lb["anchor_papers"]] for lid, lb in labels.items()
    }

    hn_cache: dict[str, list[date]] = {}

    def hn_for(arxiv_id: str) -> list[date]:
        if arxiv_id not in hn_cache:
            hn_cache[arxiv_id] = hn_dates(conn, arxiv_id)
        return hn_cache[arxiv_id]

    def passes_gate(p: PaperData, fire_week: int) -> bool:
        return hn_gate(fire_to_date(p, fire_week), hn_for(p.arxiv_id))

    results: dict = {"configs": {}, "meta": {}}
    cohort_papers = [p for p in papers.values() if p.role == "cohort"]
    results["meta"]["n_cohort"] = len(cohort_papers)
    results["meta"]["n_missing_v1"] = conn.execute(
        "SELECT COUNT(*) c FROM backtest_citations WHERE citing_v1_date IS NULL"
    ).fetchone()["c"]
    results["meta"]["n_edges"] = conn.execute(
        "SELECT COUNT(*) c FROM backtest_citations"
    ).fetchone()["c"]
    # effective n of the prior-year curve per scored year-cohort
    results["meta"]["curve_n_by_year"] = {
        year: len(prior_cohort_series(papers, year, lags[0], cumulative))
        for year in sorted({p.year for p in papers.values() if p.year})
    }

    for cfg in grid:
        for lag in lags:
            entry = {
                "cohort_flags": 0,
                "cohort_n": 0,
                "rank_tests": 0,  # cells reaching the rank check (accel only)
                "labels": {},
                "controls": {},
            }
            for p in cohort_papers:
                if not prior_cohort_series(papers, p.year, lag, cumulative):
                    continue
                entry["cohort_n"] += 1
                if cfg.detector == "accel":
                    entry["rank_tests"] += acceleration_rank_tests(
                        p.weekly[lag],
                        surge_multiple=cfg.surge_multiple or 4.0,
                        upto_week=FLAG_HORIZON_WEEKS - 1,
                    )
                fire = first_fire(p, cfg, papers, lag)
                if fire and fire.week < FLAG_HORIZON_WEEKS:
                    if not cfg.gate or passes_gate(p, fire.week):
                        entry["cohort_flags"] += 1
            # labels: earliest fire among anchors (protocol multi_anchor_rule);
            # win condition (breakouts.yaml): fire within [anchor, breakout] —
            # enforced via in_window, surfaced separately from any-fire.
            for lid, anchor_ids in anchors_by_label.items():
                fires = []
                for aid in anchor_ids:
                    p = papers.get(aid)
                    if p is None:
                        continue
                    fire = first_fire(p, cfg, papers, lag)
                    if fire and (not cfg.gate or passes_gate(p, fire.week)):
                        fires.append((fire_to_date(p, fire.week), aid, fire))
                if fires:
                    fire_date, aid, fire = min(fires)
                    r = ranges[lid]
                    latest = date.fromisoformat(str(r["latest_defensible"]))
                    entry["labels"][lid] = {
                        "fire_date": fire_date.isoformat(),
                        "anchor": aid,
                        "week": fire.week,
                        "in_window": fire_date <= latest,
                        "lead_vs_registered": (
                            date.fromisoformat(str(r["registered_point"])) - fire_date
                        ).days,
                        "lead_vs_earliest": (
                            date.fromisoformat(str(r["earliest_defensible"])) - fire_date
                        ).days,
                        "lead_vs_latest": (latest - fire_date).days,
                    }
                else:
                    entry["labels"][lid] = None
            # curated controls (alert-allocation, not FPR); earliest fire if
            # a control ever gains multiple anchors (PR #4 review, S3)
            control_fires: dict[str, int] = {}
            for p in papers.values():
                if p.role != "control":
                    continue
                fire = first_fire(p, cfg, papers, lag)
                if fire and (not cfg.gate or passes_gate(p, fire.week)):
                    prev = control_fires.get(p.label_id)
                    control_fires[p.label_id] = min(fire.week, prev) if prev else fire.week
                else:
                    control_fires.setdefault(p.label_id, None)
            entry["controls"] = control_fires
            results["configs"][(cfg.name(), lag)] = entry

    results["loo"] = leave_one_out(results, list(anchors_by_label), lag=7)
    return results


def leave_one_out(results: dict, label_ids: list[str], *, lag: int) -> dict:
    """Protocol threshold_selection.reporting: tune on 4 labels under the
    ex-ante budget rule, score the held-out 5th, all folds.

    Selector (amendment A4): among UNGATED configs within the cohort budget,
    maximize in-window fires on the 4 training labels; tie-break lower
    cohort flag rate. The held-out label scores 1 if it fires in-window.
    """
    eligible = []
    for (name, cfg_lag), e in results["configs"].items():
        if cfg_lag != lag or "gated" in name or not e["cohort_n"]:
            continue
        rate = e["cohort_flags"] / e["cohort_n"]
        if rate <= COHORT_BUDGET:
            eligible.append((name, rate, e))
    folds = {}
    for held_out in label_ids:
        train = [lid for lid in label_ids if lid != held_out]

        def score(item, train=tuple(train)):
            name, rate, e = item
            wins = sum(1 for lid in train if (r := e["labels"].get(lid)) and r["in_window"])
            return (-wins, rate)

        if not eligible:
            folds[held_out] = {"config": None, "hit": False}
            continue
        best_name, _, best_entry = min(eligible, key=score)
        r = best_entry["labels"].get(held_out)
        folds[held_out] = {"config": best_name, "hit": bool(r and r["in_window"])}
    hits = sum(1 for f in folds.values() if f["hit"])
    return {"folds": folds, "recall": f"{hits}/{len(label_ids)}"}
