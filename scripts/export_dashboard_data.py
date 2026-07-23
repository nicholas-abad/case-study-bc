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
from datetime import UTC, datetime, timedelta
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
        "rosters": [_with_verified(r) for r in g.get("rosters", [])],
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
        r["name"]: (r["lab_key"], r["sources"], r["latest_year"])
        for r in conn.execute(
            "SELECT e.canonical_name AS name, s.lab_key, s.sources, s.latest_year "
            "FROM contributor_signals s JOIN entities e ON e.id = s.entity_id"
        )
    }
    ranked = scoring.rank(sigs)  # default transform (log) + position model (u_last_heavy)

    # cohort = contribution (career score) x recency (latest activity year) —
    # the vintage axis that lets veterans and active-now people coexist.
    from frontier_intel.registry.recent_window import cohort_of

    as_of_year = datetime.now(UTC).year
    all_scores = sorted(z.score for z in ranked)
    floor = all_scores[int(0.75 * (len(all_scores) - 1))] if all_scores else 0.0
    cohort_counts: dict[str, int] = {}
    cohort_by_name: dict[str, str] = {}
    n_dated = 0
    for z in ranked:
        ly = meta.get(z.name, (None, "", None))[2]
        if ly is not None:
            n_dated += 1
        c = cohort_of(z.score, ly, as_of_year=as_of_year, score_floor=floor)
        cohort_by_name[z.name] = c
        cohort_counts[c] = cohort_counts.get(c, 0) + 1

    def _person_row(i: int, z) -> dict:
        m = meta.get(z.name, (None, "", None))
        return {
            "rank": i + 1,
            "name": z.name,
            "lab": m[0],
            "score": z.score,
            "sources": [s for s in (m[1] or "").split(",") if s],
            "breakdown": z.breakdown,
            "latest_year": m[2],
            "cohort": cohort_by_name[z.name],
        }

    people = [_person_row(i, z) for i, z in enumerate(ranked[:TOP_N])]
    # Per-cohort samples (top-by-score WITHIN each cohort, over the FULL register):
    # the top-N `people` list is nearly all `established` by construction, so a
    # cohort filter over it would show 0 rows for rising/dormant — the layer-below,
    # which is the whole point. Samples let the UI surface real cohort members.
    COHORT_SAMPLE_N = 12
    cohort_samples: dict[str, list[dict]] = {}
    for i, z in enumerate(ranked):
        c = cohort_by_name[z.name]
        bucket = cohort_samples.setdefault(c, [])
        if len(bucket) < COHORT_SAMPLE_N:
            bucket.append(_person_row(i, z))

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
        "cohorts": {
            "as_of_year": as_of_year,
            "counts": cohort_counts,
            # honesty: the vintage signal doesn't cover everyone — undated people
            # classify as dormant/established by absence, not evidence.
            "latest_year_coverage": {"dated": n_dated, "total": len(ranked)},
            "samples": cohort_samples,
        },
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

    # The report LEAD per persona — computed by the SAME select_lead the rendered
    # reports use (one selection definition; the UI mirrors the reports exactly).
    from frontier_intel.delivery.render import select_lead

    lead = {
        persona: [_dc.asdict(i) for i in select_lead(bundle.insights, persona)]
        for persona in ("investment", "ai_team")
    }

    # Materially-recent shortlist (the Phase-2 input): register people with fresh
    # insights attributed to them (x entity link + paper-author match).
    from frontier_intel.registry.recent_window import material_people

    as_of = datetime.now(UTC).date()
    since = (as_of - timedelta(days=90)).isoformat()
    material = [_dc.asdict(m) for m in material_people(conn, since=since, as_of=as_of)]

    # Ticker -> company reference (name, exchange, one-line business), so clicking
    # a ticker on the value-chain line shows WHO the company is, not just a symbol.
    # Base facts from config/value_chain.yaml; merge in the measured, dated market
    # cap + segment + sources from the Exposure lane where the agent found them.
    from frontier_intel.delivery.value_chain import load_companies

    companies = {t: _dc.asdict(c) for t, c in load_companies().items()}
    exp_path = OUT_DIR / "exposure.json"
    if exp_path.exists():
        exp = json.loads(exp_path.read_text())
        for fam in exp.get("families", []):
            for cand in fam.get("candidates", []):
                tk = cand.get("ticker")
                if not tk:
                    continue
                row = companies.setdefault(
                    tk, {"ticker": tk, "name": cand.get("company", tk), "exchange": "", "note": ""}
                )
                row["market_cap_usd_bn"] = cand.get("market_cap_usd_bn")
                row["cap_as_of"] = cand.get("cap_as_of")
                row["exposed_segment"] = cand.get("exposed_segment")
                row["source_urls"] = cand.get("source_urls", [])
                if not row.get("name") or row["name"] == tk:
                    row["name"] = cand.get("company", tk)

    signals = {
        "generated_at": ctx.generated_at,
        "channel": ctx.channel,
        "movers_as_of": ctx.movers_as_of,
        "insights": [_dc.asdict(i) for i in bundle.insights],
        "lead": lead,
        "lead_pool_size": len(bundle.insights),
        "material_people": material,
        "material_since": since,
        "movers": [_dc.asdict(m) for m in bundle.movers],
        "companies": companies,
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


# Per-source "what it gets + how" (authored) and a LIVE example query (a real
# representative row from the DB — aliased to text/sub/url so the UI is uniform).
# The example is pulled fresh at export time, so the dashboard shows real data,
# never a fabricated sample.
_INGEST_DETAIL = {
    "papers": "arXiv's daily harvest, enriched via OpenAlex (citation counts, author "
    "affiliations). We keep title, abstract, authors with position, categories and date. "
    "Papers link to register people by AUTHOR-NAME MATCH — match-don't-mint, so a name that "
    "isn't already in the register never invents a new person (the namesake guard).",
    "blog_posts": "RSS where a lab publishes one (OpenAI, Mistral), otherwise a static-HTML "
    "scrape of the newsroom (Google DeepMind, Meta, DeepSeek, Anthropic). We store title, URL "
    "and date; a free date-from-page pass recovers dates the markup omits, and the recent lane "
    "fetches the article body for grounded extraction.",
    "conference_talks": "Conference program pages and talk indexes (NeurIPS, ICML, ICLR, …) "
    "parsed for talk title, track/session and date — a read on who is presenting what, "
    "refreshed when a new program drops.",
    "podcast_episodes": "RSS feeds for AI podcasts; episode title, show, publish date and "
    "description, scanned for lab and person mentions as a soft signal for themes and moves.",
    "x_posts": "The official X API only (never scraped). Org accounts — including product and "
    "developer handles — plus resolved individual researchers; we keep text, handle, like "
    "count, timestamp and the entity link. Posts are engagement-gated (≥ 2× the handle's own "
    "median likes) before they ever reach extraction.",
    "model_cards": "Model and system cards from lab release pages; capability, eval and safety "
    "sections are pulled into grounded, quote-cited claims — the highest-authority source tier.",
    "model_usage": "OpenRouter's public model rankings, pulled daily and back-filled ~3 years "
    "through the Wayback Machine. Per-model token/request share by date becomes an adoption "
    "RANK + momentum — which works for closed models (GPT/Claude/Gemini) that have no download "
    "count to measure.",
}
_INGEST_EXAMPLE_SQL = {
    "papers": "SELECT title AS text, 'arXiv ' || arxiv_id AS sub, "
    "'https://arxiv.org/abs/' || arxiv_id AS url FROM papers WHERE title != '' "
    "ORDER BY published_at DESC LIMIT 1",
    "blog_posts": "SELECT title AS text, lab_key AS sub, url FROM blog_posts "
    "WHERE title != '' ORDER BY id DESC LIMIT 1",
    "conference_talks": "SELECT title AS text, conference || ' ' || year AS sub, url "
    "FROM conference_talks WHERE title != '' ORDER BY id DESC LIMIT 1",
    "podcast_episodes": "SELECT title AS text, show AS sub, url FROM podcast_episodes "
    "WHERE title != '' ORDER BY published_at DESC LIMIT 1",
    "x_posts": "SELECT text, '@' || handle || ' · ' || likes || ' likes' AS sub, "
    "'https://x.com/' || handle || '/status/' || post_id AS url FROM x_posts "
    "ORDER BY likes DESC LIMIT 1",
    "model_cards": "SELECT COALESCE(model, natural_key) AS text, lab_key AS sub, url "
    "FROM model_cards ORDER BY published_at DESC LIMIT 1",
    "model_usage": "SELECT canonical_key AS text, 'top by requests · observed ' || "
    "observed_date AS sub, NULL AS url FROM model_usage "
    "ORDER BY observed_date DESC, requests DESC LIMIT 1",
}


def _ingest_example(conn, table: str) -> dict | None:
    sql = _INGEST_EXAMPLE_SQL.get(table)
    if not sql:
        return None
    try:
        r = conn.execute(sql).fetchone()
    except Exception:  # noqa: BLE001 — table/column absent on a fresh DB
        return None
    if not r or not r["text"]:
        return None
    text = r["text"]
    return {
        "text": text[:280],  # keep long post/abstract text to a card-sized snippet
        "sub": r["sub"],
        "url": r["url"] if "url" in r.keys() else None,
    }


def export_ingestion() -> None:
    """Per-source coverage + freshness for the Ingestion view (part 2), each with
    an authored 'what + how' detail and a LIVE example row from the DB."""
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
                raw = conn.execute(f"SELECT MAX({date_col}) FROM {table}").fetchone()[0] or ""
                # keep only ISO-looking dates (some feeds store RFC-2822 strings
                # that neither sort nor truncate cleanly) — blank otherwise.
                latest = raw[:10] if raw[:1].isdigit() else ""
            except Exception:  # noqa: BLE001
                latest = ""
        rows.append(
            {
                "label": label,
                "count": count,
                "latest": latest,
                "cadence": cadence,
                "cost": cost,
                "detail": _INGEST_DETAIL.get(table, ""),
                "example": _ingest_example(conn, table) if count else None,
            }
        )
    payload = {
        "generated_at": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "sources": rows,
    }
    (OUT_DIR / "ingestion.json").write_text(
        json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print(f"wrote {OUT_DIR / 'ingestion.json'}  sources={len(rows)}")


def export_validation() -> None:
    """validation.json — the three validation stories, with their honest caveats:
    (1) the recent lead's signal-vs-noise vs the FROZEN materiality gold,
    (2) the blind cross-vendor scoring panel (+ human), (3) the contributor
    score's robustness headline. All computed from the same code paths the CLI
    scorers use — the UI displays, it never recomputes."""
    from frontier_intel.registry.materiality_gold import confusion, load_gold

    conn = connect()
    g = load_gold()
    kept = {r["source_url"] for r in conn.execute("SELECT DISTINCT source_url FROM insights")}
    primary = list(g["primary_lanes"])
    secondary = list(g["secondary_lanes"])

    def _lane(items):
        c = confusion(items, kept)
        # NaN-safe for json (allow_nan=False)
        return {k: (None if isinstance(v, float) and v != v else v) for k, v in c.items()}

    materiality = {
        "frozen_at": g.get("frozen_at"),
        "primary": _lane(primary),
        "primary_by_lane": {
            lane: _lane([i for i in primary if i["lane"] == lane]) for lane in ("x_post", "blog")
        },
        "secondary_papers": _lane(secondary),
        "caveat": (
            "Directional, small-n (29 primary / 8 secondary items), pre-registered "
            "and human-verified before the live run. Secondary (papers) is the "
            "corroboration lane — scored separately, never mixed into the primary "
            "number. Blog noise-rejection at extraction is 0% — the render-time "
            "scoring floor catches it; fixing rejection at extraction is future work."
        ),
    }

    # the blind pairwise panel (PR #33): live tables, same analysis the app uses
    panel = None
    try:
        from frontier_intel.panel.analysis import summarize

        m = summarize(conn)

        def _prop(p):
            return {
                "k": p.k,
                "n": p.n,
                "p": None if p.p != p.p else round(p.p, 3),
                "lo": None if p.lo != p.lo else round(p.lo, 3),
                "hi": None if p.hi != p.hi else round(p.hi, 3),
            }

        panel = {
            "inter_model_agreement": _prop(m["inter_model_agreement"]),
            "human_jury_agreement": _prop(m["human_jury_agreement"]),
            "score_jury_concordance": _prop(m["score_jury_concordance"]),
            # NaN-guard like _prop: permutation_p returns nan when n==0 (a panel with
            # verdicts but no decisive distinct-rank pair); round(nan) stays nan and
            # would abort the allow_nan=False dump OUTSIDE this try. Emit null instead.
            "score_jury_concordance_p": (
                None if (p := m["score_jury_concordance_p"]) != p else round(p, 3)
            ),
            "layer_below_concordance": _prop(m["score_jury_concordance_layer_below"]),
            "caveat": (
                "Blind, fame-stripped pairwise judgments; 3 cheap vendors + a human. "
                "~68% of layer-below pairs tie — the evidence genuinely cannot "
                "separate deep mid-list authors; the score is validated for coarse "
                "tiering, not fine ordering."
            ),
        }
    except Exception as exc:  # panel tables may be empty on a fresh DB
        print(f"validation: panel section skipped ({exc})")

    payload = {
        "generated_at": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "materiality": materiality,
        "panel": panel,
        "contributor_robustness": {
            # measured constants from scripts/scoring_sensitivity.py, documented in
            # docs/deliverable/scoring-validation.md — cited, not recomputed here.
            "headline": (
                "2,000 random weightings (each weight ±50%): top-50 overlap median "
                "47/50; role-separation AUC stays in [0.54, 0.65]. Position is the "
                "load-bearing signal (drop it → AUC 0.40)."
            ),
            "source": "docs/deliverable/scoring-validation.md",
        },
    }
    out = OUT_DIR / "validation.json"
    out.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False, allow_nan=False), encoding="utf-8"
    )
    print(f"wrote {out}  panel={'yes' if panel else 'skipped'}")


def export_config() -> None:
    """config.json — the READ-ONLY 'what's tracked' view: labs + their channels
    (blog / X incl. the product+dev supplementary handles / github), blog sources,
    and the recent-window gates. The brief's 'configure what's tracked' delivered
    honestly as inspectable configuration (editing stays a config-file change)."""
    from frontier_intel.delivery.build import _LEAD_FLOOR, _LEAD_WINDOW_DAYS
    from frontier_intel.ingestion.blog.pipeline import BLOG_SOURCES
    from frontier_intel.ingestion.x.org_pipeline import SUPPLEMENTARY_HANDLES, org_handles

    reg = _load(REGISTRY)
    handles_by_lab: dict[str, list[str]] = {}
    for oh in org_handles():
        handles_by_lab.setdefault(oh.lab_key, []).append(oh.handle)

    labs = [
        {
            "key": lab["key"],
            "name": lab.get("name", lab["key"]),
            "channels": lab.get("channels", {}),
            "x_handles": handles_by_lab.get(lab["key"], []),
            "supplementary_x": list(SUPPLEMENTARY_HANDLES.get(lab["key"], ())),
            "public_proxies": [
                {"ticker": p.get("ticker"), "via": p.get("via"), "strength": p.get("strength")}
                for p in lab.get("public_proxies", [])
            ],
        }
        for lab in reg.get("labs", [])
    ]
    payload = {
        "generated_at": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "labs": labs,
        "blog_sources": [
            {"publisher": b["publisher"], "lab_key": b["lab_key"], "mode": b["mode"]}
            for b in BLOG_SOURCES
        ],
        "gates": {
            "lead_window_days": _LEAD_WINDOW_DAYS,
            "lead_score_floor": _LEAD_FLOOR,
            "post_engagement_gate": "likes >= 2x the handle's own median",
            "paper_gate": "register-author AND community-vetted (HN or HF featuring)",
        },
    }
    out = OUT_DIR / "config.json"
    out.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False, allow_nan=False), encoding="utf-8"
    )
    print(f"wrote {out}  labs={len(labs)} blog_sources={len(BLOG_SOURCES)}")


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    g = _load(GOLD)
    reg = _load(REGISTRY)
    export_gold(g, reg)
    export_ranked(g)
    # exposure BEFORE signals: export_signals_and_moves() merges the measured
    # market-cap/segment/sources from exposure.json into the companies map it ships,
    # so exposure must be written first (else the caps are a run stale / absent on
    # the first run). Exposure has no reverse dependency on signals.
    export_exposure()
    export_signals_and_moves()
    export_reports()
    export_ingestion()
    export_validation()
    export_config()


if __name__ == "__main__":
    main()
