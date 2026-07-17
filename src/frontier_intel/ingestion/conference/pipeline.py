"""Conference ingestion: venue-year JSON -> conference_talks / talk_speakers.

Why this lane punches above its weight (smoke-measured before building):
  * authors carry a STATED institution at a KNOWN date — an affiliation snapshot
    months fresher than OpenAlex, covering labs OpenAlex can't see (13 Anthropic +
    26 OpenAI author rows on ICML 2025 alone);
  * two venue-years per conference make TRANSITIONS structurally visible: the same
    person stating different lab-mapped institutions across years is a move lead —
    see affiliation_transitions();
  * session_type (oral/spotlight vs poster) is a free prominence signal;
  * it surfaces exactly the gold names other sources miss (Binyuan Hui, Daya Guo,
    Junyang Lin were found as ICML-2025 authors).

Entity linking is MATCH-DON'T-CREATE: conference authorship is academia-heavy, so
speakers link to an existing register entity by canonical name or stay entity_id
NULL — this lane never mints entities (unlike lab blogs, where a byline implies
lab membership). Idempotent: talks upsert by url; speaker rows replaced per talk.
"""

from __future__ import annotations

import logging
import sqlite3
from datetime import UTC, datetime

from frontier_intel.ingestion.base import IngestResult, check_yield_floor
from frontier_intel.ingestion.conference.client import ConferenceClient
from frontier_intel.ingestion.conference.parse import (
    Talk,
    compile_lab_patterns,
    lab_of_institution,
    shape_talks,
)
from frontier_intel.registry.leads import record_lead
from frontier_intel.registry.resolution import normalize_person

logger = logging.getLogger(__name__)

SOURCE = "conference"

# lab_key -> institution word (word-boundary matched; see compile_lab_patterns).
# 'alibaba' covers Qwen (its stated institution at conferences) but OVER-ATTRIBUTES:
# DAMO/Ant/Cloud researchers also state "Alibaba Group", so qwen-tagged rows carry
# conglomerate noise — acceptable for LEADS, refine with an allow/deny list if the
# lane graduates beyond leads. 'fair' would over-match ("fair comparison") so Meta
# relies on the word 'meta'; '\bxai\b' can rarely hit the explainable-AI acronym.
LAB_INSTITUTION_PATTERNS: dict[str, str] = {
    "anthropic": "anthropic",
    "openai": "openai",
    "google_deepmind": "deepmind",
    "meta_fair": "meta",
    "mistral": "mistral",
    "xai": "xai",
    "deepseek": "deepseek",
    "qwen": "alibaba",
}

# One JSON per venue-year. 2025 URLs verified live (2026-07-16); 2024 follows the
# same pattern — a 404 lands as a zero-yield error, never silence.
CONFERENCE_SOURCES: list[dict] = [
    {
        "conference": c,
        "year": y,
        "base_url": f"https://{c}.cc",
        "url": f"https://{c}.cc/static/virtual/data/{c}-{y}-orals-posters.json",
    }
    for c in ("neurips", "icml", "iclr")
    for y in (2024, 2025)
]


def _utcnow() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def _entity_id_for(conn: sqlite3.Connection, name: str) -> int | None:
    row = conn.execute(
        "SELECT id FROM entities WHERE kind='person' AND canonical_name=?",
        (normalize_person(name),),
    ).fetchone()
    return row["id"] if row else None


def _persist_talk(conn: sqlite3.Connection, talk: Talk, now: str) -> tuple[int, int]:
    existed = conn.execute("SELECT 1 FROM conference_talks WHERE url=?", (talk.url,)).fetchone()
    conn.execute(
        """INSERT INTO conference_talks
           (conference, year, title, session_type, decision, topic, url, paper_url,
            date, retrieved_at)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
           ON CONFLICT(url) DO UPDATE SET
             conference=excluded.conference, year=excluded.year,
             title=excluded.title, session_type=excluded.session_type,
             decision=excluded.decision, topic=excluded.topic,
             paper_url=excluded.paper_url,
             date=COALESCE(excluded.date, conference_talks.date),
             retrieved_at=excluded.retrieved_at""",
        (
            talk.conference,
            talk.year,
            talk.title,
            talk.session_type,
            talk.decision,
            talk.topic,
            talk.url,
            talk.paper_url,
            talk.date,
            now,
        ),
    )
    talk_id = conn.execute("SELECT id FROM conference_talks WHERE url=?", (talk.url,)).fetchone()[
        "id"
    ]
    if talk.speakers:
        conn.execute("DELETE FROM talk_speakers WHERE talk_id=?", (talk_id,))
        for sp in talk.speakers:
            conn.execute(
                """INSERT INTO talk_speakers
                   (talk_id, entity_id, name, affiliation, position)
                   VALUES (?, ?, ?, ?, ?)""",
                (talk_id, _entity_id_for(conn, sp.name), sp.name, sp.affiliation, sp.position),
            )
    return 1, (0 if existed else 1)


def ingest(
    conn: sqlite3.Connection,
    *,
    client: ConferenceClient | None = None,
    sources: list[dict] | None = None,
) -> IngestResult:
    """Ingest every configured venue-year. Zero-yield = error (yield floor)."""
    own_client = client is None
    client = client or ConferenceClient()
    sources = CONFERENCE_SOURCES if sources is None else sources
    compiled = compile_lab_patterns(LAB_INSTITUTION_PATTERNS)
    now = _utcnow()
    seen = new = errors = 0

    try:
        for cfg in sources:
            key = f"{cfg['conference']}-{cfg['year']}"
            try:
                payload = client.fetch_json(cfg["url"])
                if isinstance(payload, dict):
                    n_raw = len(payload.get("results", []))
                elif isinstance(payload, list):
                    n_raw = len(payload)
                else:
                    n_raw = 0
                talks = (
                    shape_talks(
                        payload,
                        conference=cfg["conference"],
                        year=cfg["year"],
                        base_url=cfg["base_url"],
                        compiled_patterns=compiled,
                    )
                    if payload is not None
                    else []
                )
                # floor on what the SOURCE returned (base.py contract), not the
                # post-filter count — a healthy payload with few lab-relevant
                # papers is not a broken source (review)
                per_source = IngestResult(
                    source=f"conference:{key}", items_seen=n_raw, items_new=0, errors=0
                )
                if not check_yield_floor(per_source, cfg.get("yield_floor", 1)):
                    errors += 1
                    continue
                for talk in talks:
                    s, n = _persist_talk(conn, talk, now)
                    seen += s
                    new += n
                logger.info("conference: %s — %d lab-relevant talks kept", key, len(talks))
            except Exception:  # one bad venue-year must not sink the rest
                logger.exception("conference: failed to ingest %s", key)
                errors += 1
        # affiliation transitions -> move_leads (source='conference', status
        # 'unverified'): the same person stating different lab-mapped institutions
        # across venue-years. Leads, not facts — verification flips status.
        leads = 0
        try:
            for t in affiliation_transitions(conn):
                record_lead(
                    conn,
                    source="conference",
                    person=t["person"],
                    to_org=t["to_lab"],
                    from_org=t["from_lab"],
                    evidence_quote=f"{t['from_stated']} -> {t['to_stated']}",
                    now=now,
                )
                leads += 1
        except Exception:  # a lead-recording failure must not lose the talk commit
            logger.exception("conference: affiliation-lead recording failed")
        conn.commit()
        logger.info("conference: %d affiliation-transition leads recorded", leads)
    finally:
        if own_client:
            client.close()
    logger.info("conference: %d talks seen, %d new, %d errors", seen, new, errors)
    return IngestResult(source=SOURCE, items_seen=seen, items_new=new, errors=errors)


def affiliation_transitions(conn: sqlite3.Connection) -> list[dict]:
    """The moves payoff: people whose STATED institution maps to DIFFERENT tracked
    labs across venue-years — a structural move lead with dates and zero LLM.
    (Same normalized name across conferences; the namesake caveat applies, so these
    are LEADS for the cited verification lane, not conclusions.)"""
    compiled = compile_lab_patterns(LAB_INSTITUTION_PATTERNS)
    rows = conn.execute(
        """SELECT ts.name, ts.affiliation, ct.conference, ct.year
           FROM talk_speakers ts JOIN conference_talks ct ON ct.id = ts.talk_id
           WHERE ts.affiliation IS NOT NULL"""
    ).fetchall()
    # Chronological ordering: (year, conference-calendar-position, lab). Sorting
    # must never be lab-alphabetical within a year — that inverts direction for
    # intra-year histories (review). iclr(Apr) < icml(Jul) < neurips(Dec).
    conf_order = {"iclr": 0, "icml": 1, "neurips": 2}
    # name -> {(year, conf_pos, lab_key, affiliation, conference)}
    seen: dict[str, set[tuple[int, int, str, str, str]]] = {}
    for r in rows:
        lab = lab_of_institution(r["affiliation"], compiled)
        if lab is None:
            continue
        seen.setdefault(normalize_person(r["name"]), set()).add(
            (r["year"], conf_order.get(r["conference"], 9), lab, r["affiliation"], r["conference"])
        )
    out: list[dict] = []
    for name, points in seen.items():
        labs = {p[2] for p in points}
        if len(labs) < 2:
            continue
        ordered = sorted(points)
        first, last = ordered[0], ordered[-1]
        # same lab at the ends, or no YEAR separation (two labs inside one year is
        # a concurrent dual affiliation until proven otherwise — the same
        # precision-first guard the free OpenAlex detector applies): not a lead.
        # Cost accepted: a genuine intra-year move is deferred to the cited lane.
        if first[2] == last[2] or last[0] <= first[0]:
            continue
        out.append(
            {
                "person": name,
                "from_lab": first[2],
                "from_stated": f"{first[3]} ({first[4]} {first[0]})",
                "to_lab": last[2],
                "to_stated": f"{last[3]} ({last[4]} {last[0]})",
            }
        )
    return sorted(out, key=lambda d: d["person"])
