"""Live register-first discovery + eval: OpenAlex works-discovery across the
labs -> persist to the register -> score against the pre-registered gold set.

Usage: uv run python scripts/register_eval_live.py [--max-works N] [--since YYYY-MM-DD]
"""

from __future__ import annotations

import argparse
import os
import sys
from datetime import UTC, datetime

# repo root on path so the top-level `eval` package imports alongside frontier_intel
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from eval.register_harness import RegisterView, load_gold, run  # noqa: E402

from frontier_intel.ingestion.openalex.client import OpenAlexClient  # noqa: E402
from frontier_intel.registry import discover, scoring  # noqa: E402
from frontier_intel.registry.resolution import normalize_person  # noqa: E402
from frontier_intel.storage import connect  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--max-works", type=int, default=100)
    ap.add_argument("--since", default="2024-06-01")
    args = ap.parse_args()

    gold = load_gold("eval/labels/register_gold.yaml")
    exclude = {r["arxiv"] for r in gold.get("rosters", [])}
    conn = connect()
    client = OpenAlexClient()
    now = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")

    discovered: dict[str, list] = {}
    report_tuples: dict[str, list] = {}
    report_names: list[str] = []
    print(
        f"DISCOVERY (OpenAlex works since {args.since}, max {args.max_works}/lab, "
        f"excluding {len(exclude)} gold rosters):"
    )
    print(f"{'lab':16} {'institution':16} {'inst-authors':>12} {'report-authors':>14}")
    for lab in gold["labs"]:
        key = lab["key"]
        inst_id, authors = discover.discover_lab(
            client, key, since=args.since, max_works=args.max_works, exclude_arxiv=exclude
        )
        if inst_id:
            discover.persist(conn, key, inst_id, authors, now)
        discovered[key] = authors
        # lab landmark-report authors (covers Anthropic etc.; fragmentation-immune)
        tuples = discover.discover_reports(client, key, exclude_arxiv=exclude)
        discover.persist_report_people(conn, key, tuples, now)
        report_tuples[key] = tuples
        rnames = [t[0] for t in tuples]
        report_names.extend(rnames)
        print(f"  {key:16} {inst_id or 'UNRESOLVED':16} {len(authors):>12} {len(set(rnames)):>14}")

    # materialize per-person scoring signals (frequency + report position, alphabetical-aware)
    signals = discover.build_contributor_signals(discovered, report_tuples)
    n_sig = discover.persist_contributor_signals(conn, signals, now)
    print(f"\ncontributor_signals: {n_sig} people")

    names, identities = discover.register_inputs(discovered)
    names = names + report_names  # institution + report discovery merged
    view = RegisterView.build(names=names, identities=identities)
    print("\nfetching gold roster author lists (ground truth)…")
    rosters = discover.fetch_rosters(client, gold)
    for aid, auth in rosters.items():
        print(f"  {aid}: {len(auth)} authors")
    client.close()

    report = run(gold, view, rosters=rosters)
    print("\n" + report.summary())

    # who among the held-out did we (miss)?
    if report.rediscovery and report.rediscovery.missed:
        print(
            f"\nrediscovery misses ({len(report.rediscovery.missed)}): "
            + ", ".join(sorted(report.rediscovery.missed)[:25])
        )

    # scoring: rank contributors + validate lead-vs-layer_below separation on the gold
    scored = scoring.rank(discover.load_contributor_signals(conn))
    scores_by_name = {z.name: z.score for z in scored}
    roles = {
        normalize_person(p["name"]): p["role"]
        for p in gold.get("held_out_people", [])
        if p.get("role") in ("lead", "layer_below")
    }
    auc, n_lead, n_low = scoring.role_separation_auc(scores_by_name, roles)
    print(
        f"\nscoring: role-separation AUC={auc:.2f} "
        f"(leads scored={n_lead}, layer_below scored={n_low}, of gold held-out)"
    )
    print("top 10 contributors by score:")
    for z in scored[:10]:
        top = " ".join(f"{k}={v:.2f}" for k, v in z.breakdown.items() if v > 0)
        print(f"  {z.score:5.3f}  {z.name:30}  {top}")


if __name__ == "__main__":
    main()
