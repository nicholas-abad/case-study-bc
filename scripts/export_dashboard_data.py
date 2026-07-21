"""Export dashboard snapshots as JSON (the dashboard is a pure read-only view).

  register_gold.yaml + config/registry.yaml -> dashboard/public/data/gold.json   (curation view)
  contributor_signals + gold roles           -> dashboard/public/data/ranked.json (scoring view)

The ranked snapshot is derived from the live register DB (populate it via
scripts/register_eval_live.py). Local + free — no OpenAlex/PDL/LLM calls here.
Re-run after refreshing the gold or the register.

Usage: uv run python scripts/export_dashboard_data.py
"""

from __future__ import annotations

import dataclasses
import json
from datetime import UTC, datetime
from pathlib import Path

import yaml

from frontier_intel.registry import discover, scoring
from frontier_intel.registry.resolution import normalize_person
from frontier_intel.storage import connect

GOLD = Path("eval/labels/register_gold.yaml")
REGISTRY = Path("config/registry.yaml")
OUT_DIR = Path("dashboard/public/data")
TOP_N = 60


def _with_verified(row: dict) -> dict:
    """Surface the gold's human-verified marker under the field the dashboard reads.
    Curation entries record `date_manually_verified: <ISO>`; the UI's Verified
    badge/KPI reads `manually_verified` (Verified = bool | date-string), so mirror
    the date across when present without mutating the source row."""
    d = row.get("date_manually_verified")
    if d and not row.get("manually_verified"):
        return {**row, "manually_verified": d}
    return row


def export_gold(g: dict, reg: dict) -> None:
    # labs + bit_capital now live in the registry config; answer-keys in the gold
    payload = {
        "generated_at": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "pre_registered_at": g.get("pre_registered_at"),
        "labs": reg.get("labs", []),
        "bit_capital": reg.get("bit_capital"),
        "rosters": g.get("rosters", []),
        "held_out_people": [
            _with_verified(p) for p in g.get("held_out_people", []) if p.get("name")
        ],
        "er_pairs": [_with_verified(p) for p in g.get("er_pairs", [])],
        "known_moves": [_with_verified(m) for m in g.get("known_moves", []) if m.get("person")],
    }
    out = OUT_DIR / "gold.json"
    out.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    counts = {k: len(v) for k, v in payload.items() if isinstance(v, list)}
    print(f"wrote {out}  {counts}")


def _load(path: Path) -> dict:
    return yaml.safe_load(path.read_text())


def _auc(sigs, roles, **rank_kwargs) -> float:
    ranked = scoring.rank(sigs, **rank_kwargs)
    auc, _lead, _low = scoring.role_separation_auc({z.name: z.score for z in ranked}, roles)
    return round(auc, 3)


def export_ranked(g: dict) -> None:
    conn = connect()
    sigs = discover.load_contributor_signals(conn)
    if not sigs:
        print("no contributor_signals — skipping ranked.json (run register_eval_live.py first)")
        return

    meta = {
        r["name"]: (r["lab_key"], r["sources"])
        for r in conn.execute(
            "SELECT e.canonical_name AS name, s.lab_key, s.sources "
            "FROM contributor_signals s JOIN entities e ON e.id = s.entity_id"
        )
    }
    ranked = scoring.rank(sigs)  # default transform (log) + position model (u_last_heavy)
    people = [
        {
            "rank": i + 1,
            "name": z.name,
            "lab": meta.get(z.name, (None, ""))[0],
            "score": z.score,
            "sources": [s for s in (meta.get(z.name, (None, ""))[1] or "").split(",") if s],
            "breakdown": z.breakdown,
        }
        for i, z in enumerate(ranked[:TOP_N])
    ]

    roles = {
        normalize_person(p["name"]): p["role"]
        for p in g.get("held_out_people", [])
        if p.get("role") in ("lead", "layer_below")
    }
    headline_auc, n_lead, n_low = scoring.role_separation_auc(
        {z.name: z.score for z in ranked}, roles
    )

    transform_sweep = [
        {"name": t, "auc": _auc(sigs, roles, transform=t)} for t in ("linear", "log", "percentile")
    ]

    authorships = discover.load_report_authorships(conn)
    position_sweep = []
    for mname, fn in scoring.POSITION_MODELS.items():
        rescored = [
            dataclasses.replace(
                s,
                position_credit=sum(
                    fn(pos, n) for (pos, n, alpha) in authorships.get(s.name, []) if not alpha
                ),
            )
            for s in sigs
        ]
        position_sweep.append({"name": mname, "auc": _auc(rescored, roles, transform="log")})

    payload = {
        "generated_at": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "n_people": len(sigs),
        "headline_auc": round(headline_auc, 3),
        "n_lead": n_lead,
        "n_low": n_low,
        "default_transform": scoring.DEFAULT_TRANSFORM,
        "default_position_model": scoring.DEFAULT_POSITION_MODEL,
        "weights": scoring.WEIGHTS,
        "people": people,
        "transform_sweep": transform_sweep,
        "position_sweep": position_sweep,
    }
    out = OUT_DIR / "ranked.json"
    # allow_nan=False: an all-empty gold would make AUC NaN, which json.dumps would
    # otherwise emit as the invalid token `NaN` and break the dashboard import —
    # fail loudly at export time instead.
    out.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False, allow_nan=False), encoding="utf-8"
    )
    print(
        f"wrote {out}  people={len(people)} auc={payload['headline_auc']} "
        f"transforms={len(transform_sweep)} position_models={len(position_sweep)}"
    )


def export_signals_and_moves() -> None:
    """People-moves + lab-signals + adoption-movers, straight from the SAME
    build_bundle the persona reports render from (single source of truth)."""
    import dataclasses as _dc

    from frontier_intel.delivery.build import build_bundle

    conn = connect()
    try:
        bundle = build_bundle(conn)
    except ValueError as exc:  # no scored run yet — skip, like ranked.json
        print(f"skipping moves/signals: {exc}")
        return
    ctx = bundle.context

    moves = {
        "generated_at": ctx.generated_at,
        "channel": ctx.channel,
        "moves": [_dc.asdict(m) for m in bundle.move_items],
    }
    (OUT_DIR / "moves.json").write_text(
        json.dumps(moves, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    verified = sum(1 for m in bundle.move_items if m.status == "verified")
    print(f"wrote {OUT_DIR / 'moves.json'}  moves={len(bundle.move_items)} (verified={verified})")

    signals = {
        "generated_at": ctx.generated_at,
        "channel": ctx.channel,
        "movers_as_of": ctx.movers_as_of,
        "insights": [_dc.asdict(i) for i in bundle.insights],
        "movers": [_dc.asdict(m) for m in bundle.movers],
    }
    (OUT_DIR / "signals.json").write_text(
        json.dumps(signals, indent=2, ensure_ascii=False, allow_nan=False), encoding="utf-8"
    )
    print(
        f"wrote {OUT_DIR / 'signals.json'}  insights={len(bundle.insights)} "
        f"movers={len(bundle.movers)}"
    )

    # Movements — the research families the persona reports analyse, structured for
    # an overview + drilldown (score/verdict per persona, evidence with citations).
    # Paper publish dates for the evidence (paper_id == arxiv_id).
    all_pids = {c.paper_id for mv in bundle.movements for c in mv.claims}
    pub_dates: dict[str, str] = {}
    if all_pids:
        qmarks = ",".join("?" * len(all_pids))
        pub_dates = {
            r[0]: (r[1] or "")[:10]
            for r in conn.execute(
                f"SELECT arxiv_id, published_at FROM papers WHERE arxiv_id IN ({qmarks})",
                tuple(all_pids),
            )
        }

    def _movement(m) -> dict:
        d = _dc.asdict(m)
        for c in d["claims"]:
            pid = c["paper_id"]
            c["title"] = d["titles"].get(pid, "")
            c["date"] = pub_dates.get(pid, "")
            c["url"] = f"https://arxiv.org/abs/{pid}" if pid else ""
        return {
            "cluster_key": d["cluster_key"],
            "name": d["name"],
            "summary": d["summary"],
            "claims": d["claims"],
            "implications": d["implications"],
            "takes": d["takes"],
        }

    movements = {
        "generated_at": ctx.generated_at,
        "channel": ctx.channel,
        "run_at": ctx.run_at,
        "total_movements": ctx.total_movements,
        "movements": [_movement(m) for m in bundle.movements],
    }
    (OUT_DIR / "movements.json").write_text(
        json.dumps(movements, indent=2, ensure_ascii=False, allow_nan=False), encoding="utf-8"
    )
    print(f"wrote {OUT_DIR / 'movements.json'}  movements={len(bundle.movements)}")


def export_exposure() -> None:
    """Exposure candidates + client-side corroboration + the compare agent's
    rivals/edge, merged per family from the staged spike artifacts."""
    exp_dir = Path("reports/exposure")
    families = []
    for jf in sorted(exp_dir.glob("*.json")):
        if jf.name.endswith(".compare.json"):
            continue
        data = json.loads(jf.read_text(encoding="utf-8"))
        cmp_file = exp_dir / f"{jf.stem}.compare.json"
        comparisons = (
            json.loads(cmp_file.read_text(encoding="utf-8")).get("comparisons", {})
            if cmp_file.exists()
            else {}
        )
        families.append(
            {
                "family": data.get("family", jf.stem),
                "run_at": data.get("run_at"),
                "status": data.get("status"),
                "candidates": data.get("candidates", []),
                "corroborations": data.get("corroborations", {}),
                "comparisons": comparisons,
            }
        )
    payload = {
        "generated_at": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "families": families,
    }
    (OUT_DIR / "exposure.json").write_text(
        json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    n_cand = sum(len(f["candidates"]) for f in families)
    print(f"wrote {OUT_DIR / 'exposure.json'}  families={len(families)} candidates={n_cand}")


def export_reports() -> None:
    """The two delivered persona reports, verbatim markdown, for in-app render."""
    rdir = Path("reports")
    payload = {
        "generated_at": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "investment": (rdir / "investment.md").read_text(encoding="utf-8")
        if (rdir / "investment.md").exists()
        else "",
        "ai_team": (rdir / "ai_team.md").read_text(encoding="utf-8")
        if (rdir / "ai_team.md").exists()
        else "",
    }
    (OUT_DIR / "reports.json").write_text(
        json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print(
        f"wrote {OUT_DIR / 'reports.json'}  investment={len(payload['investment'])}c "
        f"ai_team={len(payload['ai_team'])}c"
    )


def export_ingestion() -> None:
    """Per-source coverage + freshness for the Ingestion view (part 2)."""
    conn = connect()
    # (label, table, date_col, cadence, cost). date_col='' -> count only.
    SOURCES = [
        ("Papers — arXiv / OpenAlex", "papers", "published_at", "daily", "free"),
        ("Lab blogs", "blog_posts", "published_at", "daily", "free"),
        ("Conference talks", "conference_talks", "date", "on refresh", "free"),
        ("Podcast episodes", "podcast_episodes", "published_at", "weekly", "free"),
        ("X posts (org + people)", "x_posts", "created_at", "manual (paid API)", "paid"),
        ("Model / system cards", "model_cards", "published_at", "on refresh", "free"),
        ("OpenRouter usage", "model_usage", "observed_date", "daily + Wayback", "free"),
    ]
    rows = []
    for label, table, date_col, cadence, cost in SOURCES:
        try:
            count = conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
        except Exception:  # noqa: BLE001 — table absent on a fresh DB
            count = 0
        latest = ""
        if date_col and count:
            try:
                raw = (conn.execute(f"SELECT MAX({date_col}) FROM {table}").fetchone()[0] or "")
                # keep only ISO-looking dates (some feeds store RFC-2822 strings
                # that neither sort nor truncate cleanly) — blank otherwise.
                latest = raw[:10] if raw[:1].isdigit() else ""
            except Exception:  # noqa: BLE001
                latest = ""
        rows.append(
            {"label": label, "count": count, "latest": latest, "cadence": cadence, "cost": cost}
        )
    payload = {
        "generated_at": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "sources": rows,
    }
    (OUT_DIR / "ingestion.json").write_text(
        json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print(f"wrote {OUT_DIR / 'ingestion.json'}  sources={len(rows)}")


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    g = _load(GOLD)
    reg = _load(REGISTRY)
    export_gold(g, reg)
    export_ranked(g)
    export_signals_and_moves()
    export_exposure()
    export_reports()
    export_ingestion()


if __name__ == "__main__":
    main()
