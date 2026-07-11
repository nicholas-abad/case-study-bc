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
        return escape_velocity_windowed(weekly, quantile_curve(series, cfg.quantile))
    if cfg.detector == "accel":
        raw = prior_cohort_series(papers, paper.year, lag, lambda s: s)
        if not raw:
            return None
        return acceleration(
            weekly, raw, rank_quantile=cfg.quantile, surge_multiple=cfg.surge_multiple or 4.0
        )
    raise ValueError(cfg.detector)


def run(conn: sqlite3.Connection, lags: tuple[int, ...] = (0, 7, 14)) -> dict:
    """Full sweep. Returns a results dict the report renderer consumes."""
    protocol = yaml.safe_load((LABELS_DIR / "protocol.yaml").read_text())
    breakouts = yaml.safe_load((LABELS_DIR / "breakouts.yaml").read_text())
    papers = load_papers(conn, lags)

    grid: list[Config] = []
    for q in (0.90, 0.95):
        grid.append(Config("escape", q))
        grid.append(Config("windowed", q))
    for q, s in product((0.95, 0.99), (3.0, 4.0, 6.0)):
        grid.append(Config("accel", q, surge_multiple=s))

    labels = {lb["id"]: lb for lb in breakouts["labels"]}
    ranges = protocol["breakout_ranges"]
    anchors_by_label: dict[str, list[str]] = {
        lid: [str(a["arxiv"]) for a in lb["anchor_papers"]] for lid, lb in labels.items()
    }

    results: dict = {"configs": {}, "meta": {}}
    cohort_papers = [p for p in papers.values() if p.role == "cohort"]
    results["meta"]["n_cohort"] = len(cohort_papers)
    results["meta"]["n_missing_v1"] = None  # filled by caller if desired

    for cfg in grid:
        for lag in lags:
            entry = {"cohort_flags": 0, "cohort_n": 0, "labels": {}, "controls": {}}
            # cohort flag rate within the 52-week horizon
            for p in cohort_papers:
                fire = first_fire(p, cfg, papers, lag)
                if prior_cohort_series(papers, p.year, lag, cumulative):
                    entry["cohort_n"] += 1
                    if fire and fire.week < FLAG_HORIZON_WEEKS:
                        entry["cohort_flags"] += 1
            # labels: earliest fire among anchors (protocol multi_anchor_rule)
            for lid, anchor_ids in anchors_by_label.items():
                fires = []
                for aid in anchor_ids:
                    p = papers.get(aid)
                    if p is None:
                        continue
                    fire = first_fire(p, cfg, papers, lag)
                    if fire:
                        fire_date = p.v1 + timedelta(weeks=fire.week)
                        gated = hn_gate(fire_date, hn_dates(conn, aid)) if cfg.gate else True
                        if gated:
                            fires.append((fire_date, aid, fire))
                if fires:
                    fire_date, aid, fire = min(fires)
                    r = ranges[lid]
                    entry["labels"][lid] = {
                        "fire_date": fire_date.isoformat(),
                        "anchor": aid,
                        "week": fire.week,
                        "lead_vs_registered": (
                            date.fromisoformat(str(r["registered_point"])) - fire_date
                        ).days,
                        "lead_vs_earliest": (
                            date.fromisoformat(str(r["earliest_defensible"])) - fire_date
                        ).days,
                        "lead_vs_latest": (
                            date.fromisoformat(str(r["latest_defensible"])) - fire_date
                        ).days,
                    }
                else:
                    entry["labels"][lid] = None
            # curated controls (alert-allocation, not FPR)
            for p in papers.values():
                if p.role != "control":
                    continue
                fire = first_fire(p, cfg, papers, lag)
                entry["controls"][p.label_id] = fire.week if fire else None
            results["configs"][(cfg.name(), lag)] = entry
    return results
