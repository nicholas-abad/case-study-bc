"""Run the full backtest pipeline: load pages -> roster -> harness -> report.

Prerequisites (idempotent, run in order if not yet done):
  1. scripts/acquire_s2_labels.py       (label/control citation pages)
  2. scripts/sample_cohort.py           (frozen cohort draw)
  3. scripts/acquire_s2_cohort.py       (cohort citation pages)
  4. scripts/build_backtest_citations.py (load + v1 dates)
  5. scripts/build_backtest_roster.py   (roster + own v1 dates)

Usage: uv run python scripts/run_backtest.py
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))  # eval/ is not a package

from eval.harness import run  # noqa: E402
from eval.report import render  # noqa: E402

from frontier_intel.storage import connect  # noqa: E402

OUT = Path("eval/reports/backtest_v1.md")


def main() -> None:
    conn = connect()
    n_edges = conn.execute(
        "SELECT COUNT(*) c FROM backtest_citations WHERE citing_v1_date IS NOT NULL"
    ).fetchone()["c"]
    n_papers = conn.execute("SELECT COUNT(*) c FROM backtest_papers").fetchone()["c"]
    print(f"[backtest] {n_papers} roster papers, {n_edges} dated citation edges")
    if not n_edges:
        raise SystemExit("no dated edges — run the acquisition/build scripts first")

    results = run(conn)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(render(results, command="uv run python scripts/run_backtest.py"))
    print(f"[backtest] report -> {OUT}")


if __name__ == "__main__":
    main()
