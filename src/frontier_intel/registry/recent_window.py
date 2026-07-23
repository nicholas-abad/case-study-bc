"""[PURE] Phase 0 of the v3 recent flow — rank → top-N → 90-day window → velocity.

The flagship movements section is a 2023–24 citation backtest (~2-yr latency
floor). This is the free, deterministic, no-LLM first slice of the replacement:
take the contributor-score top-N, pull their (and the labs') last-~90-day output
that is ALREADY ingested, rank items by attention-velocity, and roll up who has
been materially active — a candidate list a human eyeballs before any Phase 1–3
spend is approved.

Honesty notes, carried into the rendered output:
  * paper↔attention coverage is thin (HN links exist for ~3 and HF-Papers
    featurings for ~11 of ~249 recent papers) — most papers order by authorship
    + recency, and the velocity weights are eyeball-ordering constants, not
    calibrated science.
  * blog_posts.published_at is a raw feed string (RFC-822 mostly); rows that
    fail to parse are skipped AND counted, never silently dropped.
  * paper_authors carries no entity link — author names are matched to register
    people via normalize_person (match-don't-mint); namesakes can collide.

Zone: imports no HTTP/LLM. The one impure dependency (registry.discover, which
pulls in the OpenAlex client) is deliberately NOT imported — the caller loads +
ranks contributor signals and passes the ranked list in (the `fi score` idiom).
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta

from frontier_intel.ingestion.blog.parse import parse_feed_date
from frontier_intel.registry.adoption import AdoptionScore, score_adoption
from frontier_intel.registry.insight_scoring import handle_like_medians
from frontier_intel.registry.resolution import normalize_person
from frontier_intel.registry.scoring import Scored

# Velocity weights — eyeball-ordering constants (documented above, not fitted).
# One HF-Papers featuring ≈ a solid HN story; a top-N author on the paper is the
# strongest "worth a look" prior we have while attention coverage is thin.
W_HF_FEATURE = 25.0
W_TOP_AUTHOR = 40.0
TOP_AUTHOR_CAP = 2  # >2 tracked authors adds breadth, not more signal

# Cohort = contribution (career score) × recency (latest active year). The
# second axis that lets historical veterans and current-active people coexist
# in one register and be sliced, instead of one ranking fighting itself.
COHORTS = ("established", "active_core", "rising", "dormant")


def cohort_of(
    score: float, latest_year: int | None, *, as_of_year: int, score_floor: float
) -> str:
    """Which quadrant a person sits in. `score_floor` is the high/low contribution
    cut (caller passes a percentile of the register). `active` = seen active in
    the current year (year-granular is enough for veteran-vs-active; the 90-day
    recent PASS uses precise dates elsewhere).

        high score + active  -> active_core   (feeds the recent headline)
        high score + quiet   -> established    (veterans/founders; surface on a MOVE)
        low  score + active  -> rising         (the layer-below; the gap we fill)
        low  score + quiet   -> dormant        (long tail; kept, un-enriched)
    """
    active = latest_year is not None and latest_year >= as_of_year
    high = score >= score_floor
    if high:
        return "active_core" if active else "established"
    return "rising" if active else "dormant"


@dataclass(frozen=True)
class RankedPerson:
    rank: int  # 1-based, over the whole register
    entity_id: int | None  # None when the ranked name has no person entity row
    name: str
    lab: str | None
    score: float
    latest_year: int | None = None  # most recent activity year (currency signal)
    cohort: str = ""  # established | active_core | rising | dormant (see cohort_of)


@dataclass(frozen=True)
class RecentPaper:
    arxiv_id: str
    title: str
    published_at: str  # ISO date (YYYY-MM-DD)
    hn_points: int
    hn_comments: int
    hf_features: int
    top_authors: tuple[str, ...]  # top-N people matched on the author list
    velocity: float


@dataclass(frozen=True)
class RecentPost:
    post_id: str
    handle: str
    lab_key: str
    person: str | None  # canonical name when entity-linked, None = org post
    created_at: str
    likes: int
    engagement: float  # likes / this handle's median likes (extract-gate idiom)
    text: str


@dataclass(frozen=True)
class RecentBlog:
    publisher: str
    lab_key: str | None
    title: str
    url: str
    published: str  # ISO date, parsed from the raw feed string


@dataclass(frozen=True)
class RecentPodcast:
    show: str
    title: str
    published: str


@dataclass(frozen=True)
class PersonActivity:
    person: RankedPerson
    n_papers: int
    n_posts: int
    max_velocity: float  # best velocity among their recent papers
    best_item: str | None  # title of that paper (or first recent post text)


@dataclass(frozen=True)
class MaterialPerson:
    """A register person with FRESH extracted insights attributed to them — the
    'materially recent' flag, i.e. the Phase-2 deep-dive shortlist input."""

    name: str
    lab: str | None
    n_insights: int
    top_score: float  # best insight score where the scorer covers it (else 0.0)
    evidence: str  # the best insight's summary


@dataclass(frozen=True)
class RecentWindow:
    as_of: str  # ISO date
    days: int
    cutoff: str  # ISO date, inclusive
    papers: tuple[RecentPaper, ...]  # velocity-ranked, best first
    posts: tuple[RecentPost, ...]  # engagement-ranked, best first
    blogs: tuple[RecentBlog, ...]  # newest first
    podcasts: tuple[RecentPodcast, ...]  # newest first
    blogs_unparsed: int  # rows whose published_at could not be parsed
    n_recent_authors: int  # distinct (normalized) authors on in-window papers
    n_register_authors: int  # ...of those, how many exist in the register AT ALL


def _as_iso(d: date | str) -> str:
    return d.isoformat() if isinstance(d, date) else str(d)[:10]


def top_people(
    conn: sqlite3.Connection, ranked: list[Scored], *, n: int = 40, as_of_year: int | None = None
) -> list[RankedPerson]:
    """Contributor-score top-N with entity ids, labs, and the vintage cohort
    (contribution × recency) attached.

    `ranked` comes from `scoring.rank(discover.load_contributor_signals(conn))`
    — the caller does that load (discover imports the OpenAlex client, which
    this module deliberately stays free of)."""
    # default to the CURRENT year — a hardcoded literal would silently mis-classify
    # the active/rising cohorts (cohort_of's `active` test is exact-year) once it goes stale.
    if as_of_year is None:
        as_of_year = datetime.now(UTC).year
    sig = {
        r["canonical_name"]: (r["lab_key"], r["latest_year"], r["id"])
        for r in conn.execute(
            "SELECT e.id, e.canonical_name, s.lab_key, s.latest_year "
            "FROM contributor_signals s JOIN entities e ON e.id = s.entity_id"
        )
    }
    # high-contribution cut = top-quartile score over the whole register
    all_scores = sorted(z.score for z in ranked)
    floor = all_scores[int(0.75 * (len(all_scores) - 1))] if all_scores else 0.0
    out = []
    for i, z in enumerate(ranked[:n]):
        lab, latest_year, eid = sig.get(z.name, (None, None, None))
        out.append(
            RankedPerson(
                rank=i + 1,
                entity_id=eid,
                name=z.name,
                lab=lab,
                score=z.score,
                latest_year=latest_year,
                cohort=cohort_of(z.score, latest_year, as_of_year=as_of_year, score_floor=floor),
            )
        )
    return out


def _parse_blog_date(raw: str | None) -> str | None:
    """Feed date string -> ISO date; delegates to the shared blog parser
    (ingestion/blog/parse.py — pure) so the body-capture pipeline and this
    window use ONE definition. Junk returns None (counted upstream)."""
    return parse_feed_date(raw)


def _paper_velocity(hn_points: int, hn_comments: int, hf: int, n_top_authors: int) -> float:
    return (
        hn_points
        + hn_comments
        + W_HF_FEATURE * hf
        + W_TOP_AUTHOR * min(n_top_authors, TOP_AUTHOR_CAP)
    )


def window_items(
    conn: sqlite3.Connection,
    people: list[RankedPerson],
    *,
    as_of: date | str,
    days: int = 90,
    register_names: list[str] | None = None,
) -> RecentWindow:
    """Everything already ingested in the last `days`, attention-annotated and
    velocity-ranked. Reads the DB only — zero network, zero LLM.

    `register_names` (the FULL ranked register, not just top-N) powers the
    register-overlap stat: how many in-window authors the register knows at all
    — the register-currency gap, measured."""
    as_of_iso = _as_iso(as_of)
    cutoff = (date.fromisoformat(as_of_iso) - timedelta(days=days)).isoformat()
    top_by_norm = {normalize_person(p.name): p.name for p in people}
    register_norms = {normalize_person(n) for n in (register_names or [])}

    # --- papers: attention joins + top-N-author match --------------------------
    paper_rows = conn.execute(
        "SELECT arxiv_id, title, published_at FROM papers "
        "WHERE substr(published_at, 1, 10) >= ? AND substr(published_at, 1, 10) <= ? "
        "ORDER BY published_at DESC",
        (cutoff, as_of_iso),
    ).fetchall()
    ids = [r["arxiv_id"] for r in paper_rows]
    hn: dict[str, tuple[int, int]] = {}
    hf: dict[str, int] = {}
    authors: dict[str, list[str]] = {}
    if ids:
        q = ",".join("?" * len(ids))
        for r in conn.execute(
            f"SELECT arxiv_id, SUM(COALESCE(value,0)) AS pts, "
            f"SUM(COALESCE(comments,0)) AS com FROM signals "
            f"WHERE source = 'hn' AND arxiv_id IN ({q}) GROUP BY arxiv_id",
            ids,
        ):
            hn[r["arxiv_id"]] = (r["pts"] or 0, r["com"] or 0)
        for r in conn.execute(
            f"SELECT arxiv_id, COUNT(*) AS n FROM signals "
            f"WHERE source = 'hf_papers' AND arxiv_id IN ({q}) GROUP BY arxiv_id",
            ids,
        ):
            hf[r["arxiv_id"]] = r["n"]
        recent_author_norms: set[str] = set()
        for r in conn.execute(
            f"SELECT arxiv_id, name FROM paper_authors WHERE arxiv_id IN ({q})", ids
        ):
            norm = normalize_person(r["name"])
            recent_author_norms.add(norm)
            match = top_by_norm.get(norm)
            if match:
                authors.setdefault(r["arxiv_id"], []).append(match)
    else:
        recent_author_norms = set()
    papers = tuple(
        sorted(
            (
                RecentPaper(
                    arxiv_id=r["arxiv_id"],
                    title=r["title"],
                    published_at=r["published_at"][:10],
                    hn_points=hn.get(r["arxiv_id"], (0, 0))[0],
                    hn_comments=hn.get(r["arxiv_id"], (0, 0))[1],
                    hf_features=hf.get(r["arxiv_id"], 0),
                    top_authors=tuple(sorted(set(authors.get(r["arxiv_id"], [])))),
                    velocity=_paper_velocity(
                        hn.get(r["arxiv_id"], (0, 0))[0],
                        hn.get(r["arxiv_id"], (0, 0))[1],
                        hf.get(r["arxiv_id"], 0),
                        len(set(authors.get(r["arxiv_id"], []))),
                    ),
                )
                for r in paper_rows
            ),
            key=lambda p: (-p.velocity, p.published_at, p.arxiv_id),
        )
    )

    # --- x posts: engagement vs the handle's own median ------------------------
    # the ONE median definition, shared with the extraction gate + insight scorer
    # (so this preview's ×median matches what the gate will actually select)
    handle_median = handle_like_medians(conn)
    person_of_eid = {p.entity_id: p.name for p in people if p.entity_id is not None}
    name_of_eid = {
        r["id"]: r["canonical_name"]
        for r in conn.execute("SELECT id, canonical_name FROM entities WHERE kind='person'")
    }
    posts = tuple(
        sorted(
            (
                RecentPost(
                    post_id=r["post_id"],
                    handle=r["handle"],
                    lab_key=r["lab_key"],
                    person=(
                        person_of_eid.get(r["entity_id"]) or name_of_eid.get(r["entity_id"])
                        if r["entity_id"] is not None
                        else None
                    ),
                    created_at=r["created_at"][:10],
                    likes=r["likes"] or 0,
                    engagement=(
                        round((r["likes"] or 0) / m, 2)
                        if (m := handle_median.get(r["handle"], 0.0))
                        else 0.0
                    ),
                    text=r["text"],
                )
                for r in conn.execute(
                    "SELECT post_id, handle, lab_key, entity_id, created_at, likes, text "
                    "FROM x_posts WHERE substr(created_at,1,10) >= ? "
                    "AND substr(created_at,1,10) <= ?",
                    (cutoff, as_of_iso),
                )
            ),
            key=lambda p: (-p.engagement, -p.likes, p.post_id),
        )
    )

    # --- blogs: parse raw feed dates; count what we drop ------------------------
    blogs_list: list[RecentBlog] = []
    unparsed = 0
    for r in conn.execute(
        "SELECT publisher, lab_key, title, url, published_at FROM blog_posts"
    ):
        iso = _parse_blog_date(r["published_at"])
        if iso is None:
            unparsed += 1
            continue
        if cutoff <= iso <= as_of_iso:
            blogs_list.append(
                RecentBlog(
                    publisher=r["publisher"],
                    lab_key=r["lab_key"],
                    title=r["title"] or "(untitled)",
                    url=r["url"],
                    published=iso,
                )
            )
    blogs = tuple(sorted(blogs_list, key=lambda b: (b.published, b.url), reverse=True))

    # --- podcasts: recency only (no engagement metric exists) ------------------
    podcasts = tuple(
        RecentPodcast(
            show=r["show"], title=r["title"] or "(untitled)", published=r["published_at"][:10]
        )
        for r in conn.execute(
            "SELECT show, title, published_at FROM podcast_episodes "
            "WHERE substr(published_at,1,10) >= ? AND substr(published_at,1,10) <= ? "
            "ORDER BY published_at DESC, natural_key",
            (cutoff, as_of_iso),
        )
    )

    return RecentWindow(
        as_of=as_of_iso,
        days=days,
        cutoff=cutoff,
        papers=papers,
        posts=posts,
        blogs=blogs,
        podcasts=podcasts,
        blogs_unparsed=unparsed,
        n_recent_authors=len(recent_author_norms),
        n_register_authors=len(recent_author_norms & register_norms),
    )


def person_rollup(window: RecentWindow, people: list[RankedPerson]) -> list[PersonActivity]:
    """Per top-N person: how active were they in the window, and what was their
    highest-velocity item? Sorted most-active first — the Phase-1 input."""
    out: list[PersonActivity] = []
    for p in people:
        theirs = [pp for pp in window.papers if p.name in pp.top_authors]
        posts = [po for po in window.posts if po.person == p.name]
        best = max(theirs, key=lambda x: x.velocity, default=None)
        out.append(
            PersonActivity(
                person=p,
                n_papers=len(theirs),
                n_posts=len(posts),
                max_velocity=best.velocity if best else 0.0,
                best_item=best.title if best else (posts[0].text[:80] if posts else None),
            )
        )
    out.sort(key=lambda a: (-(a.n_papers + a.n_posts), -a.max_velocity, a.person.rank))
    return out


def material_people(
    conn: sqlite3.Connection, *, since: str, as_of: date | str
) -> list[MaterialPerson]:
    """Attribute insights extracted since `since` to register people — via the
    x_posts.entity_id join for posts, and the paper-author match (match-don't-
    mint) for paper_abstract insights. Score lookup is best-effort: the scorer
    clusters insights, so a fresh insight folded under an older representative
    scores 0.0 here (counted via n_insights either way — the honest floor)."""
    from frontier_intel.registry.insight_scoring import load_scored_insights

    as_of_d = as_of if isinstance(as_of, date) else date.fromisoformat(_as_iso(as_of))
    score_of = {s.source_url: s.score for s in load_scored_insights(conn, as_of_d)}
    hits: dict[str, dict] = {}

    def add(name: str, lab: str | None, summary: str, url: str) -> None:
        h = hits.setdefault(
            name, {"lab": lab, "n": 0, "top": 0.0, "evidence": summary}
        )
        h["n"] += 1
        s = score_of.get(url, 0.0)
        if s > h["top"]:
            h["top"], h["evidence"] = s, summary

    # x-person posts: entity-linked directly
    for r in conn.execute(
        """SELECT e.canonical_name AS name, cs.lab_key AS lab, i.summary, i.source_url
           FROM insights i
           JOIN x_posts p
             ON i.source_url = 'https://x.com/' || p.handle || '/status/' || p.post_id
           JOIN entities e ON e.id = p.entity_id
           LEFT JOIN contributor_signals cs ON cs.entity_id = e.id
           WHERE i.extracted_at >= ?
           ORDER BY i.id""",
        (since,),
    ):
        add(r["name"], r["lab"], r["summary"], r["source_url"])

    # paper_abstract insights: author-name match to register persons
    persons = {
        normalize_person(r["canonical_name"]): r["canonical_name"]
        for r in conn.execute("SELECT canonical_name FROM entities WHERE kind='person'")
    }
    labs = {
        r["canonical_name"]: r["lab_key"]
        for r in conn.execute(
            "SELECT e.canonical_name, s.lab_key FROM contributor_signals s "
            "JOIN entities e ON e.id = s.entity_id"
        )
    }
    prefix = "https://arxiv.org/abs/"
    for r in conn.execute(
        """SELECT source_url, summary FROM insights
           WHERE source_type = 'paper_abstract' AND extracted_at >= ?
           ORDER BY id""",
        (since,),
    ):
        aid = r["source_url"].removeprefix(prefix)
        # dedupe matched persons per paper: two byline spellings (or two author
        # rows) normalizing to the same person must count the insight ONCE
        matched = {
            persons[normalize_person(a["name"])]
            for a in conn.execute(
                "SELECT name FROM paper_authors WHERE arxiv_id = ?", (aid,)
            )
            if normalize_person(a["name"]) in persons
        }
        for name in sorted(matched):
            add(name, labs.get(name), r["summary"], r["source_url"])

    out = [
        MaterialPerson(name=k, lab=v["lab"], n_insights=v["n"],
                       top_score=round(v["top"], 3), evidence=v["evidence"])
        for k, v in hits.items()
    ]
    out.sort(key=lambda m: (-m.top_score, -m.n_insights, m.name))
    return out


def model_movers(
    conn: sqlite3.Connection, *, as_of: date | str, top: int = 10
) -> tuple[list[AdoptionScore], list[AdoptionScore]]:
    """(risers, fallers) by 90-day OpenRouter momentum — the demand corroboration."""
    scores = score_adoption(conn, as_of, window_days=90)
    risers = sorted(
        (s for s in scores if s.direction == "rising"),
        key=lambda s: (-s.momentum, s.canonical_key),
    )[:top]
    fallers = sorted(
        (s for s in scores if s.direction == "falling"),
        key=lambda s: (s.momentum, s.canonical_key),
    )[:top]
    return risers, fallers


def _median_note(window: RecentWindow) -> str:
    n_att = sum(1 for p in window.papers if p.hn_points or p.hf_features)
    return (
        f"attention coverage is thin ({n_att} of {len(window.papers)} recent papers "
        "have any HN/HF signal) — most papers order by tracked-author presence + recency"
    )


def render_markdown(
    window: RecentWindow,
    people: list[RankedPerson],
    activity: list[PersonActivity],
    risers: list[AdoptionScore],
    fallers: list[AdoptionScore],
    *,
    max_items: int = 25,
) -> str:
    """The Phase-0 eyeball artifact — deterministic, honest-caveats footer."""
    L: list[str] = []
    L.append("# Recent window — Phase 0 candidate list (no LLM, no spend)")
    L.append("")
    L.append(
        f"Window: **{window.cutoff} → {window.as_of}** ({window.days} days) · "
        f"papers {len(window.papers)} · posts {len(window.posts)} · "
        f"blogs {len(window.blogs)} · podcasts {len(window.podcasts)} · "
        f"top-N people {len(people)}"
    )

    L.append("")
    L.append("## Top items by attention-velocity")
    L.append("")
    L.append("| velocity | paper | date | HN pts/com | HF | tracked authors |")
    L.append("|---:|---|---|---|---|---|")
    for p in window.papers[:max_items]:
        who = ", ".join(p.top_authors) if p.top_authors else "—"
        L.append(
            f"| {p.velocity:.0f} | {p.title[:80]} | {p.published_at} "
            f"| {p.hn_points}/{p.hn_comments} | {p.hf_features} | {who} |"
        )

    L.append("")
    L.append("## High-engagement posts (vs the handle's own median)")
    L.append("")
    L.append("| ×median | likes | who | lab | date | text |")
    L.append("|---:|---:|---|---|---|---|")
    for po in window.posts[:max_items]:
        who = po.person or f"@{po.handle} (org)"
        text = po.text[:90].replace("|", "\\|").replace("\n", " ")
        L.append(
            f"| {po.engagement:.1f} | {po.likes} | {who} | {po.lab_key} "
            f"| {po.created_at} | {text} |"
        )

    L.append("")
    L.append("## Who's been active (top-N rollup — the Phase-1 shortlist input)")
    L.append("")
    L.append("| rank | person | cohort | lab | papers | posts | best recent item |")
    L.append("|---:|---|---|---|---:|---:|---|")
    for a in activity:
        if a.n_papers == 0 and a.n_posts == 0:
            continue
        best = (a.best_item or "—")[:80].replace("|", "\\|").replace("\n", " ")
        L.append(
            f"| {a.person.rank} | {a.person.name} | {a.person.cohort or '—'} "
            f"| {a.person.lab or '—'} | {a.n_papers} | {a.n_posts} | {best} |"
        )
    quiet = sum(1 for a in activity if a.n_papers == 0 and a.n_posts == 0)
    L.append("")
    L.append(f"*{quiet} of the top {len(activity)} had no ingested output in the window.*")
    if window.n_recent_authors:
        L.append("")
        L.append(
            f"**Register overlap, read honestly:** the register knows "
            f"**{window.n_register_authors}** of **{window.n_recent_authors}** in-window "
            "paper authors — but the recent-paper corpus is a BROAD arXiv sweep "
            "(cs.LG/AI/CL/CV), so most of those authors were never register targets; low "
            "overlap here is expected, not a register failure. The real currency signal "
            "is the rollup above: the top-N (2022–24 landmark authors, many now "
            "founders/execs who no longer publish) show almost no recent output in ANY "
            "ingested lane — which is why Phase 1 should lean on the lab-anchored lanes "
            "(X, blogs) and gate the paper lane, and Phase 2 verifies current roles."
        )

    L.append("")
    L.append("## Adoption movers (90-day OpenRouter momentum — demand corroboration)")
    L.append("")
    L.append("| direction | model | lab | momentum | adoption %ile |")
    L.append("|---|---|---|---:|---:|")
    for s in risers:
        L.append(
            f"| ▲ rising | {s.canonical_key} | {s.lab_key or '—'} "
            f"| {s.momentum:+.2f} | {s.adoption_pct:.2f} |"
        )
    for s in fallers:
        L.append(
            f"| ▼ falling | {s.canonical_key} | {s.lab_key or '—'} "
            f"| {s.momentum:+.2f} | {s.adoption_pct:.2f} |"
        )

    L.append("")
    L.append("## Fresh lab blog posts")
    L.append("")
    for b in window.blogs[:max_items]:
        L.append(f"- {b.published} · **{b.publisher}** — [{b.title[:90]}]({b.url})")

    L.append("")
    L.append("---")
    L.append(
        "**Honest caveats:** " + _median_note(window) + "; velocity weights are "
        "eyeball-ordering constants (documented in `recent_window.py`), not calibrated; "
        f"{window.blogs_unparsed} blog rows had unparseable feed dates and were skipped "
        "(counted, not hidden); author→person matching is by normalized name "
        "(namesakes can collide); conference talks have no in-window rows (seasonal — "
        "latest Dec-2025); podcasts listed for coverage, no engagement metric exists."
    )
    L.append("")
    return "\n".join(L)
