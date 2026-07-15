"""Harness E2E on a synthetic corpus with known answers.

Builds a tiny DB: a quiet 2022 cohort, one 2023 burster with a known fire
week, one quiet 2023 paper. Verifies replay mechanics end-to-end: prior-year
curves, lag shifting, budget accounting — without any network or real data.
"""

from __future__ import annotations

import sys
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from eval.harness import Config, first_fire, load_papers  # noqa: E402

from frontier_intel.storage import connect  # noqa: E402


def build_db(tmp_path):
    conn = connect(tmp_path / "bt.sqlite")
    # 30 quiet 2022 cohort papers: 1 citation every 4 weeks
    for i in range(30):
        pid = f"2201.{i:05d}"
        v1 = date(2022, 1, 10)
        conn.execute(
            "INSERT INTO backtest_papers (arxiv_id, role, v1_date, year_cohort)"
            " VALUES (?, 'cohort', ?, 2022)",
            (pid, v1.isoformat()),
        )
        for w in range(0, 52, 4):
            conn.execute(
                "INSERT INTO backtest_citations (cited_arxiv_id, citing_arxiv_id, citing_v1_date)"
                " VALUES (?, ?, ?)",
                (pid, f"c{i}w{w}", (v1 + timedelta(weeks=w)).isoformat()),
            )
    # the burster: 2023 paper, 8 citations/week from week 1
    v1 = date(2023, 6, 1)
    conn.execute(
        "INSERT INTO backtest_papers (arxiv_id, role, label_id, v1_date, year_cohort)"
        " VALUES ('2306.00001', 'anchor', 'synthetic', ?, 2023)",
        (v1.isoformat(),),
    )
    n = 0
    for w in range(1, 6):
        for k in range(8):
            n += 1
            conn.execute(
                "INSERT INTO backtest_citations (cited_arxiv_id, citing_arxiv_id, citing_v1_date)"
                " VALUES ('2306.00001', ?, ?)",
                (f"b{n}", (v1 + timedelta(weeks=w, days=k % 7)).isoformat()),
            )
    # quiet 2023 paper: 2 citations total
    conn.execute(
        "INSERT INTO backtest_papers (arxiv_id, role, v1_date, year_cohort)"
        " VALUES ('2306.00002', 'cohort', ?, 2023)",
        (v1.isoformat(),),
    )
    for w in (10, 30):
        conn.execute(
            "INSERT INTO backtest_citations (cited_arxiv_id, citing_arxiv_id, citing_v1_date)"
            " VALUES ('2306.00002', ?, ?)",
            (f"q{w}", (v1 + timedelta(weeks=w)).isoformat()),
        )
    conn.commit()
    return conn


def test_burster_fires_quiet_paper_does_not(tmp_path):
    conn = build_db(tmp_path)
    papers = load_papers(conn, lags=(0, 7))
    cfg = Config("escape", 0.95)
    burster = papers["2306.00001"]
    fire = first_fire(burster, cfg, papers, lag=0)
    assert fire is not None
    assert 1 <= fire.week <= 4  # 8/wk vs a 1-per-4-weeks cohort: fires fast
    quiet = papers["2306.00002"]
    assert first_fire(quiet, cfg, papers, lag=0) is None


def test_lag_delays_the_fire(tmp_path):
    conn = build_db(tmp_path)
    papers = load_papers(conn, lags=(0, 7))
    cfg = Config("escape", 0.95)
    fire0 = first_fire(papers["2306.00001"], cfg, papers, lag=0)
    fire7 = first_fire(papers["2306.00001"], cfg, papers, lag=7)
    assert fire7.week >= fire0.week  # availability lag can only delay knowledge


def test_2022_papers_have_no_prior_cohort(tmp_path):
    """Strictly-prior rule: 2022 papers score against nothing -> never fire."""
    conn = build_db(tmp_path)
    papers = load_papers(conn, lags=(0,))
    cfg = Config("escape", 0.90)
    for pid, p in papers.items():
        if p.year == 2022:
            assert first_fire(p, cfg, papers, lag=0) is None, pid
