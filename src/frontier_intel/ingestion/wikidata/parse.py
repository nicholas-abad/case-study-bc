"""[PURE] Wikidata employment (P108) -> DATED lab-to-lab move leads.

The marquee-tier moves source: Wikidata records employment with START (P580) and
END (P582) date qualifiers, so a lab->lab transition comes out with a real date —
unlike a news headline (approximate) or a conference snapshot (year-granular).
Only the marquee people have Wikidata entries, which is exactly the tier where a
dated, structured move is most valuable.

Employer QIDs are mapped to lab_keys by a curated table (verified live 2026-07-17);
an employer not in the table is ignored (so we never invent a move to an untracked
org). Pure JSON/string work — the HTTP fetch lives in client.py.
"""

from __future__ import annotations

from dataclasses import dataclass

# Wikidata employer QID -> lab_key (verified via wbsearchentities 2026-07-17).
# Conservative: only the specific AI-lab items, so a person whose P108 names the
# PARENT company (Meta Platforms, Google) is a recall gap, never a false move.
# 'qwen' maps Alibaba Group and so over-attributes (as the conference lane does);
# acceptable for a lead. xAI's item was unresolved at build time -> deferred.
EMPLOYER_TO_LAB: dict[str, str] = {
    "Q21708200": "openai",
    "Q116758847": "anthropic",
    "Q15733006": "google_deepmind",
    "Q112114913": "meta_fair",
    "Q119718658": "mistral",
    "Q131577453": "deepseek",
    "Q1359568": "qwen",
}


@dataclass(frozen=True)
class Employment:
    lab_key: str
    start: str | None  # "YYYY-MM" or None
    end: str | None


@dataclass(frozen=True)
class WikidataMove:
    from_lab: str
    to_lab: str
    date: str  # "YYYY-MM" — the destination start


def _time(qual: dict, pid: str) -> str | None:
    try:
        t = qual[pid][0]["datavalue"]["value"]["time"]  # "+2016-01-01T00:00:00Z"
        return t[1:8]  # -> "2016-01"
    except (KeyError, IndexError, TypeError):
        return None


def employments_from_entity(
    entity: dict, qid: str, employer_to_lab: dict[str, str] = EMPLOYER_TO_LAB
) -> list[Employment]:
    """Lab-mapped employment spans from a Wikidata entity's P108 claims. Employers
    not in employer_to_lab are dropped (never a move to an untracked org)."""
    # guard each level with `or {}`: a live API can return null-VALUED keys
    # (e.g. {"entities": {"Q1": null}}), where .get(k, default) returns the null,
    # not the default — so a plain chain would AttributeError on the next .get.
    ent = (entity or {}).get("entities") or {}
    claims = ((ent.get(qid) or {}).get("claims") or {}).get("P108") or []
    out: list[Employment] = []
    for c in claims:
        try:
            emp_qid = c["mainsnak"]["datavalue"]["value"]["id"]
        except (KeyError, TypeError):
            continue
        lab = employer_to_lab.get(emp_qid)
        if lab is None:
            continue
        q = c.get("qualifiers", {})
        out.append(Employment(lab_key=lab, start=_time(q, "P580"), end=_time(q, "P582")))
    return out


def detect_moves(employments: list[Employment]) -> list[WikidataMove]:
    """Dated lab->lab transitions from an employment history. Chronological by
    start date; a move is a later lab-employment beginning after an earlier one at
    a DIFFERENT lab. Only dated spans can be ordered (undated are skipped — no
    inventing sequence). Concurrent-dual guard: if the later start precedes the
    earlier end, it's overlapping affiliation, not a move."""
    dated = sorted((e for e in employments if e.start), key=lambda e: e.start or "")
    moves: list[WikidataMove] = []
    for prev, nxt in zip(dated, dated[1:], strict=False):
        if prev.lab_key == nxt.lab_key:
            continue
        if prev.end and nxt.start and nxt.start < prev.end:
            continue  # overlapping -> concurrent affiliations, not a transition
        moves.append(WikidataMove(from_lab=prev.lab_key, to_lab=nxt.lab_key, date=nxt.start))
    return moves
