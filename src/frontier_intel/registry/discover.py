"""Register-first discovery (impure: OpenAlex HTTP + DB writes).

Populates the register from labs' OFFICIAL research output rather than from
citation bursts: for each lab, OpenAlex works-based discovery finds the people
who published under the lab's affiliation recently (incl. the layer-below),
each with a disambiguated OpenAlex author id. People + identities land in the
existing entities/identities tables via the accumulator, with provenance.

Also builds the RegisterView the pure eval harness scores, and fetches the gold
rosters' author lists (ground truth) — kept independent of discovery
(exclude_arxiv) so roster-recall is non-circular.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Callable
from dataclasses import dataclass, field

import yaml

from frontier_intel.ingestion.openalex.client import DiscoveredAuthor, OpenAlexClient
from frontier_intel.registry import accumulator, moves, scoring
from frontier_intel.registry.resolution import is_alphabetical, normalize_person

# Each lab's LANDMARK REPORTS (arXiv ids) — the "official research output"
# discovery channel. Fetching these author lists (a) recovers labs OpenAlex can't
# find by institution (Anthropic's papers ARE indexed even though its institution
# returns 0 authors), and (b) sidesteps OpenAlex institution-id fragmentation
# (we fetch specific papers, not institution queries). Curated = the labs' major
# reports (judgment); NONE overlap the gold rosters (kept non-circular).
LAB_REPORTS: dict[str, list[str]] = {
    # Papers marked (arXiv-only) return 0 authorships from OpenAlex — org-authored
    # flagship reports — but arXiv's own metadata carries the full team. The arXiv
    # fallback in discover_reports recovers them, so the register can finally SEE
    # the OpenAI/Meta-flagship/DeepSeek-R1 teams OpenAlex is blind to.
    # InstructGPT, Whisper, GPT-4 (arXiv-only, 281 authors)
    "openai": ["2203.02155", "2212.04356", "2303.08774"],
    "anthropic": [
        "2212.08073",
        "2401.05566",
        "2209.11895",
    ],  # Constitutional AI, Sleeper Agents, induction heads
    "google_deepmind": ["2203.15556", "2204.14198", "2403.08295"],  # Chinchilla, Flamingo, Gemma
    # Llama 2, Code Llama, Llama 1, Llama 3 herd (arXiv-only, 561 authors)
    "meta_fair": ["2307.09288", "2308.12950", "2302.13971", "2407.21783"],
    "xai": [],
    "mistral": ["2310.06825", "2401.04088"],  # Mistral 7B, Mixtral
    # DeepSeek LLM, V2, Math, R1 (arXiv-only, 200 authors)
    "deepseek": ["2401.02954", "2405.04434", "2402.03300", "2501.12948"],
    "qwen": ["2309.16609", "2407.10671"],  # Qwen, Qwen2
}

# lab key -> OpenAlex institution search string (approximate; some resolve poorly
# -> honest coverage gaps, reported by the eval).
LAB_SEARCH: dict[str, str] = {
    "openai": "OpenAI",
    "anthropic": "Anthropic",
    "google_deepmind": "Google DeepMind",
    "meta_fair": "Meta",
    "xai": "xAI",
    "mistral": "Mistral AI",
    "deepseek": "DeepSeek",
    "qwen": "Alibaba",
}


def discover_lab(
    client: OpenAlexClient,
    lab_key: str,
    *,
    since: str,
    max_works: int,
    exclude_arxiv: set[str],
    min_works: int = 2,
) -> tuple[str | None, list[DiscoveredAuthor]]:
    """Resolve the lab's institution and return its recent-work authors, keeping
    only people on >= min_works of the lab's works (drops one-off external
    co-authors; survives OpenAlex institution-id fragmentation). Returns
    (institution_id_or_None, authors)."""
    search = LAB_SEARCH.get(lab_key, lab_key)
    inst = client.resolve_institution(search)
    if inst is None:
        return None, []
    authors = client.recent_work_authors(
        inst.openalex_id, since=since, max_works=max_works, exclude_arxiv=exclude_arxiv
    )
    return inst.openalex_id, [a for a in authors if a.lab_works >= min_works]


def persist(
    conn: sqlite3.Connection, lab_key: str, inst_id: str, authors: list[DiscoveredAuthor], now: str
) -> int:
    """Persist discovered people to entities/identities with provenance."""
    n = 0
    for a in authors:
        eid = accumulator.get_or_create_entity(
            conn, kind="person", name=a.name, origin="openalex", now=now
        )
        accumulator.add_identity(
            conn,
            eid,
            namespace="openalex",
            value=a.openalex_id,
            tier="confirmed",
            evidence_url=f"https://openalex.org/{a.openalex_id}",
            now=now,
        )
        accumulator.add_identity(
            conn,
            eid,
            namespace="arxiv_author",
            value=a.name,
            tier="strong",
            evidence_url=None,
            now=now,
        )
        conn.execute(
            """INSERT OR IGNORE INTO entity_promotions
               (entity_id, reason, paper_id, burst_id, detail, observed_at)
               VALUES (?, 'openalex_work_author', NULL, NULL, ?, ?)""",
            (eid, f"published under {lab_key} ({inst_id}); {a.lab_works} recent lab works", now),
        )
        n += 1
    conn.commit()
    return n


# Some reports list the ORG itself as an author byline (GPT-4 -> "OpenAI", R1 ->
# "DeepSeek-AI"). Those are not people and must not enter the register. Matched on
# the normalized form (exact), NOT substring — a substring rule would wrongly drop
# real people ("Yu", anyone with "ai" in their name).
_ORG_AUTHORS: frozenset[str] = frozenset(
    normalize_person(o)
    for o in (
        "OpenAI", "DeepSeek-AI", "DeepSeek", "Google DeepMind", "Meta AI", "Mistral AI",
        "Gemini Team", "Llama Team", "Qwen Team", "Core Team", "xAI",
    )
)


def _is_org_author(name: str) -> bool:
    n = normalize_person(name)
    return n in _ORG_AUTHORS or n.endswith(" team")


def discover_reports(
    client: OpenAlexClient,
    lab_key: str,
    *,
    exclude_arxiv: set[str],
    arxiv_fallback: Callable[[str], list[str] | None] | None = None,
) -> list[tuple[str, str, int, int, bool]]:
    """Author (name, report_arxiv_id, position, n_authors, is_alphabetical) tuples
    from the lab's landmark reports. Recovers labs OpenAlex can't find by institution
    + is immune to institution-id fragmentation. Skips reports in exclude_arxiv (gold
    rosters) for non-circularity.

    arxiv_fallback (ArxivClient.authors_by_arxiv) is consulted ONLY when OpenAlex
    yields 0 authors for a paper — the org-authored flagship reports (GPT-4, Llama 3,
    DeepSeek-R1) OpenAlex is blind to but arXiv's own metadata carries in full.

    position is 0-based; is_alphabetical flags reports whose author list is ordered by
    surname (position carries no seniority there — the scorer voids it)."""
    out: list[tuple[str, str, int, int, bool]] = []
    for aid in LAB_REPORTS.get(lab_key, []):
        if aid in exclude_arxiv:
            continue
        authors = client.work_authors_by_arxiv(aid) or []
        if not authors and arxiv_fallback is not None:
            authors = arxiv_fallback(aid) or []
        authors = [a for a in authors if not _is_org_author(a)]  # drop org bylines
        n = len(authors)
        alpha = is_alphabetical(authors)
        for pos, name in enumerate(authors):
            out.append((name, aid, pos, n, alpha))
    return out


def persist_report_people(
    conn: sqlite3.Connection,
    lab_key: str,
    pairs: list[tuple[str, str, int, int, bool]],
    now: str,
) -> int:
    """Persist report-discovered people with provenance AND the raw per-report
    author position (report_authorships). All inserts are idempotent, so we record
    every (person, report) authorship — one person on two reports = two rows."""
    names = set()
    for name, aid, pos, n, alpha in pairs:
        eid = accumulator.get_or_create_entity(
            conn, kind="person", name=name, origin="lab_report", now=now
        )
        names.add(name)
        accumulator.add_identity(
            conn,
            eid,
            namespace="arxiv_author",
            value=name,
            tier="strong",
            evidence_url=f"https://arxiv.org/abs/{aid}",
            now=now,
        )
        conn.execute(
            """INSERT OR IGNORE INTO entity_promotions
               (entity_id, reason, paper_id, burst_id, detail, observed_at)
               VALUES (?, 'lab_report_author', ?, NULL, ?, ?)""",
            (eid, aid, f"author of {lab_key} report {aid}", now),
        )
        conn.execute(
            """INSERT OR IGNORE INTO report_authorships
               (entity_id, arxiv_id, position, n_authors, alphabetical)
               VALUES (?, ?, ?, ?, ?)""",
            (eid, aid, pos, n, 1 if alpha else 0),
        )
    conn.commit()
    return len(names)


@dataclass
class SignalRecord:
    """Aggregated per-person scoring signals (one person, across channels)."""

    name: str
    lab_key: str | None = None
    n_lab_works: int = 0
    n_reports: int = 0  # raw count (provenance)
    report_credit: float = 0.0  # size-weighted report breadth (feeds the scorer)
    position_credit: float = 0.0  # summed U-shaped author-position credit
    alphabetical_n: int = 0
    sources: set[str] = field(default_factory=set)


def build_contributor_signals(
    discovered: dict[str, list[DiscoveredAuthor]],
    report_tuples: dict[str, list[tuple[str, str, int, int, bool]]],
) -> dict[str, SignalRecord]:
    """Aggregate discovery output into per-person signal records, keyed by
    normalized name (the entity key). Pure (no DB, no HTTP): unit-testable, and
    re-running discovery yields the same records so persistence stays idempotent."""
    recs: dict[str, SignalRecord] = {}

    def rec_for(name: str) -> SignalRecord:
        key = normalize_person(name)
        r = recs.get(key)
        if r is None:
            r = recs[key] = SignalRecord(name=name)
        return r

    # OpenAlex institution channel → frequency (recent lab works)
    for lab_key, authors in discovered.items():
        for a in authors:
            r = rec_for(a.name)
            r.lab_key = r.lab_key or lab_key
            r.n_lab_works = max(r.n_lab_works, a.lab_works)
            r.sources.add("openalex")

    # Landmark-report channel → report count + author position (alphabetical-aware)
    for lab_key, tuples in report_tuples.items():
        seen: set[tuple[str, str]] = set()
        for name, aid, pos, n, alpha in tuples:
            dedup = (normalize_person(name), aid)
            if dedup in seen:
                continue
            seen.add(dedup)
            r = rec_for(name)
            r.lab_key = r.lab_key or lab_key
            r.n_reports += 1
            # breadth credit down-weighted by author-list size (a focused report >>
            # 1-of-561 on a flagship mega-report) — see scoring.report_size_weight
            r.report_credit += scoring.report_size_weight(n)
            r.sources.add("lab_report")
            if alpha:
                # alphabetical → position ≠ seniority, so credit the EXPECTED
                # (mean) position value rather than voiding to zero (which locked
                # alphabetical-lab authors out of the position signal entirely).
                r.alphabetical_n += 1
                r.position_credit += scoring.expected_position_credit(n)
            else:
                # U-shaped credit: first AND last authors score high, middle low
                # (a sole author scores highest — they are both ends).
                r.position_credit += scoring.position_weight(pos, n)
    return recs


def persist_contributor_signals(
    conn: sqlite3.Connection, records: dict[str, SignalRecord], now: str
) -> int:
    """Upsert per-person signals. Recomputed fully each run; the ON CONFLICT touches
    only the discovery-owned columns, so GitHub-owned columns (github_login,
    n_repos_owned) survive a re-run."""
    for r in records.values():
        eid = accumulator.get_or_create_entity(
            conn, kind="person", name=r.name, origin="openalex", now=now
        )
        conn.execute(
            """INSERT INTO contributor_signals
                   (entity_id, lab_key, n_lab_works, n_reports, report_credit, position_credit,
                    alphabetical_n, sources, updated_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
               ON CONFLICT(entity_id) DO UPDATE SET
                   lab_key=excluded.lab_key,
                   n_lab_works=excluded.n_lab_works,
                   n_reports=excluded.n_reports,
                   report_credit=excluded.report_credit,
                   position_credit=excluded.position_credit,
                   alphabetical_n=excluded.alphabetical_n,
                   -- keep the github marker if a github pass already set it
                   -- (n_sources is derived from columns, but keep the label honest)
                   sources=CASE
                       WHEN instr(contributor_signals.sources, 'github') > 0
                           THEN excluded.sources || ',github'
                       ELSE excluded.sources END,
                   updated_at=excluded.updated_at""",
            (
                eid,
                r.lab_key,
                r.n_lab_works,
                r.n_reports,
                round(r.report_credit, 4),
                round(r.position_credit, 4),
                r.alphabetical_n,
                ",".join(sorted(r.sources)),
                now,
            ),
        )
    conn.commit()
    return len(records)


def upsert_github_signal(
    conn: sqlite3.Connection,
    entity_id: int,
    *,
    github_login: str,
    n_repos_owned: int,
    lab_key: str | None,
    now: str,
) -> None:
    """Write the GitHub-owned columns of contributor_signals, preserving the
    discovery-owned columns (n_lab_works, n_reports, positions) and merging
    'github' into the sources set. The inverse ownership of persist_contributor_signals."""
    conn.execute(
        """INSERT INTO contributor_signals
               (entity_id, lab_key, github_login, n_repos_owned, sources, updated_at)
           VALUES (?, ?, ?, ?, 'github', ?)
           ON CONFLICT(entity_id) DO UPDATE SET
               github_login=excluded.github_login,
               n_repos_owned=excluded.n_repos_owned,
               lab_key=COALESCE(contributor_signals.lab_key, excluded.lab_key),
               sources=CASE
                   WHEN instr(contributor_signals.sources, 'github') > 0
                       THEN contributor_signals.sources
                   WHEN contributor_signals.sources = '' THEN 'github'
                   ELSE contributor_signals.sources || ',github' END,
               updated_at=excluded.updated_at""",
        (entity_id, lab_key, github_login, n_repos_owned, now),
    )


def load_contributor_signals(conn: sqlite3.Connection) -> list[scoring.ContributorSignals]:
    """Read materialized signals into the (pure) scorer's input records, one per
    person. n_sources is derived from the COLUMNS (which channels actually have
    data), not the stored `sources` label — so cross-channel upsert ordering can
    never corrupt the corroboration signal."""
    rows = conn.execute(
        """SELECT e.canonical_name AS name, s.n_lab_works, s.n_reports, s.report_credit,
                  s.position_credit, s.n_repos_owned, s.github_login, s.adoption_credit
           FROM contributor_signals s JOIN entities e ON e.id = s.entity_id"""
    ).fetchall()
    out: list[scoring.ContributorSignals] = []
    for r in rows:
        n_sources = (
            (1 if r["n_lab_works"] > 0 else 0)
            + (1 if r["n_reports"] > 0 else 0)
            + (1 if r["github_login"] else 0)
        )
        out.append(
            scoring.ContributorSignals(
                name=r["name"],
                n_lab_works=r["n_lab_works"],
                n_reports=r["n_reports"],
                report_credit=r["report_credit"],
                position_credit=r["position_credit"],
                n_repos_owned=r["n_repos_owned"],
                n_sources=n_sources,
                adoption_credit=r["adoption_credit"],
            )
        )
    return out


def load_report_authorships(
    conn: sqlite3.Connection,
) -> dict[str, list[tuple[int, int, bool]]]:
    """Per-person raw author positions: canonical_name -> [(position, n_authors,
    alphabetical), ...]. Feeds scripts/position_sweep.py so the position model can
    be re-derived and re-measured without re-running discovery."""
    out: dict[str, list[tuple[int, int, bool]]] = {}
    rows = conn.execute(
        """SELECT e.canonical_name AS name, a.position, a.n_authors, a.alphabetical
           FROM report_authorships a JOIN entities e ON e.id = a.entity_id"""
    ).fetchall()
    for r in rows:
        out.setdefault(r["name"], []).append(
            (r["position"], r["n_authors"], bool(r["alphabetical"]))
        )
    return out


def register_inputs(
    discovered: dict[str, list[DiscoveredAuthor]],
) -> tuple[list[str], list[tuple[str, str, int]]]:
    """Raw inputs for RegisterView.build (which applies name_key/ident_key):
    names + (source, id, cluster_id) identities. Clusters are keyed by OpenAlex
    id (ER v2: same id = same person; same name/different id = different people,
    so no Wei-Wang over-merge). Kept eval-import-free — the runner builds the view."""
    names: list[str] = []
    identities: list[tuple[str, str, int]] = []
    cluster_of: dict[str, int] = {}
    nxt = 0
    for authors in discovered.values():
        for a in authors:
            names.append(a.name)
            if a.openalex_id not in cluster_of:
                cluster_of[a.openalex_id] = nxt
                nxt += 1
            c = cluster_of[a.openalex_id]
            identities.append(("arxiv", a.name, c))
            identities.append(("openalex", a.openalex_id, c))
    return names, identities


# Gold's lab-suffix convention for namesake disambiguation ("Yang Li (Meta)").
_LAB_LABEL = {
    "google_deepmind": "DeepMind",
    "meta_fair": "Meta",
    "meta": "Meta",
    "openai": "OpenAI",
    "anthropic": "Anthropic",
    "deepseek": "DeepSeek",
    "qwen": "Qwen",
    "mistral": "Mistral",
    "xai": "xAI",
}


def build_identity_clusters(
    discovered: dict[str, list[DiscoveredAuthor]], conn: sqlite3.Connection
) -> tuple[list[str], list[tuple[str, str, int]]]:
    """Like register_inputs, but ALSO attaches github/x handles to the right
    OpenAlex-disambiguated cluster — so cross-source ER pairs become scoreable.

    ER discipline (precision over recall): clusters key on the OpenAlex author id,
    so two real people sharing a name (different ids) stay in different clusters
    (the Wei-Wang guard). A handle is attached ONLY when its person's normalized
    name maps to exactly ONE discovered OpenAlex id — an ambiguous (namesake) or
    unknown name leaves the handle unattached (unscoreable).

    NOTE: namesake-RESISTANT, not namesake-proof. The one-id guard only resolves
    ambiguity WITHIN OpenAlex discovery; the name→handle link is still exact-name, so
    a handle could still attach to a same-named person. Cross-source ID linkage
    (PDL handles) is the real fix; here handles are confirmed/strong-tier only."""
    names, identities = register_inputs(discovered)

    # normalized name -> set of OpenAlex ids seen for it, and the cluster per id
    name_ids: dict[str, set[str]] = {}
    cluster_of: dict[str, int] = {}
    for src, value, c in identities:
        if src == "openalex":
            cluster_of[value] = c
    for authors in discovered.values():
        for a in authors:
            name_ids.setdefault(normalize_person(a.name), set()).add(a.openalex_id)

    # attach DB-stored github/x handles to the unambiguous author cluster
    rows = conn.execute(
        """SELECT e.canonical_name AS name, i.namespace AS ns, i.value AS value
           FROM identities i JOIN entities e ON e.id = i.entity_id
           WHERE i.namespace IN ('github', 'x') AND i.tier IN ('confirmed', 'strong')"""
    ).fetchall()
    next_cluster = max(cluster_of.values(), default=-1) + 1
    minted: dict[str, int] = {}  # normalized name -> cluster minted for an undiscovered person
    for r in rows:
        norm = normalize_person(r["name"])
        ids = name_ids.get(norm)
        if ids and len(ids) == 1:  # unambiguous → safe to link
            identities.append((r["ns"], r["value"], cluster_of[next(iter(ids))]))
        elif not ids:
            # A verified identity for a person OUTSIDE this run's discovery
            # (departed alumni like Karpathy; OpenAlex-invisible labs like
            # Anthropic). The stored link is itself the same-person assertion
            # (human/API-verified, confirmed/strong tier), so the ENTITY forms
            # its own cluster — the arxiv-name and the handle land together
            # WITHOUT any name→author inference (the namesake guard is
            # untouched: names with >=2 discovered ids still skip below).
            # Identities only — never added to `names`, so coverage/rediscovery
            # metrics can't be inflated by seeds.
            c = minted.get(norm)
            if c is None:
                c = next_cluster
                next_cluster += 1
                minted[norm] = c
                identities.append(("arxiv", r["name"], c))
            identities.append((r["ns"], r["value"], c))
        # ambiguous (>=2 discovered ids): leave unattached — never an FP

    # NAMESAKE pairs scoreable: a name carried by >=2 OpenAlex ids also emits
    # per-id SYNTHETIC arXiv identities in the gold's disambiguation conventions —
    # "(author A/B)" letters (deterministic: sorted by id) and "(LabLabel)" where
    # each id sits in exactly one distinct lab. The clusters stay split (key =
    # author id), so a gold namesake pair scores as correctly-unmerged instead of
    # unscoreable — the guard itself is unchanged; only its measurability improves.
    lab_of_id: dict[str, set[str]] = {}
    for lab_key, authors in discovered.items():
        for a in authors:
            lab_of_id.setdefault(a.openalex_id, set()).add(lab_key)
    for name, ids in name_ids.items():
        if len(ids) < 2:
            continue
        ordered = sorted(ids)
        # strict=False: >10 namesakes just stop getting letters (never an error)
        for letter, oid in zip("ABCDEFGHIJ", ordered, strict=False):
            identities.append(("arxiv", f"{name} (author {letter})", cluster_of[oid]))
        by_label: dict[str, list[str]] = {}
        for oid in ordered:
            labs = lab_of_id.get(oid, set())
            if len(labs) == 1:
                label = _LAB_LABEL.get(next(iter(labs)))
                if label:
                    by_label.setdefault(label, []).append(oid)
        for label, oids in by_label.items():
            if len(oids) == 1:  # two same-lab namesakes would collide — skip (ambiguous)
                identities.append(("arxiv", f"{name} ({label})", cluster_of[oids[0]]))
    return names, identities


def load_registry(path: str = "config/registry.yaml") -> dict:
    """Load the LIVING reference/config (labs + bit_capital) — the companion to the
    frozen answer-key gold. Kept in a separate file so the pre-registered gold is
    never mixed with data that changes freely."""
    with open(path) as f:
        return yaml.safe_load(f)


def build_lab_institution_map(client: OpenAlexClient, labs: list[dict]) -> dict[str, str]:
    """institution_id -> lab_key, from resolve_institution per lab. Best-effort:
    fragmented labs (Google/DeepMind siblings) expose ids this misses, so moves
    through a sibling id go undetected — a documented ceiling of the free signal."""
    out: dict[str, str] = {}
    for lab in labs:
        key = lab["key"]
        inst = client.resolve_institution(LAB_SEARCH.get(key, key))
        if inst:
            out[inst.openalex_id] = key
    return out


def collect_affiliation_moves(
    client: OpenAlexClient,
    discovered: dict[str, list[DiscoveredAuthor]],
    focus_names: list[str],
    lab_of_institution: dict[str, str],
) -> list[moves.Move]:
    """Fetch affiliation histories for the focus people (by OpenAlex id) and detect
    moves. Bounded to `focus_names` (the top-N ranked) → bounded OpenAlex calls."""
    id_of: dict[str, tuple[str, str]] = {}
    for authors in discovered.values():
        for a in authors:
            # for a namesake this keeps the first id seen — unresolved here (moves are
            # leads, not scored; disambiguating the affiliation target is future work)
            id_of.setdefault(normalize_person(a.name), (a.name, a.openalex_id))
    out: list[moves.Move] = []
    seen: set[str] = set()
    for nm in focus_names:
        rec = id_of.get(normalize_person(nm))
        if not rec or rec[1] in seen:
            continue
        seen.add(rec[1])
        affs = client.author_affiliations(rec[1])
        out.extend(moves.detect_moves(rec[0], affs, lab_of_institution))
    return out


def fetch_rosters(client: OpenAlexClient, gold: dict) -> dict[str, list[str]]:
    """Author lists for the gold rosters (ground truth). Excluded from discovery
    so roster-recall stays non-circular."""
    out: dict[str, list[str]] = {}
    for r in gold.get("rosters", []):
        authors = client.work_authors_by_arxiv(r["arxiv"])
        if authors:
            out[r["arxiv"]] = authors
    return out
