"""Blind exposure discovery — pipeline evidence -> cited company candidates.

The experiment: can the pipeline's own evidence drive discovery of BIT-mandate
companies ($2-100bn) exposed to a surging mechanism — WITHOUT us naming any?
The analyst slate already in value_chain.yaml is the PRE-REGISTERED baseline
(committed before any agent ran); this script compares the agent's blind finds
against it. Discovery = Opus + server-side web_search (rubric as system prompt,
cite-or-drop); refutation = a Gemini-grounded turn per candidate (cross-vendor).

DRY-RUN BY DEFAULT (prints payload/exclusions/cost; calls nothing). One family
per --live invocation (budget: ~$0.45-0.95/family cycle vs the ledger headroom).

  uv run python scripts/exposure_discovery_spike.py                       # dry
  uv run python scripts/exposure_discovery_spike.py --live --family test_time_compute
"""

from __future__ import annotations

import argparse
import json
import logging
import os
import sys
from datetime import UTC, date, datetime
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s %(message)s")
logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("LiteLLM").setLevel(logging.WARNING)

from dotenv import load_dotenv  # noqa: E402

from frontier_intel.delivery.build import latest_run  # noqa: E402
from frontier_intel.delivery.value_chain import load_value_chain  # noqa: E402
from frontier_intel.exposure.agent import (  # noqa: E402
    FamilyPayload,
    compare_candidate_grounded,
    corroborate_candidate,
    corroboration_ok,
    discover_exposures,
    discover_exposures_grounded,
    refute_candidate,
)
from frontier_intel.exposure.schemas import ExposureCandidate  # noqa: E402
from frontier_intel.llm import budget  # noqa: E402
from frontier_intel.llm.models_config import task_model  # noqa: E402
from frontier_intel.storage import connect  # noqa: E402

load_dotenv()

OUT_DIR = Path("reports/exposure")

# Pre-registered analyst baseline (session record, 2026-07-19 — BEFORE any agent
# run). Used ONLY for the comparison table; never enters the agent's context.
BASELINE: dict[str, tuple[str, ...]] = {
    "test_time_compute": ("CRWV", "NBIS", "IREN", "BE"),
    "moe_sparsity": ("ALAB", "COHR"),
    "long_context_memory": ("RMBS",),
    "quantization_compression": ("SNDK",),
    "rl_reasoning_training": ("MRVL",),
}


def _exclusions(families: dict) -> frozenset[str]:
    """Only the MEGA-CAP proxies are excluded (review fix S1): if the analyst
    midlarge baseline were excluded too, the 'converged' comparison outcome
    would be structurally impossible — the whole point is to see whether blind
    discovery independently re-finds the pre-registered names (convergence) or
    surfaces new ones. The baseline never appears in the agent's context either
    way; it is absent-but-findable, which is what makes convergence a result."""
    out: set[str] = set()
    for fam in families.values():
        out.update(t.upper() for t in fam.tickers)
    return frozenset(out)


def _evidence_claims(conn, family_key: str, limit: int = 6) -> tuple[str, ...]:
    """Grounded claim quotes for the family: movement-scoped at the latest scored
    run when possible, else corpus-wide top papers (review-corrected joins)."""
    run_at = latest_run(conn)
    paper_ids = [
        r[0]
        for r in conn.execute(
            "SELECT paper_id FROM paper_techniques WHERE technique=? AND prompt_version='v1'",
            (family_key,),
        )
    ]
    if not paper_ids:
        return ()
    scoped = paper_ids
    if run_at:
        q = ",".join("?" * len(paper_ids))
        movement = [
            r[0]
            for r in conn.execute(
                f"SELECT DISTINCT paper_id FROM burst_clusters "
                f"WHERE run_at=? AND paper_id IN ({q})",
                (run_at, *paper_ids),
            )
        ]
        if movement:
            scoped = movement
    scoped = scoped[:5]
    q = ",".join("?" * len(scoped))
    rows = conn.execute(
        f"SELECT span_text FROM claims WHERE grounded=1 AND prompt_version='v2' "
        f"AND paper_id IN ({q}) LIMIT ?",
        (*scoped, limit),
    ).fetchall()
    return tuple(r[0] for r in rows)


def _adoption_note(conn) -> str:
    row = conn.execute(
        "SELECT COUNT(DISTINCT model_slug), MAX(observed_date) FROM model_usage"
    ).fetchone()
    if not row or not row[1]:
        return "no usage data loaded"
    return (
        f"real-world inference usage tracked for {row[0]} models through {row[1]}; "
        "aggregate token demand across tracked labs is rising"
    )


def _payload(conn, families: dict, key: str) -> FamilyPayload:
    fam = families[key]
    return FamilyPayload(
        key=fam.key,
        name=fam.name,
        value_accrues=fam.value_accrues,
        direction=fam.direction,
        thesis=fam.thesis,
        claims=_evidence_claims(conn, key),
        adoption_note=_adoption_note(conn),
    )


def _comparison(family_key: str, found: list[str]) -> list[str]:
    base = {t.upper() for t in BASELINE.get(family_key, ())}
    got = {t.upper() for t in found}
    lines = ["| ticker | status |", "|---|---|"]
    for t in sorted(got & base):
        lines.append(f"| {t} | converged (agent + pre-registered baseline) |")
    for t in sorted(got - base):
        lines.append(f"| {t} | agent-only (new to us — review) |")
    for t in sorted(base - got):
        lines.append(f"| {t} | baseline-only (agent did not surface) |")
    return lines


def _run_compare(conn, family: str, live: bool) -> None:
    """COMPARE stage (discover -> compare): read the staged candidates for a
    family and map each one's listed rivals + cited edge. Dry-run by default."""
    staged = OUT_DIR / f"{family}.json"
    if not staged.exists():
        raise SystemExit(f"no staged candidates at {staged} — run discovery first.")
    try:
        data = json.loads(staged.read_text(encoding="utf-8"))
    except ValueError as exc:  # malformed staged file -> clean error, not a traceback
        raise SystemExit(f"staged file {staged} is not valid JSON: {exc}") from exc
    cands = [ExposureCandidate.model_validate(c) for c in data.get("candidates", [])]
    c_model = task_model("exposure_compare")
    headroom = budget.CEILING_USD - budget.spent_usd(conn)
    print(f"COMPARE — family {family}: {len(cands)} staged candidate(s)")
    for c in cands:
        print(f"   {c.ticker} — {c.exposed_segment}")
    print(f"model: {c_model}")
    print(f"budget: ${budget.spent_usd(conn):.2f}/{budget.CEILING_USD:.2f} "
          f"(headroom ${headroom:.2f}; est. ~$0.08-0.12/candidate, {len(cands)} candidate(s))")
    print("NOTE: ledger prices TOKENS only — Gemini grounding fees are NOT in it.")
    if not live:
        print("\nDRY RUN — pass --live to spend.")
        return
    if not os.environ.get("GEMINI_API_KEY"):
        raise SystemExit("GEMINI_API_KEY missing — refusing --live compare.")
    from frontier_intel.llm.client import make_live_caller

    caller = make_live_caller(conn)
    now = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    md = [f"# Competitive comparison — {family}", "",
          f"_Compare stage {now} · {c_model} (grounded) · cite-or-drop rivals + edge_", ""]
    results = {}
    for c in cands:
        cmp = compare_candidate_grounded(caller, c, c_model)
        results[c.ticker] = cmp.model_dump() if cmp else None
        if cmp is None:
            print(f"  compare {c.ticker}: no result (parse/budget miss)")
            md += [f"## {c.ticker} — no comparison returned", ""]
            continue
        edge = cmp.edge or "_no citable edge found_"
        print(f"  compare {c.ticker}: {len(cmp.competitors)} listed rival(s), "
              f"edge={'cited' if cmp.edge else 'none'}")
        md += [
            f"## {c.ticker} — {c.exposed_segment}",
            "**Listed rivals:**",
            *[f"- {r.name}"
              + (f" ({r.ticker})" if r.ticker else " (private)")
              + f" — {r.competes_on} · {r.source_url}" for r in cmp.competitors],
            "",
            f"**The edge:** {edge}"
            + (f" — {cmp.edge_source_url}" if cmp.edge_source_url else ""),
            *[f"  > {q}" for q in cmp.edge_quotes],
            *([f"_none-found: {cmp.none_found_reason}_"] if cmp.none_found_reason else []),
            "",
        ]
    out_md = OUT_DIR / f"{family}.compare.md"
    out_md.write_text("\n".join(md) + "\n", encoding="utf-8")
    (OUT_DIR / f"{family}.compare.json").write_text(
        json.dumps({"run_at": now, "family": family, "comparisons": results}, indent=2),
        encoding="utf-8",
    )
    print(f"\nwrote {out_md} (+ .json) | budget after ${budget.spent_usd(conn):.2f}")


def _run_recorroborate(family: str) -> None:
    """Re-verify staged candidates' citations against the CURRENT rule (multi-
    source + quorum) — free, no LLM. Rewrites the family's .json corroborations
    + verdict so the dashboard/report reflect the improved check."""
    from frontier_intel.moves.agent import _default_fetch

    staged = OUT_DIR / f"{family}.json"
    if not staged.exists():
        raise SystemExit(f"no staged run at {staged}")
    data = json.loads(staged.read_text())
    cands = [ExposureCandidate.model_validate(c) for c in data.get("candidates", [])]
    print(f"re-corroborate {family}: {len(cands)} staged candidates (free, no LLM)")
    cors: dict[str, dict] = {}
    for c in cands:
        cor = corroborate_candidate(_default_fetch, c)
        cors[c.ticker] = cor
        n_ok = sum(1 for v in cor.values() if v["fetched"] and v["names_company"])
        print(f"  {c.ticker}: {'checks out' if corroboration_ok(cor) else 'WEAK — review'} "
              f"({n_ok}/{len(cor)} of {len(cor)} sources confirm)")
        for url, v in cor.items():
            print(f"     {url[:66]}: fetched={v['fetched']} names={v['names_company']}")
    data["corroborations"] = cors
    staged.write_text(json.dumps(data, indent=2, ensure_ascii=False))
    print(f"\nrewrote {staged}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--live", action="store_true")
    ap.add_argument("--family", default="test_time_compute")
    ap.add_argument("--grounded", action="store_true",
                    help="Gemini-grounded discovery + CLIENT-SIDE citation corroboration "
                    "(plan B: Anthropic server-side web_search errors on invocation)")
    ap.add_argument("--compare", action="store_true",
                    help="COMPARE stage: map each staged candidate's listed rivals + cited "
                    "edge (reads reports/exposure/<family>.json). Dry-run unless --live.")
    ap.add_argument("--recorroborate", action="store_true",
                    help="Re-run CLIENT-SIDE corroboration over the staged candidates "
                    "(reads/writes reports/exposure/<family>.json). Free — no LLM.")
    args = ap.parse_args()

    conn = connect()
    if args.recorroborate:
        _run_recorroborate(args.family)
        return
    if args.compare:
        _run_compare(conn, args.family, args.live)
        return
    families = load_value_chain()
    if args.family not in families:
        raise SystemExit(f"unknown family {args.family!r}; known: {sorted(families)}")
    excluded = _exclusions(families)
    payload = _payload(conn, families, args.family)
    d_model = task_model("exposure_discover")
    v_model = task_model("exposure_verify")
    headroom = budget.CEILING_USD - budget.spent_usd(conn)

    print(f"family: {payload.name}  ({payload.value_accrues} / {payload.direction})")
    print(f"evidence claims: {len(payload.claims)}")
    for qt in payload.claims:
        print(f'   - "{qt[:90]}"')
    print(f"adoption note: {payload.adoption_note}")
    print(f"excluded ({len(excluded)}): {', '.join(sorted(excluded))}")
    print(f"models: discover={d_model}  verify={v_model}")
    print(f"budget: ${budget.spent_usd(conn):.2f}/{budget.CEILING_USD:.2f} "
          f"(headroom ${headroom:.2f}; est. this family $0.40-0.70)")
    print("NOTE: the ledger prices TOKENS only — Anthropic server-side web_search "
          "(~$0.01/search, <=40 this run) and Gemini grounding fees are NOT in it; "
          "the true invoice can exceed the ledger figure by up to ~$0.45 (review C2).")
    if not args.live:
        print("\nDRY RUN — pass --live to spend.")
        return

    if not os.environ.get("GEMINI_API_KEY"):
        raise SystemExit(
            "GEMINI_API_KEY missing — refusing --live: you would pay for Opus "
            "discovery and get zero refutations (review fix S2)."
        )
    from frontier_intel.llm.client import make_live_caller

    caller = make_live_caller(conn)
    if args.grounded:
        res = discover_exposures_grounded(caller, payload, excluded, v_model)
    else:
        res = discover_exposures(caller, payload, excluded, d_model)
    print(f"\ndiscovery: status={res.status} candidates={len(res.candidates)} "
          f"dropped(uncited={res.dropped_uncited}, excluded={res.dropped_excluded}) "
          f"turns={res.turns} cost=${res.cost_usd:.2f}")

    verdicts = {}
    corroborations = {}
    if args.grounded:
        # client-side citation corroboration — no LLM, no cost, out-of-band
        from frontier_intel.moves.agent import _default_fetch

        for c in res.candidates:
            cor = corroborate_candidate(_default_fetch, c)
            corroborations[c.ticker] = cor
            ok = corroboration_ok(cor)
            n_ok = sum(1 for v in cor.values() if v["fetched"] and v["names_company"])
            print(f"  corroborate {c.ticker}: "
                  f"{'citations check out' if ok else 'WEAK — review'} "
                  f"({n_ok}/{len(cor)} sources confirm)")
            for url, v in cor.items():
                print(f"     {url[:70]}: fetched={v['fetched']} names={v['names_company']} "
                      f"quote={v['quote_found']}")
    else:
        for c in res.candidates:
            v = refute_candidate(caller, c, v_model)
            verdicts[c.ticker] = v
            tag = "REFUTED" if (v and v.refuted) else ("upheld" if v else "unparsed")
            print(f"  refute {c.ticker}: {tag}"
                  + (f" ({v.upheld_count}/{len(v.criteria)} criteria upheld)" if v else ""))

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    now = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    # Header records what ACTUALLY ran: --grounded discovers on the verify model
    # (Gemini grounding) and verifies via client-side corroboration, NOT the
    # Anthropic discover model / Gemini refutation of the default cross-vendor path.
    if args.grounded:
        provenance = f"discover {v_model} (grounded) · verify client-side corroboration"
    else:
        provenance = f"discover {d_model} · refute {v_model}"
    md = [f"# Exposure discovery — {payload.name}", "",
          f"_Blind run {now} · {provenance} · "
          f"status {res.status} · ${res.cost_usd:.2f} discovery spend_", ""]
    for c in res.candidates:
        v = verdicts.get(c.ticker)
        cor = corroborations.get(c.ticker)
        if cor is not None:
            solid = corroboration_ok(cor)
            gate = ("citations corroborated client-side" if solid
                    else "**WEAK citations — review before promotion**")
        elif v is not None:
            gate = ("**REFUTED — do not promote**" if v.refuted
                    else f"survives ({v.upheld_count}/{len(v.criteria)} upheld)")
        else:
            gate = "refutation unparsed"
        cor_lines = (
            [f"- corroboration {url[:80]}: fetched={x['fetched']} names={x['names_company']} "
             f"quote={x['quote_found']}" for url, x in cor.items()] if cor else []
        )
        md += [
            f"## {c.company} ({c.ticker}, {c.exchange}) — {gate}",
            f"- cap: ${c.market_cap_usd_bn}bn as of {c.cap_as_of} — {c.cap_source_url}",
            f"- segment: {c.exposed_segment} — {c.segment_source_url}",
            f"- thesis: {c.thesis}",
            *[f"  > {q}" for q in c.quotes],
            *(
                [f"- {cc.criterion}: {cc.verdict}"
                 + (f" ({cc.evidence_url})" if cc.evidence_url else "")
                 for cc in v.criteria] if v else []
            ),
            *cor_lines,
            "",
        ]
    if res.none_found_reason:
        md += [f"_none-found reason: {res.none_found_reason}_", ""]
    md += ["## Baseline comparison (pre-registered analyst slate)", ""]
    md += _comparison(args.family, [c.ticker for c in res.candidates])
    out_md = OUT_DIR / f"{args.family}.md"
    out_md.write_text("\n".join(md) + "\n", encoding="utf-8")
    (OUT_DIR / f"{args.family}.json").write_text(
        json.dumps(
            {
                "run_at": now, "family": args.family, "status": res.status,
                "candidates": [c.model_dump() for c in res.candidates],
                "refutations": {t: (v.model_dump() if v else None) for t, v in verdicts.items()},
                "corroborations": corroborations,
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    print(f"\nwrote {out_md} (+ .json) | budget after ${budget.spent_usd(conn):.2f} "
          f"as of {date.today().isoformat()}")


if __name__ == "__main__":
    main()
