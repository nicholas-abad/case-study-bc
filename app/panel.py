"""Blind pairwise-voting UI for the scoring-validation panel.

Two pages:
  * Vote — one sampled pair at a time, two ANONYMIZED, fame-stripped dossiers
    side by side (no name, no score, no follower count). You pick A / B / tie
    with an optional reason; the verdict persists to `panel_verdicts` as the
    human judge, canonicalized (A = entity_a) with the shown-first entity
    recorded for the position-bias guard.
  * Results — the four panel metrics once verdicts exist.

Run:  uv run streamlit run app/panel.py
The human vote is one judge among the cross-vendor jury — the point is to check
whether the machine majority tracks a human reading the SAME blind evidence.
"""

from __future__ import annotations

import hashlib
import os
import sys
from datetime import UTC, datetime

import streamlit as st

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "src"))

from frontier_intel.panel import analysis  # noqa: E402
from frontier_intel.panel.dossier import build_dossier, render  # noqa: E402
from frontier_intel.storage import connect  # noqa: E402


def _now() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def _present_first_is_a(pair_id: str) -> bool:
    """Deterministic per-pair A/B order for the human, same guard as the jury."""
    return hashlib.sha256(f"{pair_id}|human".encode()).digest()[0] % 2 == 0


def _conn():
    # A fresh connection per rerun: Streamlit runs each rerun on its own thread,
    # and sqlite3 forbids reusing a connection across threads — so caching it
    # (st.cache_resource) raises "objects created in a thread...". connect() is
    # cheap here (schema is IF NOT EXISTS) and each rerun is single-threaded.
    return connect()


def _unvoted_pairs(conn):
    voted = {r["pair_id"] for r in conn.execute(
        "SELECT pair_id FROM panel_verdicts WHERE judge = 'human'"
    )}
    rows = conn.execute(
        "SELECT pair_id, entity_a, entity_b, stratum FROM panel_pairs ORDER BY pair_id"
    ).fetchall()
    return [r for r in rows if r["pair_id"] not in voted]


def _record(conn, pair_id: str, entity_a: int, presented_a: int, ui_choice: str, reason: str):
    if ui_choice == "tie":
        choice = "tie"
    else:
        shown_first = presented_a
        # entity_b is the other one in the pair
        row = conn.execute(
            "SELECT entity_a, entity_b FROM panel_pairs WHERE pair_id = ?", (pair_id,)
        ).fetchone()
        shown_second = row["entity_b"] if shown_first == row["entity_a"] else row["entity_a"]
        winner = shown_first if ui_choice == "A" else shown_second
        choice = "A" if winner == entity_a else "B"
    conn.execute(
        """INSERT OR REPLACE INTO panel_verdicts
           (pair_id, judge, choice, reason, model, run_id, presented_a, created_at)
           VALUES (?, 'human', ?, ?, NULL, NULL, ?, ?)""",
        (pair_id, choice, reason or None, presented_a, _now()),
    )
    conn.commit()


def vote_page(conn):
    st.header("Blind pairwise vote")
    st.caption(
        "Which researcher has been the more important **technical contributor**? "
        "Judge only from the evidence — there are no names, scores, or follower counts. "
        "A lead/first author of a small team is a stronger individual signal than a "
        "middle-of-the-list contributor on a huge report."
    )
    pending = _unvoted_pairs(conn)
    total = conn.execute("SELECT COUNT(*) AS n FROM panel_pairs").fetchone()["n"]
    st.progress((total - len(pending)) / total if total else 0.0,
                text=f"{total - len(pending)} / {total} pairs voted")
    if not pending:
        st.success("All sampled pairs voted. See the Results page.")
        return

    r = pending[0]
    pair_id, ea, eb = r["pair_id"], r["entity_a"], r["entity_b"]
    first_is_a = _present_first_is_a(pair_id)
    shown_first = ea if first_is_a else eb
    shown_second = eb if first_is_a else ea

    st.caption(f"Stratum: `{r['stratum']}`  ·  pair `{pair_id}`")
    c1, c2 = st.columns(2)
    with c1:
        st.text(render(build_dossier(conn, shown_first), "A"))
    with c2:
        st.text(render(build_dossier(conn, shown_second), "B"))

    reason = st.text_input("Reason (optional, one line)", key=f"reason_{pair_id}")
    b1, b2, b3 = st.columns(3)
    if b1.button("◀ A matters more", use_container_width=True):
        _record(conn, pair_id, ea, shown_first, "A", reason)
        st.rerun()
    if b2.button("Tie / can't tell", use_container_width=True):
        _record(conn, pair_id, ea, shown_first, "tie", reason)
        st.rerun()
    if b3.button("B matters more ▶", use_container_width=True):
        _record(conn, pair_id, ea, shown_first, "B", reason)
        st.rerun()


def _fmt(p: analysis.Proportion) -> str:
    return f"{p.p:.0%}  [{p.lo:.0%}, {p.hi:.0%}]  (n={p.n})" if p.n else "n=0"


def results_page(conn):
    st.header("Panel results")
    st.caption("Directional (small n): counts + 95% Wilson CIs. Not a validated AUC.")
    m = analysis.summarize(conn)
    st.metric("1. Inter-model agreement (all 3 jurors concur)",
              _fmt(m["inter_model_agreement"]))
    st.metric("2. Human ↔ jury-majority agreement", _fmt(m["human_jury_agreement"]))
    o = m["score_jury_concordance"]
    st.metric("3. Score ↔ jury concordance (overall)",
              _fmt(o), delta=f"perm-p = {m['score_jury_concordance_p']:.3f}")
    lay = m["score_jury_concordance_layer_below"]
    st.metric("   ...within layer_below (the mission)",
              _fmt(lay), delta=f"perm-p = {m['score_jury_concordance_layer_below_p']:.3f}")
    fb = m["fame_baseline"]
    st.subheader("4. Lift over a fame baseline (follower-covered pairs)")
    st.write(f"- Score concordance: **{_fmt(fb['score'])}**")
    st.write(f"- Follower concordance: **{_fmt(fb['fame'])}**")
    lift = fb["lift"]
    st.write(f"- Lift (score − fame): **{lift:+.0%}**" if lift == lift else "- Lift: n/a")


def main():
    st.set_page_config(page_title="Scoring-validation panel", layout="wide")
    conn = _conn()
    page = st.sidebar.radio("Page", ["Vote", "Results"])
    st.sidebar.caption(
        "Validates the **contributor score** (who-matters ranking) via blind, "
        "fame-stripped pairwise judgments — a human alongside a cross-vendor LLM jury."
    )
    if page == "Vote":
        vote_page(conn)
    else:
        results_page(conn)


main()
