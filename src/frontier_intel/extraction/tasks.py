"""Extraction pipeline orchestration. NOT a pure zone (DB + disk + caller).

Ordering contract (review fix B2) — enforced by run_pipeline():

    canonical docs -> claims -> techniques -> SPLIT dense clusters
        -> (new clustering run) -> names -> materiality

Materiality is only ever scored against the post-split cluster run; the
32-paper dense component is split BEFORE anything investor-facing consumes
cluster identity.

Idempotency = money (review fix M2): every task checks for an existing 'ok'
run on its natural key (task, subject_id, prompt_version) and skips. Bumping
a prompt version is the intentional-respend switch.
"""

from __future__ import annotations

import hashlib
import json
import logging
import sqlite3
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path

from frontier_intel.extraction.grounding import ground_span
from frontier_intel.extraction.normalize import NORMALIZER_VERSION
from frontier_intel.extraction.schemas import (
    AiTeamMateriality,
    ClaimExtraction,
    ClusterName,
    ClusterSplit,
    InvestmentMateriality,
    TechniqueClassification,
)
from frontier_intel.extraction.sections import extract_sections
from frontier_intel.extraction.value_chain import load_value_chain
from frontier_intel.llm.client import LLMCaller
from frontier_intel.llm.router import model_for

logger = logging.getLogger(__name__)

PROMPT_DIR = Path("prompts")
CANONICAL_DIR = Path("data/canonical")
EPRINT_DIR = Path("data/raw/arxiv")

PROMPT_VERSIONS = {
    "extract_claims": "v1",
    "classify_technique": "v1",
    "split_cluster": "v1",
    "name_cluster": "v1",
    "materiality_investment": "v1",
    "materiality_ai_team": "v1",
}

SPLIT_THRESHOLD = 10  # clusters larger than this get the LLM semantic split


def _now() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def load_prompt(task: str) -> str:
    return (PROMPT_DIR / f"{task}_{PROMPT_VERSIONS[task]}.txt").read_text()


def _done(conn: sqlite3.Connection, task: str, subject_id: str) -> bool:
    row = conn.execute(
        "SELECT 1 FROM llm_runs WHERE task=? AND subject_id=? AND prompt_version=?"
        " AND status='ok' LIMIT 1",
        (task, subject_id, PROMPT_VERSIONS[task]),
    ).fetchone()
    return row is not None


def _doc(text: str) -> str:
    return f"<document>\n{text}\n</document>"


# ------------------------------------------------------------- canonical docs
def build_canonical_docs(conn: sqlite3.Connection) -> dict[str, int]:
    """Decode cached e-prints -> sectioned canonical text on disk + DB row.

    No HTTP: reads the immutable blobs fetched by scripts/fetch_fired_eprints.
    Papers without a usable e-print degrade to abstract_only (review fix M3).
    """
    from frontier_intel.ingestion.arxiv.client import decode_eprint

    CANONICAL_DIR.mkdir(parents=True, exist_ok=True)
    stats = {"full": 0, "abstract_only": 0, "skipped_existing": 0, "no_text": 0}
    fired = conn.execute(
        """SELECT DISTINCT b.paper_id, p.abstract FROM bursts b
           LEFT JOIN papers p ON p.arxiv_id = b.paper_id"""
    ).fetchall()
    for r in fired:
        pid, db_abstract = r["paper_id"], r["abstract"] or ""
        if conn.execute(
            "SELECT 1 FROM canonical_docs WHERE paper_id=? AND normalizer_version=?",
            (pid, NORMALIZER_VERSION),
        ).fetchone():
            stats["skipped_existing"] += 1
            continue
        blob_path = EPRINT_DIR / f"{pid.replace('/', '_')}.eprint"
        sectioned = None
        if blob_path.exists():
            try:
                _, files = decode_eprint(blob_path.read_bytes())
                sectioned = extract_sections(files.tex)
            except Exception as exc:  # tar/decode failures degrade, never abort
                logger.warning("decode failed %s: %s", pid, exc)
        if sectioned is not None and sectioned.has_body:
            text = sectioned.canonical_text(db_abstract)
            scope = "full"
        elif db_abstract:
            text = "ABSTRACT: " + db_abstract
            scope = "abstract_only"
        else:
            stats["no_text"] += 1
            continue
        content_hash = hashlib.sha256(text.encode()).hexdigest()
        out = CANONICAL_DIR / f"{pid.replace('/', '_')}.v{NORMALIZER_VERSION}.txt"
        out.write_text(text)
        conn.execute(
            """INSERT OR IGNORE INTO canonical_docs
               (paper_id, normalizer_version, input_scope, content_hash, payload_path,
                created_at)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (pid, NORMALIZER_VERSION, scope, content_hash, str(out), _now()),
        )
        stats[scope] += 1
    conn.commit()
    return stats


def _canonical(conn: sqlite3.Connection, paper_id: str) -> tuple[str, str] | None:
    row = conn.execute(
        "SELECT payload_path, content_hash FROM canonical_docs"
        " WHERE paper_id=? AND normalizer_version=?",
        (paper_id, NORMALIZER_VERSION),
    ).fetchone()
    if row is None:
        return None
    return Path(row["payload_path"]).read_text(), row["content_hash"]


# -------------------------------------------------------------------- claims
def extract_claims(conn: sqlite3.Connection, caller: LLMCaller) -> dict[str, int]:
    task = "extract_claims"
    system = load_prompt(task)
    stats = {"papers": 0, "skipped": 0, "grounded": 0, "rejected": 0, "failed": 0}
    for r in conn.execute("SELECT DISTINCT paper_id FROM bursts ORDER BY paper_id"):
        pid = r["paper_id"]
        if _done(conn, task, pid):
            stats["skipped"] += 1
            continue
        doc = _canonical(conn, pid)
        if doc is None:
            continue
        text, doc_hash = doc
        parsed, run_id = caller.call(
            task=task,
            subject_id=pid,
            model=model_for(task),
            prompt_version=PROMPT_VERSIONS[task],
            system=system,
            user_text=_doc(text),
            schema=ClaimExtraction,
            max_tokens=2048,
            est_output_tokens=800,
        )
        if parsed is None:
            stats["failed"] += 1
            continue
        stats["papers"] += 1
        now = _now()
        for claim in parsed.claims:
            g = ground_span(claim.span_text, text)
            conn.execute(
                """INSERT OR IGNORE INTO claims
                   (paper_id, run_id, prompt_version, claim_type, claim_text,
                    span_text, span_start, span_end, source_doc_hash, grounded,
                    reject_reason, observed_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    pid,
                    run_id,
                    PROMPT_VERSIONS[task],
                    claim.claim_type,
                    claim.claim_text,
                    claim.span_text,
                    g.span_start,
                    g.span_end,
                    doc_hash,
                    int(g.grounded),
                    g.reject_reason,
                    now,
                ),
            )
            stats["grounded" if g.grounded else "rejected"] += 1
        conn.commit()
    return stats


# ---------------------------------------------------------------- techniques
def classify_techniques(conn: sqlite3.Connection, caller: LLMCaller) -> dict[str, int]:
    task = "classify_technique"
    system = load_prompt(task)
    stats = {"classified": 0, "skipped": 0, "failed": 0}
    for r in conn.execute(
        """SELECT DISTINCT b.paper_id, p.title, p.abstract FROM bursts b
           LEFT JOIN papers p ON p.arxiv_id = b.paper_id ORDER BY b.paper_id"""
    ):
        pid = r["paper_id"]
        if _done(conn, task, pid):
            stats["skipped"] += 1
            continue
        claims = conn.execute(
            "SELECT claim_type, claim_text FROM claims WHERE paper_id=? AND grounded=1"
            " ORDER BY id LIMIT 6",
            (pid,),
        ).fetchall()
        claim_lines = "\n".join(f"- [{c['claim_type']}] {c['claim_text']}" for c in claims)
        body = (
            f"TITLE: {r['title'] or pid}\n\nABSTRACT: {r['abstract'] or '(none)'}\n\n"
            f"EXTRACTED CLAIMS:\n{claim_lines or '(none)'}"
        )
        parsed, run_id = caller.call(
            task=task,
            subject_id=pid,
            model=model_for(task),
            prompt_version=PROMPT_VERSIONS[task],
            system=system,
            user_text=_doc(body),
            schema=TechniqueClassification,
            max_tokens=512,
            est_output_tokens=150,
        )
        if parsed is None:
            stats["failed"] += 1
            continue
        conn.execute(
            """INSERT OR IGNORE INTO paper_techniques
               (paper_id, prompt_version, run_id, technique, confidence, rationale,
                observed_at)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (
                pid,
                PROMPT_VERSIONS[task],
                run_id,
                parsed.technique,
                parsed.confidence,
                parsed.rationale,
                _now(),
            ),
        )
        conn.commit()
        stats["classified"] += 1
    return stats


# ------------------------------------------------------------------ clusters
def _latest_parent_run(conn: sqlite3.Connection) -> str | None:
    """Latest CO-CITATION run (never an llm-split run — splits don't re-split)."""
    row = conn.execute(
        """SELECT MAX(run_at) AS m FROM burst_clusters
           WHERE run_at NOT IN (SELECT run_at FROM cluster_runs WHERE method='llm-split')"""
    ).fetchone()
    return row["m"]


def _clusters(conn: sqlite3.Connection, run_at: str) -> dict[str, list[str]]:
    out: dict[str, list[str]] = {}
    for r in conn.execute(
        "SELECT cluster_key, paper_id FROM burst_clusters WHERE run_at=? ORDER BY paper_id",
        (run_at,),
    ):
        out.setdefault(r["cluster_key"], []).append(r["paper_id"])
    return out


def _technique_of(conn: sqlite3.Connection, paper_id: str) -> str:
    row = conn.execute(
        "SELECT technique FROM paper_techniques WHERE paper_id=?", (paper_id,)
    ).fetchone()
    return row["technique"] if row else "unclassified"


def _title_of(conn: sqlite3.Connection, paper_id: str) -> str:
    row = conn.execute("SELECT title FROM papers WHERE arxiv_id=?", (paper_id,)).fetchone()
    return (row["title"] if row and row["title"] else paper_id).strip()


def split_dense_clusters(conn: sqlite3.Connection, caller: LLMCaller) -> str:
    """Split oversize clusters; write the POST-split set as a NEW clustering
    run (method='llm-split') and return its run_at. Small clusters are copied
    through unchanged, so the new run is a complete cluster set."""
    task = "split_cluster"
    system = load_prompt(task)
    parent = _latest_parent_run(conn)
    if parent is None:
        raise RuntimeError("no clustering run to split — run `fi detect` first")
    existing = conn.execute(
        "SELECT run_at FROM cluster_runs WHERE method='llm-split' AND parent_run_at=?",
        (parent,),
    ).fetchone()
    if existing:  # idempotency: a split of this parent already exists
        return existing["run_at"]
    parent_clusters = _clusters(conn, parent)
    new_run = _now()
    new_memberships: dict[str, list[str]] = {}

    for key, members in parent_clusters.items():
        if len(members) <= SPLIT_THRESHOLD:
            new_memberships[key] = members
            continue
        lines = "\n".join(
            f"- id={m} | technique={_technique_of(conn, m)} | title={_title_of(conn, m)}"
            for m in members
        )
        parsed, run_id = caller.call(
            task=task,
            subject_id=f"{parent}/{key}",
            model=model_for(task),
            prompt_version=PROMPT_VERSIONS[task],
            system=system,
            user_text=_doc(lines),
            schema=ClusterSplit,
            max_tokens=2048,
            est_output_tokens=700,
        )
        valid = False
        if parsed is not None:
            returned = [pid for g in parsed.groups for pid in g.member_ids]
            valid = sorted(returned) == sorted(members)
            if not valid:
                conn.execute(
                    "UPDATE llm_runs SET status='rejected', error_kind='invalid_partition'"
                    " WHERE id=?",
                    (run_id,),
                )
                conn.commit()
                logger.error("split of %s rejected: not a partition of the input", key)
        if parsed is not None and valid:
            for g in parsed.groups:
                gkey = min(g.member_ids)
                new_memberships[gkey] = sorted(g.member_ids)
        else:
            new_memberships[key] = members  # degrade: carry the blob, flagged below

    conn.execute(
        """INSERT OR IGNORE INTO cluster_runs (run_at, method, parent_run_at, detail)
           VALUES (?, 'llm-split', ?, ?)""",
        (new_run, parent, json.dumps({"split_threshold": SPLIT_THRESHOLD})),
    )
    for key, members in new_memberships.items():
        for pid in members:
            conn.execute(
                """INSERT OR IGNORE INTO burst_clusters (run_at, cluster_key, paper_id, label)
                   VALUES (?, ?, ?, NULL)""",
                (new_run, key, pid),
            )
    conn.commit()
    return new_run


def name_clusters(conn: sqlite3.Connection, caller: LLMCaller, run_at: str) -> dict[str, int]:
    task = "name_cluster"
    system = load_prompt(task)
    stats = {"named": 0, "skipped": 0, "failed": 0}
    for key, members in _clusters(conn, run_at).items():
        subject = f"{run_at}/{key}"
        if _done(conn, task, subject):
            stats["skipped"] += 1
            continue
        claims = conn.execute(
            f"""SELECT claim_text FROM claims
                WHERE grounded=1 AND paper_id IN ({",".join("?" * len(members))})
                ORDER BY id LIMIT 10""",
            members,
        ).fetchall()
        lines = "\n".join(
            f"- {_title_of(conn, m)} [technique={_technique_of(conn, m)}]" for m in members
        )
        claim_lines = "\n".join(f"- {c['claim_text']}" for c in claims)
        body = f"PAPERS:\n{lines}\n\nSAMPLE CLAIMS:\n{claim_lines or '(none)'}"
        parsed, run_id = caller.call(
            task=task,
            subject_id=subject,
            model=model_for(task),
            prompt_version=PROMPT_VERSIONS[task],
            system=system,
            user_text=_doc(body),
            schema=ClusterName,
            max_tokens=512,
            est_output_tokens=120,
        )
        if parsed is None:
            stats["failed"] += 1
            continue
        conn.execute(
            """INSERT OR IGNORE INTO cluster_names
               (run_at, cluster_key, prompt_version, run_id, name, summary, observed_at)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (run_at, key, PROMPT_VERSIONS[task], run_id, parsed.name, parsed.summary, _now()),
        )
        conn.commit()
        stats["named"] += 1
    return stats


def score_materiality(conn: sqlite3.Connection, caller: LLMCaller, run_at: str) -> dict[str, int]:
    """Per post-split cluster x persona. Consumes ONLY structured fields —
    raw paper text never reaches this stage (injection containment M6)."""
    families = load_value_chain()
    stats = {"scored": 0, "skipped": 0, "failed": 0}
    personas = {
        "materiality_investment": InvestmentMateriality,
        "materiality_ai_team": AiTeamMateriality,
    }
    for key, members in _clusters(conn, run_at).items():
        name_row = conn.execute(
            "SELECT name, summary FROM cluster_names WHERE run_at=? AND cluster_key=?",
            (run_at, key),
        ).fetchone()
        techniques = Counter(_technique_of(conn, m) for m in members)
        dominant = techniques.most_common(1)[0][0]
        fam = families.get(dominant)
        claims = conn.execute(
            f"""SELECT claim_type, claim_text FROM claims
                WHERE grounded=1 AND paper_id IN ({",".join("?" * len(members))})
                ORDER BY id LIMIT 12""",
            members,
        ).fetchall()
        claim_lines = "\n".join(f"- [{c['claim_type']}] {c['claim_text']}" for c in claims)
        fam_block = (
            f"VALUE CHAIN: accrues={fam.value_accrues} direction={fam.direction}\n"
            f"FAMILY THESIS: {fam.thesis}"
            if fam
            else "VALUE CHAIN: unmapped (technique=other/unclassified)"
        )
        body = (
            f"MOVEMENT: {name_row['name'] if name_row else key}\n"
            f"SUMMARY: {name_row['summary'] if name_row else '(unnamed)'}\n"
            f"PAPERS: {len(members)} | DOMINANT TECHNIQUE: {dominant}\n{fam_block}\n\n"
            f"GROUNDED CLAIMS:\n{claim_lines or '(none)'}"
        )
        for task, schema in personas.items():
            subject = f"{run_at}/{key}"
            if _done(conn, task, subject):
                stats["skipped"] += 1
                continue
            parsed, run_id = caller.call(
                task=task,
                subject_id=subject,
                model=model_for(task),
                prompt_version=PROMPT_VERSIONS[task],
                system=load_prompt(task),
                user_text=_doc(body),
                schema=schema,
                max_tokens=512,
                est_output_tokens=150,
            )
            if parsed is None:
                stats["failed"] += 1
                continue
            persona = "investment" if task == "materiality_investment" else "ai_team"
            conn.execute(
                """INSERT OR IGNORE INTO cluster_materiality
                   (run_at, cluster_key, persona, prompt_version, run_id, score, verdict,
                    rationale, observed_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    run_at,
                    key,
                    persona,
                    PROMPT_VERSIONS[task],
                    run_id,
                    parsed.score,
                    parsed.verdict,
                    parsed.rationale,
                    _now(),
                ),
            )
            conn.commit()
            stats["scored"] += 1
    return stats


# ------------------------------------------------------------------ pipeline
def run_pipeline(conn: sqlite3.Connection, caller: LLMCaller) -> dict:
    """The full ordered pipeline (B2). Idempotent end to end."""
    out: dict = {}
    out["canonical"] = build_canonical_docs(conn)
    out["claims"] = extract_claims(conn, caller)
    out["techniques"] = classify_techniques(conn, caller)
    split_run = split_dense_clusters(conn, caller)
    out["split_run"] = split_run
    out["names"] = name_clusters(conn, caller, split_run)
    out["materiality"] = score_materiality(conn, caller, split_run)
    return out
