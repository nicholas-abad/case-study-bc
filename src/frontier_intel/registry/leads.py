"""Move-lead staging: the one writer every lane calls, and the reader the
verification lane + persona report consume.

A lead is an UNVERIFIED claim ("person -> org", from conference transitions,
podcast quotes, news, the agent). It is NOT a fact: only status='confirmed'
leads (flipped by the cited verification lane or a human) may feed merge_moves.
Dedup is by (source, person, to_org) — the same move surfacing across episodes/
years strengthens one lead rather than spawning duplicates — and a conflicting
upsert NEVER resets a status a verifier already set. Impure (DB); the SQL is
parameterized and the only interpolation is the fixed status literal in set_status.
"""

from __future__ import annotations

import sqlite3

from frontier_intel.registry.moves import Move
from frontier_intel.registry.resolution import normalize_person

_STATUSES = ("unverified", "confirmed", "rejected")


def _entity_id_for(conn: sqlite3.Connection, person: str) -> int | None:
    row = conn.execute(
        "SELECT id FROM entities WHERE kind='person' AND canonical_name=?",
        (normalize_person(person),),
    ).fetchone()
    return row["id"] if row else None


def record_lead(
    conn: sqlite3.Connection,
    *,
    source: str,
    person: str,
    to_org: str,
    now: str,
    from_org: str | None = None,
    when_hint: str | None = None,
    evidence_quote: str | None = None,
    evidence_url: str | None = None,
) -> int:
    """Upsert one lead, returning its row id. person is normalized and matched
    (not minted) to the
    register. On conflict: refresh evidence + last_seen, but PRESERVE status and
    first_seen — a re-run must never un-confirm a verified lead.

    Dedup key is (source, person, to_org) — from_org is NOT in it, so two claims
    that disagree on origin ("X from Meta -> OpenAI" vs "X from Google -> OpenAI")
    collapse to one row. from_org refreshes with the evidence (COALESCE(new, old):
    the LATEST non-null wins, like evidence_quote/url), so the disagreement is not
    surfaced — accepted for a staging table (the verifier reads the evidence
    quote/url); revisit if origin-conflict becomes a signal we want."""
    person_n = normalize_person(person)
    conn.execute(
        """INSERT INTO move_leads
             (source, person, entity_id, from_org, to_org, when_hint,
              evidence_quote, evidence_url, status, first_seen, last_seen)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'unverified', ?, ?)
           ON CONFLICT(source, person, to_org) DO UPDATE SET
             entity_id=COALESCE(excluded.entity_id, move_leads.entity_id),
             from_org=COALESCE(excluded.from_org, move_leads.from_org),
             when_hint=COALESCE(excluded.when_hint, move_leads.when_hint),
             evidence_quote=COALESCE(excluded.evidence_quote, move_leads.evidence_quote),
             evidence_url=COALESCE(excluded.evidence_url, move_leads.evidence_url),
             last_seen=excluded.last_seen""",
        (
            source,
            person_n,
            _entity_id_for(conn, person_n),
            from_org,
            to_org,
            when_hint,
            evidence_quote,
            evidence_url,
            now,
            now,
        ),
    )
    return conn.execute(
        "SELECT id FROM move_leads WHERE source=? AND person=? AND to_org=?",
        (source, person_n, to_org),
    ).fetchone()["id"]


def load_leads(conn: sqlite3.Connection, *, status: str | None = None) -> list[dict]:
    """Leads, newest-first. Filter by status (the verification queue = unverified)."""
    where = "WHERE status=?" if status else ""
    args: tuple = (status,) if status else ()
    rows = conn.execute(
        f"""SELECT id, source, person, entity_id, from_org, to_org, when_hint,
                   evidence_quote, evidence_url, status, first_seen, last_seen
            FROM move_leads {where} ORDER BY last_seen DESC, id DESC""",
        args,
    ).fetchall()
    return [dict(r) for r in rows]


def set_status(
    conn: sqlite3.Connection,
    lead_id: int,
    status: str,
    *,
    evidence_url: str | None = None,
    when_hint: str | None = None,
) -> None:
    """The verification action: unverified -> confirmed | rejected. Only a
    confirmed lead may later feed merge_moves. The verifier may attach the
    deciding evidence (URL + date) alongside the verdict. NB: on a REJECTED
    lead the attached URL is the CONTRADICTING source (evidence-against) —
    the column holds whichever evidence DECIDED the status."""
    if status not in _STATUSES:
        raise ValueError(f"status must be one of {_STATUSES}, got {status!r}")
    conn.execute(
        """UPDATE move_leads SET status=?,
             evidence_url=COALESCE(?, evidence_url),
             when_hint=COALESCE(?, when_hint)
           WHERE id=?""",
        (status, evidence_url, when_hint, lead_id),
    )


def confirmed_moves(conn: sqlite3.Connection) -> list[Move]:
    """The bridge to the eval: CONFIRMED leads as registry Moves, ready for
    merge_moves alongside the free OpenAlex detections. Only confirmed leads
    ever cross this line — the whole point of the staging table."""
    return [
        Move(
            person=r["person"],
            to=r["to_org"],
            detected_at=(r["when_hint"] or r["first_seen"] or "")[:10],
        )
        for r in load_leads(conn, status="confirmed")
    ]
