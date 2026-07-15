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

from frontier_intel.ingestion.openalex.client import DiscoveredAuthor, OpenAlexClient
from frontier_intel.registry import accumulator

# Each lab's LANDMARK REPORTS (arXiv ids) — the "official research output"
# discovery channel. Fetching these author lists (a) recovers labs OpenAlex can't
# find by institution (Anthropic's papers ARE indexed even though its institution
# returns 0 authors), and (b) sidesteps OpenAlex institution-id fragmentation
# (we fetch specific papers, not institution queries). Curated = the labs' major
# reports (judgment); NONE overlap the gold rosters (kept non-circular).
LAB_REPORTS: dict[str, list[str]] = {
    "openai": ["2203.02155", "2212.04356"],  # InstructGPT, Whisper
    "anthropic": [
        "2212.08073",
        "2401.05566",
        "2209.11895",
    ],  # Constitutional AI, Sleeper Agents, induction heads
    "google_deepmind": ["2203.15556", "2204.14198", "2403.08295"],  # Chinchilla, Flamingo, Gemma
    "meta_fair": ["2307.09288", "2308.12950", "2302.13971"],  # Llama 2, Code Llama, Llama 1
    "xai": [],
    "mistral": ["2310.06825", "2401.04088"],  # Mistral 7B, Mixtral
    "deepseek": ["2401.02954", "2405.04434", "2402.03300"],  # DeepSeek LLM, V2, Math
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


def discover_reports(
    client: OpenAlexClient, lab_key: str, *, exclude_arxiv: set[str]
) -> list[tuple[str, str]]:
    """Author (name, report_arxiv_id) pairs from the lab's landmark reports.
    Recovers labs OpenAlex can't find by institution + is immune to institution-id
    fragmentation. Skips reports in exclude_arxiv (gold rosters) for non-circularity."""
    out: list[tuple[str, str]] = []
    for aid in LAB_REPORTS.get(lab_key, []):
        if aid in exclude_arxiv:
            continue
        for name in client.work_authors_by_arxiv(aid) or []:
            out.append((name, aid))
    return out


def persist_report_people(
    conn: sqlite3.Connection, lab_key: str, pairs: list[tuple[str, str]], now: str
) -> int:
    """Persist report-discovered people (name only; no OpenAlex author id) with provenance."""
    seen = set()
    for name, aid in pairs:
        if name in seen:
            continue
        seen.add(name)
        eid = accumulator.get_or_create_entity(
            conn, kind="person", name=name, origin="lab_report", now=now
        )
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
    conn.commit()
    return len(seen)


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


def fetch_rosters(client: OpenAlexClient, gold: dict) -> dict[str, list[str]]:
    """Author lists for the gold rosters (ground truth). Excluded from discovery
    so roster-recall stays non-circular."""
    out: dict[str, list[str]] = {}
    for r in gold.get("rosters", []):
        authors = client.work_authors_by_arxiv(r["arxiv"])
        if authors:
            out[r["arxiv"]] = authors
    return out
