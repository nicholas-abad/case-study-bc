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

from eval.register_harness import DetectedMove, RegisterView, load_gold, run  # noqa: E402

from frontier_intel.ingestion.arxiv.client import ArxivClient  # noqa: E402
from frontier_intel.ingestion.openalex.client import OpenAlexClient  # noqa: E402
from frontier_intel.ingestion.wayback import pipeline as wayback  # noqa: E402
from frontier_intel.registry import discover, moves, scoring  # noqa: E402
from frontier_intel.registry.leads import confirmed_moves  # noqa: E402
from frontier_intel.registry.resolution import normalize_person  # noqa: E402
from frontier_intel.storage import connect  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--max-works", type=int, default=100)
    ap.add_argument("--since", default="2024-06-01")
    ap.add_argument("--top-moves", type=int, default=150, help="affiliations for top-N ranked")
    args = ap.parse_args()

    gold = load_gold("eval/labels/register_gold.yaml")  # frozen answer keys
    registry = discover.load_registry()  # living reference: labs + bit_capital
    labs = registry["labs"]
    exclude = {r["arxiv"] for r in gold.get("rosters", [])}
    conn = connect()
    client = OpenAlexClient()
    arxiv = ArxivClient()  # fallback for OpenAlex-blind flagship reports
    now = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")

    discovered: dict[str, list] = {}
    report_tuples: dict[str, list] = {}
    report_names: list[str] = []
    print(
        f"DISCOVERY (OpenAlex works since {args.since}, max {args.max_works}/lab, "
        f"excluding {len(exclude)} gold rosters):"
    )
    print(f"{'lab':16} {'institution':16} {'inst-authors':>12} {'report-authors':>14}")
    for lab in labs:
        key = lab["key"]
        inst_id, authors = discover.discover_lab(
            client, key, since=args.since, max_works=args.max_works, exclude_arxiv=exclude
        )
        if inst_id:
            discover.persist(conn, key, inst_id, authors, now)
        discovered[key] = authors
        # lab landmark-report authors (covers Anthropic etc.; fragmentation-immune).
        # arXiv fallback recovers OpenAlex-blind flagship teams (GPT-4/Llama3/R1).
        tuples = discover.discover_reports(
            client, key, exclude_arxiv=exclude, arxiv_fallback=arxiv.authors_by_arxiv
        )
        discover.persist_report_people(conn, key, tuples, now)
        report_tuples[key] = tuples
        rnames = [t[0] for t in tuples]
        report_names.extend(rnames)
        print(f"  {key:16} {inst_id or 'UNRESOLVED':16} {len(authors):>12} {len(set(rnames)):>14}")

    # materialize per-person scoring signals (frequency + report position, alphabetical-aware)
    signals = discover.build_contributor_signals(discovered, report_tuples)
    n_sig = discover.persist_contributor_signals(conn, signals, now)
    print(f"\ncontributor_signals: {n_sig} people")

    # xAI is invisible to OpenAlex/reports — recover its founding roster from the
    # archived x.ai/about page (Wayback). Persists xAI members directly; names flow
    # into the view below so rediscovery credits them (Szegedy, Jimmy Ba).
    wb = wayback.ingest(conn)
    xai_names = wayback.xai_member_names(conn)
    print(f"wayback xAI roster: {wb.items_new} founders (register was 0)")

    # rank once — drives both the move-focus set and the scoring validation below
    scored = scoring.rank(discover.load_contributor_signals(conn))
    top_names = [z.name for z in scored[: args.top_moves]]

    # ER: identity clusters (OpenAlex-id keyed → namesake-safe) + github/x handles
    names, identities = discover.build_identity_clusters(discovered, conn)
    names = names + report_names + xai_names  # institution + report + xAI-roster discovery

    # MOVES: free OpenAlex affiliation transitions for the top-N ranked people,
    # MERGED with CONFIRMED leads from the staging table (the agent + human
    # verification lane) — the bridge confirmed_moves() was built for. Dedup by
    # (person, to); the free path and the verified path see disjoint move classes
    # (OpenAlex misses founder-exits + non-indexed labs, which is why the lead
    # lane exists), so the union is the honest detected set.
    lab_map = discover.build_lab_institution_map(client, labs)
    found = list(discover.collect_affiliation_moves(client, discovered, top_names, lab_map))
    confirmed = confirmed_moves(conn)
    seen = {(normalize_person(m.person), m.to) for m in found}
    merged = found + [m for m in confirmed if (normalize_person(m.person), m.to) not in seen]
    print(
        f"\nMOVES: {len(found)} free (OpenAlex) + "
        f"{len(merged) - len(found)} confirmed-lead (verified) = {len(merged)} detected"
    )
    detected = tuple(DetectedMove(m.person, m.to, m.detected_at) for m in merged)

    view = RegisterView.build(names=names, identities=identities, moves=detected)
    print("\nfetching gold roster author lists (ground truth)…")
    rosters = discover.fetch_rosters(client, gold)
    for aid, auth in rosters.items():
        print(f"  {aid}: {len(auth)} authors")
    client.close()
    arxiv.close()

    report = run(gold, view, rosters=rosters)
    print("\n" + report.summary())

    # who among the held-out did we (miss)?
    if report.rediscovery and report.rediscovery.missed:
        print(
            f"\nrediscovery misses ({len(report.rediscovery.missed)}): "
            + ", ".join(sorted(report.rediscovery.missed)[:25])
        )

    # detected moves + the persona payoff (target lab's public-proxy tickers)
    if found:
        labs_by_key = {lab["key"]: lab for lab in labs}
        print(f"\ndetected moves ({len(found)}) — free affiliation signal:")
        for m in found:
            tickers, note = moves.move_actionability(m, labs_by_key)
            extra = f"  invest: {', '.join(tickers)}" if tickers else ""
            print(f"  [{m.detected_at[:4]}] {note}{extra}")

    # scoring: validate lead-vs-layer_below separation on the gold (ranked above)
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
