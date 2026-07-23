"""Assemble a ReportBundle from the database (impure: reads SQLite + git rev).

Enforces the TWO-VERSION PIN (F1): a report mixes facts computed under
different prompt versions, and which version each comes from is a deliberate
choice, not an accident of what ran last:

  * materiality + names + claims -> v2 (contribution/novelty taxonomy, the
    materiality rubric the case study is scored against);
  * techniques -> v1 (the only version classified; the value-chain mapping is
    version-independent — it keys off the family enum, not the prompt).

If a later run reclassifies techniques under v2, bump TECHNIQUES_VERSION here
in one place. Nothing else in delivery/ knows a version string.
"""

from __future__ import annotations

import sqlite3
import subprocess
from collections import Counter
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

from frontier_intel.delivery.model import (
    Claim,
    InsightItem,
    LeadMateriality,
    LeadValueChain,
    MoveItem,
    Movement,
    Mover,
    PersonaTake,
    ReportBundle,
    ReportContext,
    TickerImplication,
    VendorVerdict,
)
from frontier_intel.delivery.render import PERSONAS
from frontier_intel.delivery.value_chain import DEFAULT_PATH as VALUE_CHAIN_PATH
from frontier_intel.delivery.value_chain import Family, load_value_chain
from frontier_intel.registry.adoption import score_adoption
from frontier_intel.registry.discover import load_registry

MATERIALITY_VERSION = "v2"
CLAIMS_VERSION = "v2"
TECHNIQUES_VERSION = "v1"
RECENT_TECH_VERSION = "vc-v2"  # value-chain technique tags for the recent lead (Option B)
RECENT_MATERIALITY_VERSION = "recent-v2"  # cross-vendor per-persona materiality verdicts
# (v2: anchored-example rubric + reason-first — cut the cross-vendor score gap and the
# contested rate 25%→~7% vs v1; v1 rows retained in the DB as a comparison baseline)


def _git_rev() -> str:
    try:
        out = subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"],
            capture_output=True,
            text=True,
            timeout=5,
        )
        return out.stdout.strip() or "unknown" if out.returncode == 0 else "unknown"
    except (OSError, subprocess.SubprocessError):
        return "unknown"


def latest_run(
    conn: sqlite3.Connection, *, materiality_version: str = MATERIALITY_VERSION
) -> str | None:
    """The most recent clustering run that has materiality scored under the
    pinned version — the run a report is built from."""
    row = conn.execute(
        "SELECT MAX(run_at) FROM cluster_materiality WHERE prompt_version = ?",
        (materiality_version,),
    ).fetchone()
    return row[0] if row and row[0] else None


def _paper_ids(conn: sqlite3.Connection, run_at: str, cluster_key: str) -> tuple[str, ...]:
    rows = conn.execute(
        "SELECT paper_id FROM burst_clusters WHERE run_at = ? AND cluster_key = ?"
        " ORDER BY paper_id",
        (run_at, cluster_key),
    ).fetchall()
    return tuple(r[0] for r in rows)


def _titles(conn: sqlite3.Connection, paper_ids: tuple[str, ...]) -> dict[str, str]:
    if not paper_ids:
        return {}
    q = ",".join("?" * len(paper_ids))
    rows = conn.execute(
        f"SELECT arxiv_id, title FROM papers WHERE arxiv_id IN ({q})", paper_ids
    ).fetchall()
    return {r[0]: r[1] for r in rows}


def _claims(conn: sqlite3.Connection, paper_ids: tuple[str, ...]) -> tuple[Claim, ...]:
    if not paper_ids:
        return ()
    q = ",".join("?" * len(paper_ids))
    rows = conn.execute(
        f"""SELECT claim_type, claim_text, span_text, paper_id
            FROM claims
            WHERE grounded = 1 AND prompt_version = ? AND paper_id IN ({q})
            ORDER BY paper_id, id""",
        (CLAIMS_VERSION, *paper_ids),
    ).fetchall()
    return tuple(
        Claim(claim_type=r[0], claim_text=r[1], span_text=r[2], paper_id=r[3]) for r in rows
    )


def _implications(
    conn: sqlite3.Connection, paper_ids: tuple[str, ...], families: dict[str, Family]
) -> tuple[TickerImplication, ...]:
    """v1 technique classifications for this movement -> value-chain readings,
    most-common family first. 'other' is dropped when a real family is present
    (it would only add noise); kept if it is the sole classification so the
    reader sees the movement was judged not-to-fit rather than silently empty."""
    if not paper_ids:
        return ()
    q = ",".join("?" * len(paper_ids))
    rows = conn.execute(
        f"""SELECT technique FROM paper_techniques
            WHERE prompt_version = ? AND paper_id IN ({q})""",
        (TECHNIQUES_VERSION, *paper_ids),
    ).fetchall()
    counts = Counter(r[0] for r in rows)
    keys = [k for k, _ in counts.most_common()]
    if len(keys) > 1 and "other" in keys:
        keys = [k for k in keys if k != "other"]
    out: list[TickerImplication] = []
    for key in keys:
        fam = families.get(key)
        if fam is None:  # unknown key (config drift) — skip rather than invent
            continue
        out.append(
            TickerImplication(
                family_key=fam.key,
                family_name=fam.name,
                value_accrues=fam.value_accrues,
                direction=fam.direction,
                tickers=fam.tickers,
                thesis=fam.thesis,
                midlarge_tickers=fam.midlarge,
            )
        )
    return tuple(out)


def _takes(conn: sqlite3.Connection, run_at: str, cluster_key: str) -> dict[str, PersonaTake]:
    rows = conn.execute(
        """SELECT persona, score, verdict, rationale
           FROM cluster_materiality
           WHERE run_at = ? AND cluster_key = ? AND prompt_version = ?""",
        (run_at, cluster_key, MATERIALITY_VERSION),
    ).fetchall()
    return {
        r[0]: PersonaTake(persona=r[0], score=r[1], verdict=r[2], rationale=r[3])
        for r in rows
        if r[0] in PERSONAS
    }


def _channel(conn: sqlite3.Connection, paper_ids: tuple[str, ...]) -> str:
    """The burst channel(s) the movement's papers fired on — 's2' historical,
    'live' real-time. Joined if a run somehow spans both."""
    if not paper_ids:
        return "unknown"
    q = ",".join("?" * len(paper_ids))
    rows = conn.execute(
        f"SELECT DISTINCT channel FROM bursts WHERE paper_id IN ({q})", paper_ids
    ).fetchall()
    chans = sorted(r[0] for r in rows)
    return "+".join(chans) if chans else "unknown"


def _movers(conn: sqlite3.Connection, as_of: date, labs_by_key: dict) -> tuple[Mover, ...]:
    """Adoption movers for tracked-lab models, with the lab's public-proxy tickers +
    a deterministic (no-LLM) investment thesis and AI-team note per direction."""
    out: list[Mover] = []
    for s in score_adoption(conn, as_of):
        if not s.lab_key:  # only report models we can attribute to a tracked lab
            continue
        lab = labs_by_key.get(s.lab_key, {})
        name = lab.get("name", s.lab_key)
        tickers = _tickers_for(labs_by_key, s.lab_key)
        if s.direction == "rising":
            thesis = (
                f"{name} inference usage rising — demand tailwind for its compute/proxy exposure"
            )
            note = f"{s.canonical_key} adoption rising — evaluate for adoption"
        elif s.direction == "falling":
            thesis = f"{name} inference usage falling — watch for demand softening"
            note = f"{s.canonical_key} adoption falling — deprioritize / monitor"
        else:
            thesis = f"{name} inference usage stable"
            note = f"{s.canonical_key} adoption steady"
        out.append(
            Mover(
                canonical_key=s.canonical_key,
                lab_key=s.lab_key,
                lab_name=name,
                adoption_pct=s.adoption_pct,
                momentum=s.momentum,
                direction=s.direction,
                tickers=tickers,
                thesis=thesis,
                ai_team_note=note,
            )
        )
    return tuple(out)


RUMOR_EXPORT_MAX = 40  # cap the deduped rumor watch-list emitted to the bundle (a
# sane bound); the report renders the top few, the dashboard offers "show all"
NEWSROOM_PUBLISHERS = ("anthropic_news", "meta_newsroom", "google_ai_news")


def _tickers_for(labs_by_key: dict, lab_key: str | None) -> tuple[str, ...]:
    lab = labs_by_key.get(lab_key or "", {})
    return tuple(p["ticker"] for p in lab.get("public_proxies", []) if p.get("ticker"))


def _review_reason(evidence_url: str | None) -> str:
    """Why a lead needs a HUMAN before it's trusted (empty = fine to surface as-is).
    LinkedIn can carry a real move, but we can't verify it (no scraping) and a
    name search hits the wrong person's profile (the FinTech CEO Jared Kaplan read
    as Anthropic's). We keep the lead but flag it loudly rather than trust or drop it."""
    if evidence_url and "linkedin.com" in evidence_url.lower():
        return (
            "LinkedIn source — we can't verify it (no scraping) and it's namesake-prone; "
            "confirm the person and the move by hand before trusting."
        )
    return ""


def _move_items(conn: sqlite3.Connection, labs_by_key: dict) -> tuple[MoveItem, ...]:
    """Verified moves first (all), then the top rumors ranked by MATERIALITY —
    a blend of the subject's contributor score (who-matters) and crowd-attention,
    so a top-contributor's departure surfaces even with zero web buzz (a bare
    Brave/web lead has attention 0). n_sources = distinct lanes (corroboration)."""
    from frontier_intel.registry.discover import load_contributor_signals
    from frontier_intel.registry.resolution import normalize_person
    from frontier_intel.registry.scoring import rank as _rank

    n_sources = {
        (r["person"], r["to_org"]): r["n"]
        for r in conn.execute(
            "SELECT person, to_org, COUNT(DISTINCT source) AS n FROM move_leads "
            "GROUP BY person, to_org"
        )
    }
    # who-matters weight: the contributor score, keyed by normalized name (as
    # move_leads.person is stored) so a lead joins to the register ranking.
    score_of = {normalize_person(z.name): z.score for z in _rank(load_contributor_signals(conn))}

    def _item(r, status: str, alts: tuple[str, ...] = ()) -> MoveItem:
        dest = labs_by_key.get(r["to_org"], {})
        tickers = _tickers_for(labs_by_key, r["to_org"])
        dest_name = dest.get("name", r["to_org"])
        note = (
            f"{r['person']} → {dest_name}"
            if tickers
            else f"{r['person']} → {dest_name} (private/unknown destination — watch)"
        )
        return MoveItem(
            person=r["person"],
            from_org=r["from_org"],
            to_org=r["to_org"],
            when=(r["when_hint"] or r["first_seen"] or "")[:10] or None,
            status=status,
            n_sources=n_sources.get((r["person"], r["to_org"]), 1),
            attention=int(r["attention"] or 0),
            evidence_url=r["evidence_url"],
            tickers=tickers,
            note=note,
            from_name=labs_by_key.get(r["from_org"] or "", {}).get("name"),
            to_name=dest_name,
            subject_score=round(score_of.get(normalize_person(r["person"]), 0.0), 4),
            alt_destinations=alts,
            review=_review_reason(r["evidence_url"]),
        )

    verified = [
        _item(r, "verified")
        for r in conn.execute(
            "SELECT person, from_org, to_org, when_hint, first_seen, attention, evidence_url "
            "FROM move_leads WHERE status='confirmed' ORDER BY first_seen DESC"
        )
    ]
    # rumor tier: rank ALL unverified leads by materiality, then take the top few.
    rows = conn.execute(
        "SELECT person, from_org, to_org, when_hint, first_seen, attention, evidence_url, source "
        "FROM move_leads WHERE status='unverified'"
    ).fetchall()

    _ATT_FULL = 300.0  # points+comments that counts as "the crowd really cares" (absolute,
    # NOT max-relative: a set of quiet leads must not inflate a 5-point story to full weight)

    def _materiality(r) -> float:
        contribution = score_of.get(normalize_person(r["person"]), 0.0)
        att_norm = min(int(r["attention"] or 0) / _ATT_FULL, 1.0)
        self_bonus = 0.1 if r["source"] == "x_person" else 0.0  # self-announcements are precise
        return min(1.0, 0.6 * contribution + 0.3 * att_norm + self_bonus)

    # ONE card per person: a person has one move story; multiple to_orgs are
    # competing candidate destinations (some may be mis-detections of the origin),
    # not separate events. Representative = the person's highest-materiality lead;
    # the rest become alt_destinations. Frees the tier from one loud name's dupes.
    from collections import defaultdict

    groups: dict[str, list] = defaultdict(list)
    for r in rows:
        groups[normalize_person(r["person"])].append(r)

    def _dest_disp(to_org: str) -> str:
        return labs_by_key.get(to_org, {}).get("name", to_org)

    reps: list[tuple] = []
    for leads in groups.values():
        leads = sorted(
            leads,
            key=lambda r: (_materiality(r), n_sources.get((r["person"], r["to_org"]), 1)),
            reverse=True,
        )
        rep = leads[0]
        alts = tuple(
            dict.fromkeys(
                _dest_disp(x["to_org"]) for x in leads[1:] if x["to_org"] != rep["to_org"]
            )
        )
        reps.append((rep, alts))
    reps.sort(key=lambda ra: _materiality(ra[0]), reverse=True)
    # return the full deduped watch-list (bounded) — the renderer/dashboard decide
    # how many to SHOW; the data layer no longer hides the tail.
    rumors = [_item(rep, "rumor", alts) for rep, alts in reps[:RUMOR_EXPORT_MAX]]
    return tuple(verified + rumors)


# Lead-quality gate for the reports' "Recent developments" lead: an item enters
# only if it is DATED, inside the window, and above the floor. Enforces the
# section heading in code (F5: don't ship a heading the code doesn't honor) and
# keeps weak PR out of the lead — undated newsroom titles score exactly 0.25 and
# even freshly-dated ones top out at 0.46 (recency*0.30 + 0.8*0.20), so the 0.5
# floor excludes headline-only items until they carry real engagement evidence.
_LEAD_FLOOR = 0.5
_LEAD_WINDOW_DAYS = 90


def _in_lead_window(event_date: str | None, as_of: date) -> bool:
    if not event_date:
        return False  # undated -> cannot claim "last 90 days"; excluded
    lo = (as_of - timedelta(days=_LEAD_WINDOW_DAYS)).isoformat()
    return lo <= event_date <= as_of.isoformat()


def _value_chain_reads(conn: sqlite3.Connection, families: dict) -> dict[str, LeadValueChain]:
    """source_url -> the value-chain read, from the recent_insight_techniques tags
    (Option B). family 'other' (or a family with no tickers) yields a read with
    empty names — the honest 'classified, no compute edge' case."""
    try:
        rows = conn.execute(
            "SELECT source_url, family, confidence, rationale FROM recent_insight_techniques "
            "WHERE prompt_version = ?",
            (RECENT_TECH_VERSION,),
        ).fetchall()
    except sqlite3.OperationalError:  # table absent on a fresh DB
        return {}
    out: dict[str, LeadValueChain] = {}
    for r in rows:
        fam = families.get(r["family"])
        out[r["source_url"]] = LeadValueChain(
            family=r["family"],
            family_name=fam.name if fam else r["family"],
            accrues=fam.value_accrues if fam else "",
            direction=fam.direction if fam else "",
            near=tuple(fam.tickers) if fam else (),
            midlarge=tuple(fam.midlarge) if fam else (),
            thesis=fam.thesis if fam else "",
            confidence=r["confidence"] or "",
            rationale=r["rationale"] or "",
        )
    return out


def _recent_materiality_reads(
    conn: sqlite3.Connection,
) -> dict[str, dict[str, LeadMateriality]]:
    """source_url -> {persona -> LeadMateriality}, from the recent_materiality
    verdicts (Option B judgment layer). Groups both vendors' blind calls and
    computes concordance: contested = the two disagree by ≥2 on the 1-5 scale; the
    consensus score is the conservative (lower) one so a contested item can't jump
    the lead on a single model's high call."""
    from frontier_intel.delivery.materiality import PERSONAS as _MAT_PERSONAS
    from frontier_intel.delivery.materiality import verdict_for

    try:
        rows = conn.execute(
            "SELECT source_url, persona, vendor, score, verdict, rationale "
            "FROM recent_materiality WHERE prompt_version = ?",
            (RECENT_MATERIALITY_VERSION,),
        ).fetchall()
    except sqlite3.OperationalError:  # table absent on a fresh DB
        return {}

    grouped: dict[str, dict[str, list]] = {}
    for r in rows:
        grouped.setdefault(r["source_url"], {}).setdefault(r["persona"], []).append(r)

    out: dict[str, dict[str, LeadMateriality]] = {}
    for url, personas in grouped.items():
        for persona, vrows in personas.items():
            # Verdict label is DERIVED from the score (rubric), not read from the
            # model's free-text field — so a card's score and label can't contradict.
            verdicts = tuple(
                VendorVerdict(
                    vendor=r["vendor"],
                    score=r["score"],
                    verdict=verdict_for(persona, r["score"]),
                    rationale=r["rationale"],
                )
                for r in sorted(vrows, key=lambda r: r["vendor"])
            )
            scores = [v.score for v in verdicts]
            labels = {v.verdict for v in verdicts}
            multi = len(verdicts) > 1
            # agree = same verdict LABEL (so the concord line always matches the
            # per-vendor cards); contested = a WIDE gap (≥2 on the scale); anything
            # in between is a one-notch difference (handled by the renderer).
            agree = multi and len(labels) == 1
            contested = multi and (max(scores) - min(scores) >= 2)
            consensus = min(verdicts, key=lambda v: v.score)  # conservative (lower)
            question = _MAT_PERSONAS[persona][2] if persona in _MAT_PERSONAS else ""
            out.setdefault(url, {})[persona] = LeadMateriality(
                persona=persona,
                question=question,
                verdicts=verdicts,
                score=consensus.score,
                verdict=consensus.verdict,
                agree=agree,
                contested=contested,
            )
    return out


def _insight_items(
    conn: sqlite3.Connection, labs_by_key: dict, as_of: date, families: dict | None = None
) -> tuple[InsightItem, ...]:
    """The FULL quality-gated insight pool (dated + in-window + score floor) +
    the newsroom headlines folded in LLM-free. Deliberately NOT top-N-sliced
    here: a pre-slice is persona-agnostic and score-ordered, which starves the
    renderer's per-persona kind-priority of anything to reorder (review finding:
    both personas showed identical items). Selection — persona ordering +
    per-kind/per-lab diversity caps + the shown cap — is the renderer's job;
    the truthful "N of M" denominator is this pool's size. `families` (value_chain)
    attaches the per-development value-chain read (Option B) where a tag exists."""
    from frontier_intel.registry.insight_scoring import load_scored_insights
    from frontier_intel.registry.release_importance import recency_weight

    def _lab_name(key: str) -> str:
        return labs_by_key.get(key, {}).get("name", key)

    reads = _value_chain_reads(conn, families or {})
    mat = _recent_materiality_reads(conn)

    items = [
        InsightItem(
            lab_key=s.lab_key,
            lab_name=_lab_name(s.lab_key),
            kind=s.kind,
            summary=s.summary,
            quote=s.quote,
            source_url=s.source_url,
            source_tier=s.source_tier,
            event_date=s.event_date,
            score=s.score,
            corroboration=s.corroboration,
            tickers=_tickers_for(labs_by_key, s.lab_key),
            value_chain=reads.get(s.source_url),
            breakdown=s.breakdown,
            materiality=mat.get(s.source_url, {}),
        )
        # the gate is the ONLY cut here; selection happens at render
        for s in load_scored_insights(conn, as_of)
        if _in_lead_window(s.event_date, as_of) and s.score >= _LEAD_FLOOR
    ]
    # per-publisher window (not a flat LIMIT): all newsroom rows land in one
    # retrieval batch, so a flat cut grabs a single publisher's block.
    q = ",".join("?" * len(NEWSROOM_PUBLISHERS))
    from frontier_intel.registry.insight_scoring import WEIGHTS as _IW

    _NEWSROOM_AUTHORITY = 0.8  # corporate press: official but not a technical card
    for r in conn.execute(
        f"""SELECT lab_key, title, url, published_at FROM (
                SELECT lab_key, title, url, published_at,
                       ROW_NUMBER() OVER (PARTITION BY publisher
                                          ORDER BY published_at DESC, retrieved_at DESC) rn
                FROM blog_posts WHERE publisher IN ({q}) AND title != '') WHERE rn <= 4""",
        NEWSROOM_PUBLISHERS,
    ):
        event = (r["published_at"] or "")[:10] or None
        # deliberately a PARTIAL insight_scoring recipe (recency+authority terms
        # only, same weights): headlines have no engagement/corroboration/
        # confidence to score, so this caps at 0.46 (0.30 + 0.20*0.8) — BELOW the
        # 0.5 lead floor by design. The gate therefore excludes every newsroom
        # headline today (all are undated anyway); re-entry requires enriching
        # the recipe (engagement/corroboration for newsroom), not merely dating
        # the rows. Kept as the explicit contract for that future lane.
        score = round(
            _IW["recency"] * recency_weight(event, as_of) + _IW["authority"] * _NEWSROOM_AUTHORITY,
            4,
        )
        if not (_in_lead_window(event, as_of) and score >= _LEAD_FLOOR):
            continue
        items.append(
            InsightItem(
                lab_key=r["lab_key"],
                lab_name=_lab_name(r["lab_key"]),
                kind="corporate_event",
                summary=r["title"],
                quote=r["title"],  # the headline IS the verbatim span
                source_url=r["url"],
                source_tier="newsroom",
                event_date=event,
                score=score,
                corroboration=1,
                tickers=_tickers_for(labs_by_key, r["lab_key"]),
                materiality=mat.get(r["url"], {}),
            )
        )
    return tuple(sorted(items, key=lambda i: -i.score))


def build_bundle(
    conn: sqlite3.Connection,
    *,
    run_at: str | None = None,
    value_chain_path: Path = VALUE_CHAIN_PATH,
    as_of: date | None = None,
    registry_path: str | None = None,
) -> ReportBundle:
    """DB -> ReportBundle for the pinned run (defaults to the latest scored run).

    Adoption movers carry their OWN vintage (`as_of`, default = the freshest usage
    observation), kept separate from the clustering `run_at` so the two aren't
    silently mixed (F5). Movers are empty when no OpenRouter usage has been ingested,
    so existing reports render unchanged."""
    run_at = run_at or latest_run(conn)
    if run_at is None:
        raise ValueError(
            f"no clustering run scored under materiality version {MATERIALITY_VERSION!r}"
        )
    families = load_value_chain(value_chain_path)

    named = conn.execute(
        """SELECT cluster_key, name, summary FROM cluster_names
           WHERE run_at = ? AND prompt_version = ?""",
        (run_at, MATERIALITY_VERSION),
    ).fetchall()

    movements: list[Movement] = []
    channels: set[str] = set()
    for cluster_key, name, summary in named:
        paper_ids = _paper_ids(conn, run_at, cluster_key)
        channels.add(_channel(conn, paper_ids))
        movements.append(
            Movement(
                cluster_key=cluster_key,
                name=name,
                summary=summary or "",
                paper_ids=paper_ids,
                titles=_titles(conn, paper_ids),
                claims=_claims(conn, paper_ids),
                implications=_implications(conn, paper_ids, families),
                takes=_takes(conn, run_at, cluster_key),
            )
        )

    channels.discard("unknown")
    channel = "+".join(sorted(channels)) if channels else "unknown"

    # one registry parse serves movers, moves, and insights alike
    reg = load_registry(registry_path) if registry_path else load_registry()
    labs_by_key = {lab["key"]: lab for lab in reg.get("labs", [])}

    # Adoption movers — their own vintage: default to the freshest usage observation.
    movers: tuple[Mover, ...] = ()
    movers_as_of = ""
    latest = conn.execute("SELECT MAX(observed_date) FROM model_usage").fetchone()[0]
    if latest:
        as_of_d = as_of or date.fromisoformat(latest)
        movers_as_of = as_of_d.isoformat()
        movers = _movers(conn, as_of_d, labs_by_key)

    # People moves + lab signals (both empty-safe: fresh DBs render unchanged).
    # signals_as_of anchors to TODAY, not the adoption-data date: the movers
    # deliberately carry the usage-data vintage, but the lead's 90-day window
    # gate rejects event_date > as_of — inheriting the (lagging) usage date here
    # silently dropped the FRESHEST days of intelligence (e.g. a flagship launch
    # posted the day after the last OpenRouter observation).
    signals_as_of = as_of or datetime.now(UTC).date()
    move_items = _move_items(conn, labs_by_key)
    insights = _insight_items(conn, labs_by_key, signals_as_of, families)

    # ticker -> company name, so the renderer can name a value-chain beneficiary in
    # words rather than a bare symbol (same source as the dashboard's ticker popover).
    from frontier_intel.delivery.value_chain import load_companies

    companies = {t: c.name for t, c in load_companies(value_chain_path).items()}

    ctx = ReportContext(
        generated_at=datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        git_rev=_git_rev(),
        run_at=run_at,
        channel=channel,
        materiality_version=MATERIALITY_VERSION,
        claims_version=CLAIMS_VERSION,
        techniques_version=TECHNIQUES_VERSION,
        total_movements=len(movements),
        movers_as_of=movers_as_of,
    )
    return ReportBundle(
        context=ctx,
        movements=tuple(movements),
        movers=movers,
        move_items=move_items,
        insights=insights,
        companies=companies,
    )
