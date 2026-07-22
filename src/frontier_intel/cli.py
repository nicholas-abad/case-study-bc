"""Frontier Intel CLI. Every justfile recipe calls through here."""

from __future__ import annotations

import logging
from datetime import UTC, date, datetime, timedelta

import typer
from dotenv import load_dotenv

from frontier_intel.storage import connect
from frontier_intel.storage.queries import counts

# Load .env at CLI startup so NON-LLM clients see it too. litellm auto-loads .env
# for LLM keys, but plain os.environ clients (the GitHub token) don't — which
# silently ran `fi ingest github` in degraded login-only mode (no display names,
# no ownership). One load here fixes it for every source.
load_dotenv()

app = typer.Typer(help="Frontier Lab Intelligence", no_args_is_help=True)
logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s %(message)s")


# Source registry: lazy imports keep CLI startup fast and let adapters land
# in separate branches without touching this dispatch again. The client is
# constructed ONCE per run and shared across the day loop so the throttle's
# inter-request spacing and circuit breaker actually accumulate state
# (per-day construction would reset both every iteration).
def _make(source: str):
    """Return (ingest_day_fn, client_or_None) for a source."""
    if source == "hn":
        from frontier_intel.ingestion.hn.client import HNClient
        from frontier_intel.ingestion.hn.pipeline import ingest_day

        return ingest_day, HNClient()
    if source == "hf-papers":
        from frontier_intel.ingestion.huggingface.client import HFPapersClient
        from frontier_intel.ingestion.huggingface.pipeline import ingest_day

        return ingest_day, HFPapersClient()
    if source == "github":
        from frontier_intel.ingestion.github.client import GitHubClient
        from frontier_intel.ingestion.github.pipeline import ingest_day

        return ingest_day, GitHubClient()
    raise typer.BadParameter(f"unknown source: {source} (known: hn, hf-papers, github)")


# Per-source default lookback windows (days) when --since is omitted.
# github is a current-state snapshot (ignores the day) → single pull.
DEFAULT_LOOKBACK = {"hn": 2, "hf-papers": 7, "github": 0}


@app.command()
def ingest(
    source: str = typer.Argument(
        help="Source: hn | hf-papers | github | blog | conference | podcast | openrouter "
        "| x-org | x-people | hn-chatter | reddit-chatter | brave-moves | google-news"
    ),
    since: str = typer.Option(
        None, help="Earliest day (YYYY-MM-DD); default: per-source lookback window"
    ),
    until: str = typer.Option(
        None, help="Latest day inclusive; default: same as --since, else today (UTC)"
    ),
    deep: bool = typer.Option(
        True,
        "--deep/--no-deep",
        help="openrouter only: reconstruct the ~3-year Wayback history (default) "
        "vs a fast live-only refresh.",
    ),
    live: bool = typer.Option(
        False,
        "--live",
        help="x-org / x-people: actually call the paid X API (default is a dry-run plan "
        "with a cost estimate).",
    ),
) -> None:
    """Pull data from a source for a day range. Idempotent; safe to re-run.

    Day semantics are UTC throughout (pipelines define days as UTC windows).
    """
    if source == "google-news":
        # Moves watch over the probe set (free RSS; polite throttle).
        from frontier_intel.ingestion.google_news.pipeline import ingest as gn_ingest
        from frontier_intel.ingestion.hn.chatter_pipeline import probe_names

        conn = connect()
        result = gn_ingest(conn, names=probe_names(conn, 60))
        typer.echo(
            f"google-news  seen={result.items_seen} leads={result.items_new} "
            f"errors={result.errors}"
        )
        return
    if source == "hn-chatter":
        # Move-chatter probe over the top-N register people (free, Algolia).
        # Everything staged as UNVERIFIED leads (rumor tier) — see `fi leads`.
        from frontier_intel.ingestion.hn.chatter_pipeline import ingest_move_chatter

        conn = connect()
        result = ingest_move_chatter(conn)
        typer.echo(
            f"hn-chatter  leads={result.items_seen} staged={result.items_new} "
            f"errors={result.errors} (leads are RUMORS until verified — `fi leads`)"
        )
        return

    if source == "brave-moves":
        # Per-person open-web moves watch via Brave Search (source-agnostic:
        # catches a departure wherever it's indexed — Reddit/LinkedIn/news).
        from frontier_intel.ingestion.brave.search_pipeline import ingest_brave_moves

        conn = connect()
        result = ingest_brave_moves(conn)
        typer.echo(
            f"brave-moves  leads={result.items_seen} staged={result.items_new} "
            f"errors={result.errors} (RUMORS until verified — `fi leads`)"
        )
        return

    if source == "reddit-chatter":
        # Reddit move-chatter over the top-N register people (rumor tier).
        # Official OAuth API — set REDDIT_CLIENT_ID/SECRET; catches bare departures
        # (e.g. "X rumored to have left DeepSeek") the news/HN lanes miss.
        from frontier_intel.ingestion.reddit.chatter_pipeline import ingest_reddit_chatter

        conn = connect()
        result = ingest_reddit_chatter(conn)
        typer.echo(
            f"reddit-chatter  leads={result.items_seen} staged={result.items_new} "
            f"errors={result.errors} (RUMORS until verified — `fi leads`)"
        )
        return
    if source == "x-people":
        # Individuals' X posts (paid, licensed API) — dry-run default, --live spends.
        from frontier_intel.ingestion.x.person_pipeline import (
            DEFAULT_MAX_POSTS,
            ingest_person_posts,
            tracked_people,
        )

        conn = connect()
        if not live:
            people = tracked_people(conn)
            est = len(people) * DEFAULT_MAX_POSTS * 0.005
            typer.echo(
                f"DRY RUN — {len(people)} resolved people x {DEFAULT_MAX_POSTS} posts, "
                f"worst-case ~${est:.2f}. Self-move announcements stage as rumor-tier "
                f"leads (source=x_person). Run with --live to spend."
            )
            return
        result = ingest_person_posts(conn, live=True)
        typer.echo(
            f"x-people  seen={result.items_seen} new={result.items_new} "
            f"errors={result.errors}"
        )
        typer.echo(f"totals: {counts(conn)}")
        return
    if source == "x-org":
        # Org X accounts (paid, licensed API) — dry-run default, --live spends.
        from frontier_intel.ingestion.x.org_pipeline import estimate, ingest_org_posts, org_handles

        conn = connect()
        if not live:
            orgs = org_handles()
            typer.echo(
                f"DRY RUN — {len(orgs)} org X accounts, worst-case "
                f"~${estimate(conn, orgs, 20):.2f} (posts $0.005/ea, ids $0.010/ea):"
            )
            for o in orgs:
                typer.echo(f"  @{o.handle:<18} {o.lab_key}")
            typer.echo("run with --live to spend")
            return
        result = ingest_org_posts(conn, live=True)
        typer.echo(
            f"x-org  seen={result.items_seen} new={result.items_new} errors={result.errors}"
        )
        typer.echo(f"totals: {counts(conn)}")
        return
    if source == "openrouter":
        # OpenRouter usage rankings (live + Wayback history). Free (no LLM, no auth);
        # a --deep run walks ~3yr of archives at the polite Wayback throttle (minutes).
        from frontier_intel.ingestion.openrouter.pipeline import ingest as or_ingest

        conn = connect()
        result = or_ingest(conn, deep=deep)
        typer.echo(
            f"openrouter  seen={result.items_seen} errors={result.errors} (deep={deep})"
        )
        typer.echo(f"totals: {counts(conn)}")
        return
    if source in ("blog", "conference", "podcast"):
        # current-state snapshots, not day streams — one pull, no day loop;
        # each pipeline closes its own client
        if source == "blog":
            from frontier_intel.ingestion.blog.pipeline import ingest as snap_ingest
        elif source == "conference":
            from frontier_intel.ingestion.conference.pipeline import ingest as snap_ingest
        else:
            from frontier_intel.ingestion.podcast.pipeline import ingest as snap_ingest

        conn = connect()
        result = snap_ingest(conn)
        typer.echo(
            f"{source}  seen={result.items_seen} new={result.items_new} errors={result.errors}"
        )
        typer.echo(f"totals: {counts(conn)}")
        return
    ingest_day, client = _make(source)
    today = datetime.now(UTC).date()
    lookback = DEFAULT_LOOKBACK.get(source, 3)
    start = date.fromisoformat(since) if since else today - timedelta(days=lookback)
    end = date.fromisoformat(until) if until else (start if since else today)
    if end < start:
        raise typer.BadParameter(f"--until {end} is before --since {start}")

    conn = connect()
    day = start
    try:
        while day <= end:
            # No weekday skip: submissions/features happen 7 days a week.
            result = ingest_day(conn, day, client=client)
            typer.echo(
                f"{day}  seen={result.items_seen} new={result.items_new} errors={result.errors}"
            )
            day += timedelta(days=1)
    finally:
        close = getattr(client, "close", None)
        if close:
            close()
    stats = counts(conn)
    typer.echo(f"totals: {stats}")


@app.command()
def alerts(
    since: str = typer.Option(
        "", "--since", help="ISO date; alert on items first seen after this (default: 24h ago)"
    ),
    out: str = typer.Option("", "--out", help="Also write Markdown to this path"),
) -> None:
    """Material NEW events since the cutoff — the push channel's content, cited.

    Alert classes: confirmed moves · high-signal rumor leads (self-announcements,
    or crowd attention >= 50) · adoption swings (|Δ percentile| >= 0.2, current
    standing) · top-decile fresh insights. Slack/email delivery is a webhook away
    (out of scope); this command IS the alert feed.

    Timing caveat: 'confirmed' is gated on first_seen (leads carry no separate
    confirmation timestamp), so a lead staged before the cutoff that gets
    confirmed later never alerts — add confirmed_at if that ever matters.
    """
    from frontier_intel.registry.adoption import score_adoption
    from frontier_intel.registry.insight_scoring import load_scored_insights

    conn = connect()
    cutoff = since or (datetime.now(UTC) - timedelta(days=1)).strftime("%Y-%m-%dT%H:%M:%SZ")
    lines: list[str] = [f"# Alerts since {cutoff[:10]}", ""]

    # status IN (...): a verification-REFUTED (rejected) lead must NEVER re-enter
    # the push feed as a rumor — same epistemic gate as delivery's rumor tier.
    moves = conn.execute(
        "SELECT person, to_org, status, attention, source, evidence_url, first_seen "
        "FROM move_leads WHERE first_seen >= ? AND status IN ('confirmed', 'unverified') "
        "AND (status='confirmed' OR source='x_person' OR COALESCE(attention,0) >= 50) "
        "ORDER BY status='confirmed' DESC, COALESCE(attention,0) DESC",
        (cutoff,),
    ).fetchall()
    for m in moves:
        tag = "MOVE" if m["status"] == "confirmed" else "RUMOR"
        lines.append(
            f"- [{tag}] {m['person']} → {m['to_org']} ({m['source']}"
            f"{', attention ' + str(m['attention']) if m['attention'] else ''}) "
            f"{m['evidence_url'] or ''}"
        )

    latest = conn.execute("SELECT MAX(observed_date) FROM model_usage").fetchone()[0]
    if latest:
        swings = [
            s for s in score_adoption(conn, date.fromisoformat(latest))
            if abs(s.momentum) >= 0.2 and s.lab_key
        ]
        for s in swings[:8]:
            arrow = "▲" if s.momentum > 0 else "▼"
            lines.append(
                f"- [ADOPTION {arrow}] {s.canonical_key} ({s.lab_key}) Δ{s.momentum:+.2f} "
                f"pct {s.adoption_pct:.2f}"
            )

    # Edge (accepted): matching on the cluster REPRESENTATIVE's url — a fresh post
    # that clusters under an older, higher-engagement representative won't alert.
    fresh_urls = {
        r[0] for r in conn.execute(
            "SELECT DISTINCT source_url FROM insights WHERE extracted_at >= ?", (cutoff,)
        )
    }
    if fresh_urls:
        scored = load_scored_insights(conn, datetime.now(UTC).date())
        floor = scored[max(0, len(scored) // 10 - 1)].score if scored else 0.0
        for s in scored:
            if s.source_url in fresh_urls and s.score >= floor:
                lines.append(f"- [SIGNAL {s.score:.2f}] {s.lab_key}/{s.kind}: {s.summary[:90]} "
                             f"{s.source_url}")

    if len(lines) <= 2:
        lines.append("_no material events since the cutoff_")
    text = "\n".join(lines)
    typer.echo(text)
    if out:
        from pathlib import Path

        Path(out).parent.mkdir(parents=True, exist_ok=True)
        Path(out).write_text(text + "\n", encoding="utf-8")
        typer.echo(f"\nwrote {out}")


@app.command()
def refresh(
    tier: str = typer.Option("daily", "--tier", help="daily | weekly"),
    live_x: bool = typer.Option(
        False, "--live-x", help="include the paid X lanes (since_id refreshes: pennies)"
    ),
) -> None:
    """Run every ingestion lane on its cadence — the scheduled entrypoint.

    Crontab IS the scheduler (lanes are idempotent, overlap-safe):
      15 6 * * *  cd <repo> && uv run fi refresh --tier daily
      45 6 * * 1  cd <repo> && uv run fi refresh --tier weekly
    Add --live-x to a line to opt that schedule into paid X refreshes.
    """
    from frontier_intel.ingestion.base import IngestResult
    from frontier_intel.ingestion.refresh import run_refresh

    conn = connect()
    outcomes = run_refresh(conn, tier=tier, live_x=live_x)
    failed = 0
    typer.echo(f"refresh --tier {tier}{' --live-x' if live_x else ''}:")
    for lane, res in outcomes:
        if isinstance(res, IngestResult):
            flag = " !" if res.errors else ""
            failed += 1 if res.errors else 0
            typer.echo(
                f"  {lane.name:16} seen={res.items_seen:<6} new={res.items_new:<5} "
                f"errors={res.errors}{flag}"
            )
        else:
            failed += 1 if str(res).startswith("FAILED") else 0
            typer.echo(f"  {lane.name:16} {res}")
    typer.echo(f"totals: {counts(conn)}")
    if failed:
        raise typer.Exit(1)  # cron-visible: a data gap is never a quiet day


@app.command()
def adoption(
    window: int = typer.Option(90, "--window", help="Momentum window in days"),
    top: int = typer.Option(25, "--top", help="How many models to show"),
    credit: bool = typer.Option(
        False,
        "--credit",
        help="Also propagate adoption to the people who built each model "
        "(model card -> linked paper -> authors -> contribution scoring).",
    ),
) -> None:
    """Rank models by real-world adoption (OpenRouter + HF usage percentile) + momentum.

    Reads model_usage (run `fi ingest openrouter` first). Direction: ▲ rising / ▼
    falling / • flat by trailing-window rank change.
    """
    from frontier_intel.registry.adoption import credit_contributors, score_adoption

    conn = connect()
    latest = conn.execute("SELECT MAX(observed_date) FROM model_usage").fetchone()[0]
    if not latest:
        typer.echo("no model_usage yet — run `fi ingest openrouter` first")
        raise typer.Exit(1)
    scores = score_adoption(conn, date.fromisoformat(latest), window_days=window)
    arrows = {"rising": "▲", "falling": "▼", "flat": "•"}
    typer.echo(f"Adoption leaderboard as of {latest} (momentum window {window}d):")
    typer.echo(f"{'pct':>5} {'mom':>7}  {'model':38} lab")
    for s in scores[:top]:
        typer.echo(
            f"{s.adoption_pct:>5.2f} {arrows[s.direction]}{s.momentum:>+5.2f}  "
            f"{s.canonical_key:38.38} {s.lab_key or '-'}"
        )
    if credit:
        from frontier_intel.ingestion.arxiv.client import ArxivClient

        arxiv = ArxivClient()
        try:
            n = credit_contributors(
                conn, date.fromisoformat(latest), authors_by_arxiv=arxiv.authors_by_arxiv
            )
        finally:
            arxiv.close()
        typer.echo(f"\nadoption credit -> {n} people (contributor_signals.adoption_credit)")


@app.command()
def leads(
    status: str = typer.Option("unverified", "--status", help="unverified | confirmed | rejected"),
    limit: int = typer.Option(40, "--limit"),
) -> None:
    """List move leads (the verification queue). Only confirmed leads feed the moves eval."""
    from frontier_intel.registry.leads import load_leads

    if status not in ("unverified", "confirmed", "rejected", "all"):
        raise typer.BadParameter("status must be unverified | confirmed | rejected | all")
    conn = connect()
    rows = load_leads(conn, status=status if status != "all" else None)[:limit]
    typer.echo(f"{len(rows)} lead(s) [status={status}]:")
    for r in rows:
        frm = f"{r['from_org']} -> " if r["from_org"] else ""
        typer.echo(f"  [{r['id']:>4}] [{r['source']:10}] {r['person']:26} {frm}{r['to_org']}")
        if r["evidence_quote"]:
            typer.echo(f'         "{r["evidence_quote"][:100]}"')


@app.command(name="seed-registry")
def seed_registry() -> None:
    """Load config/seed_registry.yaml into the registry (idempotent)."""
    from datetime import datetime

    import yaml

    from frontier_intel.registry.accumulator import registry_summary, seed_from_config

    conn = connect()
    seed = yaml.safe_load(open("config/seed_registry.yaml"))
    counts = seed_from_config(conn, seed, datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"))
    typer.echo(f"seeded: {counts}")
    typer.echo(f"registry: {registry_summary(conn)}")


@app.command(name="export-registry")
def export_registry() -> None:
    """Write the registry (with provenance) to docs/examples/registry_export.md."""
    from pathlib import Path

    from frontier_intel.registry.export import render_markdown

    conn = connect()
    out = Path("docs/examples/registry_export.md")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(render_markdown(conn))
    typer.echo(f"registry export -> {out}")


@app.command()
def score(
    top: int = typer.Option(25, "--top", help="How many top-ranked people to show."),
) -> None:
    """Rank contributors by the cheap weighted score, with a per-signal breakdown.

    Reads the materialized contributor_signals (populate them via register
    discovery — see scripts/register_eval_live.py). Deterministic; no API calls.
    """
    from frontier_intel.registry import discover, scoring

    conn = connect()
    signals = discover.load_contributor_signals(conn)
    if not signals:
        typer.echo(
            "no contributor_signals — run register discovery first "
            "(uv run python scripts/register_eval_live.py)."
        )
        raise typer.Exit(1)

    ranked = scoring.rank(signals)
    typer.echo(f"top {min(top, len(ranked))} of {len(ranked)} contributors:")
    for z in ranked[:top]:
        top_signals = " ".join(
            f"{k}={v:.2f}" for k, v in sorted(z.breakdown.items(), key=lambda kv: -kv[1]) if v > 0
        )
        typer.echo(f"  {z.score:5.3f}  {z.name[:38]:38}  {top_signals}")


@app.command()
def report(
    persona: str = typer.Option(
        "both",
        "--persona",
        help="investment | ai_team | both",
    ),
    out_dir: str = typer.Option("reports", "--out", help="Directory to write Markdown into."),
    run_at: str = typer.Option(
        "", "--run-at", help="Clustering run to build from (default: latest scored)."
    ),
) -> None:
    """Render the tailored persona report(s) from already-computed data.

    No API calls — reads scored movements + grounded claims and writes
    Markdown. The version pin (v2 materiality/claims, v1 techniques) and the
    honesty rules (filter, direction-with-tickers, verbatim spans, vintage
    stamp) live in delivery/; this command is just wiring.
    """
    from pathlib import Path

    from frontier_intel.delivery.build import build_bundle
    from frontier_intel.delivery.render import PERSONAS, render

    if persona == "both":
        personas = list(PERSONAS)
    elif persona in PERSONAS:
        personas = [persona]
    else:
        raise typer.BadParameter(f"persona must be one of {PERSONAS} or 'both'")

    conn = connect()
    bundle = build_bundle(conn, run_at=run_at or None)
    dest = Path(out_dir)
    dest.mkdir(parents=True, exist_ok=True)
    for p in personas:
        md = render(bundle, p)
        path = dest / f"{p}.md"
        path.write_text(md, encoding="utf-8")  # reports carry ⚠️/≥/em-dashes
        typer.echo(f"wrote {path} ({len(md.splitlines())} lines)")


@app.command()
def dossier(
    top: int = typer.Option(3, "--top", help="How many top-scored movements to deep-dive."),
    live: bool = typer.Option(
        False, "--live", help="Actually run the agent (spends money). Default is a dry-run plan."
    ),
    out_dir: str = typer.Option(
        "reports/dossiers", "--out", help="Directory for dossier Markdown."
    ),
    max_turns: int = typer.Option(12, "--max-turns", help="Per-dossier agent turn cap."),
) -> None:
    """Deep-dive the top-scored movements with the read-only dossier agent.

    Live mode runs a bounded tool-use loop per movement through the spend
    ledger; the budget module hard-stops before the ceiling. Dry-run prints
    the plan (which movements, model, budget headroom) and makes no API calls.
    """
    from pathlib import Path

    from frontier_intel.delivery.build import MATERIALITY_VERSION, latest_run
    from frontier_intel.llm import budget
    from frontier_intel.llm.router import model_for

    conn = connect()
    run_at = latest_run(conn)
    if run_at is None:
        typer.echo(
            "no scored clustering run — scoring lived in the archived v1 extract"
            " pipeline (see legacy/)."
        )
        raise typer.Exit(1)

    rows = conn.execute(
        """SELECT cn.cluster_key, cn.name, MAX(cm.score) AS top_score
           FROM cluster_names cn
           JOIN cluster_materiality cm
             ON cm.run_at=cn.run_at AND cm.cluster_key=cn.cluster_key
                AND cm.prompt_version=cn.prompt_version
           WHERE cn.run_at=? AND cn.prompt_version=?
           GROUP BY cn.cluster_key, cn.name
           ORDER BY top_score DESC, cn.cluster_key
           LIMIT ?""",
        (run_at, MATERIALITY_VERSION, top),
    ).fetchall()
    model = model_for("dossier")

    if not live:
        typer.echo(f"DRY RUN — no API calls. Would deep-dive {len(rows)} movements ({model}):")
        for r in rows:
            typer.echo(f"  [{r['top_score']}/5] {r['name']}  ({r['cluster_key']})")
        typer.echo(
            f"budget: ${budget.spent_usd(conn):.2f} spent of ${budget.CEILING_USD:.2f} ceiling"
        )
        typer.echo("re-run with --live to execute (needs ANTHROPIC_API_KEY / `just` env).")
        return

    from frontier_intel.delivery.value_chain import load_value_chain
    from frontier_intel.dossier.agent import PROMPT_VERSION, persist_dossier, run_dossier
    from frontier_intel.dossier.render import render as render_dossier
    from frontier_intel.dossier.tools import ToolContext
    from frontier_intel.llm.client import make_live_caller

    families = load_value_chain()
    caller = make_live_caller(conn)
    dest = Path(out_dir)
    dest.mkdir(parents=True, exist_ok=True)
    for r in rows:
        ctx = ToolContext(
            conn=conn, run_at=run_at, target_cluster_key=r["cluster_key"], families=families
        )
        result = run_dossier(caller, ctx, movement_name=r["name"], model=model, max_turns=max_turns)
        typer.echo(f"{r['name']}: {result.status} · {result.turns} turns · ${result.cost_usd:.3f}")
        if result.status == "ok":
            persist_dossier(conn, ctx, result, model)
            path = dest / f"{r['cluster_key']}.md"
            path.write_text(render_dossier(result.resolved), encoding="utf-8")
            typer.echo(f"  wrote {path}")
        if result.status == "budget":
            break
    typer.echo(
        f"spend: ${budget.spent_usd(conn):.2f} of ${budget.CEILING_USD:.2f} "
        f"(dossier prompt {PROMPT_VERSION})"
    )


@app.command()
def recent(
    days: int = typer.Option(90, "--days", help="Window length in days."),
    top: int = typer.Option(40, "--top", help="How many top-ranked people to roll up."),
    as_of: str = typer.Option(
        None, "--as-of", help="ISO date to anchor the window (default: today)."
    ),
    out: str = typer.Option(
        "reports/recent_window.md", "--out", help="Where to write the candidate list."
    ),
) -> None:
    """Phase 0 of the v3 recent flow — free, deterministic, no LLM.

    Rank -> top-N -> last-N-day ingested output -> attention-velocity candidate
    list (papers/posts/blogs/podcasts + adoption movers), written as the eyeball
    artifact reviewed BEFORE any Phase 1-3 spend is approved.
    """
    from pathlib import Path

    from frontier_intel.registry import discover, recent_window, scoring

    conn = connect()
    signals = discover.load_contributor_signals(conn)
    if not signals:
        typer.echo(
            "no contributor_signals — run register discovery first "
            "(uv run python scripts/register_eval_live.py)."
        )
        raise typer.Exit(1)

    anchor = as_of or datetime.now(UTC).date().isoformat()
    ranked = scoring.rank(signals)
    people = recent_window.top_people(conn, ranked, n=top)
    window = recent_window.window_items(
        conn, people, as_of=anchor, days=days, register_names=[z.name for z in ranked]
    )
    activity = recent_window.person_rollup(window, people)
    risers, fallers = recent_window.model_movers(conn, as_of=anchor)

    active = sum(1 for a in activity if a.n_papers + a.n_posts > 0)
    typer.echo(
        f"window {window.cutoff} -> {window.as_of}: {len(window.papers)} papers, "
        f"{len(window.posts)} posts, {len(window.blogs)} blogs, "
        f"{len(window.podcasts)} podcasts ({window.blogs_unparsed} blog dates unparseable)"
    )
    typer.echo(
        f"top-{top} people active in window: {active} · register knows "
        f"{window.n_register_authors} of {window.n_recent_authors} recent authors · "
        f"adoption movers: {len(risers)} rising / {len(fallers)} falling"
    )

    md = recent_window.render_markdown(window, people, activity, risers, fallers)
    path = Path(out)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(md, encoding="utf-8")
    typer.echo(f"candidate list -> {path}  (no LLM calls made; ledger untouched)")


@app.command()
def status() -> None:
    """Row counts across all tables."""
    conn = connect()
    for table, count in counts(conn).items():
        typer.echo(f"{table:>20}  {count}")


if __name__ == "__main__":
    app()
