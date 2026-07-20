"""[PURE] Anonymized, fame-stripped evidence dossiers for the panel.

Built ONLY from entity-linked sources (`report_authorships`) so the v1 name-
collision problem never enters. A dossier deliberately carries NO name, NO
follower/citation counts, NO score — the judge must weigh the *work*, blind to
fame. Titles come from config/landmark_reports.yaml (the landmark reports predate
the `papers` citation corpus, so their real titles are curated there by
scripts/build_landmark_titles.py — never fabricated). Reads the DB + that YAML;
imports no HTTP/LLM (stays in the replayable zone).

Honest note: real report titles ARE recognizable ("GPT-4 Technical Report"), so a
judge can import a lab-prestige prior. That is intended — contribution to
impactful work is exactly the evidence we want weighed. What we strip is the
*person's* direct fame (name, followers, score), not the significance of the work.
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import yaml

LANDMARKS = Path("config/landmark_reports.yaml")


@lru_cache(maxsize=1)
def _titles() -> dict[str, dict[str, str]]:
    """arxiv_id -> {title, year}. Cached; empty dict if the curated file is absent."""
    if not LANDMARKS.exists():
        return {}
    return yaml.safe_load(LANDMARKS.read_text()).get("reports", {})


@dataclass(frozen=True)
class Paper:
    title: str
    year: str
    is_lead: bool  # first author (position 0) on a non-alphabetical landmark report
    position: int  # 0-based author order
    n_authors: int  # author-list length (context for the position)
    alphabetical: bool  # list is surname-ordered -> position carries NO seniority


@dataclass(frozen=True)
class Dossier:
    """One researcher's evidence — anonymized. `entity_id` is for bookkeeping
    only; it is NEVER rendered into what a judge sees."""

    entity_id: int
    lab: str | None
    papers: tuple[Paper, ...]
    n_reports: int  # total landmark reports (lead or not)
    ships_code: bool

    @property
    def thin(self) -> bool:
        """Too little evidence to judge fairly (guard against empty dossiers)."""
        return len(self.papers) == 0


def _contribution(p: Paper) -> str:
    """Honest individual-contribution phrase from author position + list size.
    On an alphabetical list, position is surname order (no seniority) — so we
    suppress the number and say only that they were on the report."""
    if p.alphabetical:
        return f"listed author (one of {p.n_authors}, alphabetical order)"
    if p.is_lead:
        return f"lead / first author of {p.n_authors}"
    if p.n_authors and p.position <= max(4, p.n_authors * 0.1):
        return f"senior-listed ({p.position + 1} of {p.n_authors})"
    return f"contributor ({p.position + 1} of {p.n_authors})"


def build_dossier(conn: sqlite3.Connection, entity_id: int) -> Dossier:
    """Assemble a dossier from the clean, entity-linked report authorships."""
    titles = _titles()
    rows = conn.execute(
        """SELECT arxiv_id, position, n_authors, alphabetical
           FROM report_authorships WHERE entity_id = ?""",
        (entity_id,),
    ).fetchall()
    papers_list: list[Paper] = []
    for r in rows:
        meta = titles.get(r["arxiv_id"])
        if not meta:
            continue  # no curated title -> can't present it as evidence honestly
        papers_list.append(
            Paper(
                title=meta["title"],
                year=str(meta.get("year", "")),
                # lead only when position 0 AND the list isn't alphabetical (position void)
                is_lead=(r["position"] == 0 and not r["alphabetical"]),
                position=r["position"],
                n_authors=r["n_authors"],
                alphabetical=bool(r["alphabetical"]),
            )
        )
    # most-recent first, then leads ahead of non-leads within a year
    papers_list.sort(key=lambda p: (p.year, p.is_lead), reverse=True)
    lab_row = conn.execute(
        "SELECT lab_key FROM contributor_signals WHERE entity_id = ?", (entity_id,)
    ).fetchone()
    ships = conn.execute(
        "SELECT 1 FROM identities WHERE entity_id = ? AND namespace = 'github' LIMIT 1",
        (entity_id,),
    ).fetchone()
    return Dossier(
        entity_id=entity_id,
        lab=lab_row["lab_key"] if lab_row else None,
        papers=tuple(papers_list[:8]),  # cap — a few representative landmark papers
        n_reports=len(papers_list),
        ships_code=ships is not None,
    )


def render(d: Dossier, label: str) -> str:
    """The anonymized card a judge sees. No name, no fame, no score."""
    lines = [f"Researcher {label}"]
    if d.lab:
        lines.append(f"  Affiliation area: {d.lab}")
    lead = sum(1 for p in d.papers if p.is_lead)
    lines.append(
        f"  Landmark reports: {d.n_reports} ({lead} as lead/first author)"
        + ("  ·  ships open-source code" if d.ships_code else "")
    )
    if d.papers:
        lines.append("  Landmark reports authored:")
        for p in d.papers:
            lines.append(f"    - {p.title} ({p.year}) — {_contribution(p)}")
    return "\n".join(lines)
