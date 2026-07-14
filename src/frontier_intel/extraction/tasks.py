"""Extraction pipeline orchestration. NOT a pure zone (DB + disk + caller).

Ordering contract (review fix B2) — enforced by run_pipeline():

    canonical docs -> claims -> techniques -> SPLIT dense clusters
        -> (new clustering run) -> names -> materiality

Materiality is only ever scored against the post-split cluster run; the
dense component is split BEFORE anything investor-facing consumes cluster
identity.

Idempotency = money (review fixes M2/C2/C4): every task first looks for an
'ok' ledger row on its natural key (task, subject_id, prompt_version) and
REPLAYS the stored output_json instead of calling the API. Output-table
writes are INSERT OR IGNORE, so replay also self-heals a crash that landed
between the ledger ok-commit and the output commit — paid results are never
lost and never re-bought. Bumping a prompt version is the intentional-
respend switch, and it applies to the cluster split too.

Injection posture (review fix C5 — stated precisely): the ENFORCED boundary
is tickers — the LLM emits enum keys only; tickers come from a pure YAML
lookup. Free-text LLM fields (claim_text, cluster names/summaries,
rationales) are derived from untrusted paper text, are NOT verified by span
grounding (which checks span_text only), and must be treated as tainted by
any rendering layer. Titles fed to split/name prompts are likewise raw
author-controlled metadata.
"""

from __future__ import annotations

import hashlib
import json
import logging
import sqlite3
import unicodedata
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path

from pydantic import BaseModel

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
    "extract_claims": "v2",
    "classify_technique": "v1",
    "split_cluster": "v1",
    "name_cluster": "v2",
    "materiality_investment": "v2",
    "materiality_ai_team": "v2",
}

SPLIT_THRESHOLD = 10  # clusters larger than this get the LLM semantic split


def _now() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def load_prompt(task: str) -> str:
    return (PROMPT_DIR / f"{task}_{PROMPT_VERSIONS[task]}.txt").read_text()


def _doc(text: str) -> str:
    # A paper containing a literal closing tag must not escape the envelope.
    return "<document>\n" + text.replace("</document>", "<\\/document>") + "\n</document>"


def _replay_or_call(
    conn: sqlite3.Connection,
    caller: LLMCaller,
    *,
    task: str,
    subject_id: str,
    schema: type[BaseModel],
    system: str,
    user_text: str,
    max_tokens: int = 2048,
    est_output_tokens: int = 600,
) -> tuple[BaseModel | None, int, bool]:
    """(parsed, run_id, replayed). Replays a stored 'ok' output for the
    natural key instead of re-spending; calls the API otherwise."""
    row = conn.execute(
        "SELECT id, output_json FROM llm_runs WHERE task=? AND subject_id=?"
        " AND prompt_version=? AND status='ok' AND output_json IS NOT NULL LIMIT 1",
        (task, subject_id, PROMPT_VERSIONS[task]),
    ).fetchone()
    if row is not None:
        return schema.model_validate_json(row["output_json"]), row["id"], True
    parsed, run_id = caller.call(
        task=task,
        subject_id=subject_id,
        model=model_for(task),
        prompt_version=PROMPT_VERSIONS[task],
        system=system,
        user_text=user_text,
        schema=schema,
        max_tokens=max_tokens,
        est_output_tokens=est_output_tokens,
    )
    return parsed, run_id, False


# ------------------------------------------------------------- canonical docs
def build_canonical_docs(conn: sqlite3.Connection) -> dict[str, int]:
    """Decode cached e-prints -> sectioned canonical text on disk + DB row.

    No HTTP: reads the immutable blobs fetched by scripts/fetch_fired_eprints.
    Papers without a usable e-print degrade to abstract_only (review fix M3).
    The skip-check verifies the FILE exists, not just the DB row, so a wiped
    data/canonical/ re-materializes (canonical text is deterministic).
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
        out = CANONICAL_DIR / f"{pid.replace('/', '_')}.v{NORMALIZER_VERSION}.txt"
        existing = conn.execute(
            "SELECT 1 FROM canonical_docs WHERE paper_id=? AND normalizer_version=?",
            (pid, NORMALIZER_VERSION),
        ).fetchone()
        if existing and out.exists():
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
        # NFKC at build time: the grounding matcher is deliberately
        # map-preserving and does NOT normalize unicode (see grounding.py).
        text = unicodedata.normalize("NFKC", text)
        content_hash = hashlib.sha256(text.encode()).hexdigest()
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
    path = Path(row["payload_path"])
    if not path.exists():
        logger.warning("canonical doc missing on disk: %s (re-run build)", path)
        return None
    return path.read_text(), row["content_hash"]


# -------------------------------------------------------------------- claims
def extract_claims(conn: sqlite3.Connection, caller: LLMCaller) -> dict[str, int]:
    task = "extract_claims"
    system = load_prompt(task)
    stats = {
        "papers": 0,
        "replayed": 0,
        "no_doc": 0,
        "grounded": 0,
        "rejected": 0,
        "duplicate_dropped": 0,
        "failed": 0,
    }
    version = PROMPT_VERSIONS[task]
    for r in conn.execute("SELECT DISTINCT paper_id FROM bursts ORDER BY paper_id"):
        pid = r["paper_id"]
        doc = _canonical(conn, pid)
        if doc is None:
            stats["no_doc"] += 1
            continue
        text, doc_hash = doc
        parsed, run_id, replayed = _replay_or_call(
            conn,
            caller,
            task=task,
            subject_id=pid,
            schema=ClaimExtraction,
            system=system,
            user_text=_doc(text),
            max_tokens=2048,
            est_output_tokens=800,
        )
        if parsed is None:
            stats["failed"] += 1
            continue
        stats["replayed" if replayed else "papers"] += 1
        now = _now()
        for claim in parsed.claims:
            g = ground_span(claim.span_text, text)
            cur = conn.execute(
                """INSERT OR IGNORE INTO claims
                   (paper_id, run_id, prompt_version, claim_type, claim_text,
                    span_text, span_start, span_end, source_doc_hash, grounded,
                    reject_reason, observed_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    pid,
                    run_id,
                    version,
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
            if cur.rowcount == 0:
                # replays re-insert existing rows (expected); on a FRESH call
                # a zero rowcount means the UNIQUE key silently merged two
                # model outputs — count that, it skews the metrics (S6)
                if not replayed:
                    stats["duplicate_dropped"] += 1
            else:
                stats["grounded" if g.grounded else "rejected"] += 1
        conn.commit()
    return stats


def _sample_claims(
    conn: sqlite3.Connection, members: list[str], limit: int, with_type: bool = False
) -> list[str]:
    """Grounded claims spread ROUND-ROBIN across member papers (S5: ORDER BY
    id LIMIT n would source all evidence from alphabetically-first papers)."""
    version = PROMPT_VERSIONS["extract_claims"]
    by_paper: dict[str, list[sqlite3.Row]] = {}
    rows = conn.execute(
        f"""SELECT paper_id, claim_type, claim_text FROM claims
            WHERE grounded=1 AND prompt_version=?
              AND paper_id IN ({",".join("?" * len(members))})
            ORDER BY paper_id, id""",
        (version, *members),
    ).fetchall()
    for row in rows:
        by_paper.setdefault(row["paper_id"], []).append(row)
    out: list[str] = []
    depth = 0
    while len(out) < limit:
        found = False
        for pid in sorted(by_paper):
            claims = by_paper[pid]
            if depth < len(claims) and len(out) < limit:
                c = claims[depth]
                out.append(
                    f"- [{c['claim_type']}] {c['claim_text']}"
                    if with_type
                    else f"- {c['claim_text']}"
                )
                found = True
        if not found:
            break
        depth += 1
    return out


# ---------------------------------------------------------------- techniques
def classify_techniques(conn: sqlite3.Connection, caller: LLMCaller) -> dict[str, int]:
    task = "classify_technique"
    system = load_prompt(task)
    stats = {"classified": 0, "replayed": 0, "failed": 0}
    version = PROMPT_VERSIONS[task]
    for r in conn.execute(
        """SELECT DISTINCT b.paper_id, p.title, p.abstract FROM bursts b
           LEFT JOIN papers p ON p.arxiv_id = b.paper_id ORDER BY b.paper_id"""
    ):
        pid = r["paper_id"]
        claim_lines = "\n".join(_sample_claims(conn, [pid], 6, with_type=True))
        body = (
            f"TITLE: {r['title'] or pid}\n\nABSTRACT: {r['abstract'] or '(none)'}\n\n"
            f"EXTRACTED CLAIMS:\n{claim_lines or '(none)'}"
        )
        parsed, run_id, replayed = _replay_or_call(
            conn,
            caller,
            task=task,
            subject_id=pid,
            schema=TechniqueClassification,
            system=system,
            user_text=_doc(body),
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
            (pid, version, run_id, parsed.technique, parsed.confidence, parsed.rationale, _now()),
        )
        conn.commit()
        stats["replayed" if replayed else "classified"] += 1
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
        "SELECT technique FROM paper_techniques WHERE paper_id=? AND prompt_version=?",
        (paper_id, PROMPT_VERSIONS["classify_technique"]),
    ).fetchone()
    return row["technique"] if row else "unclassified"


def _title_of(conn: sqlite3.Connection, paper_id: str) -> str:
    row = conn.execute("SELECT title FROM papers WHERE arxiv_id=?", (paper_id,)).fetchone()
    return (row["title"] if row and row["title"] else paper_id).strip()


def split_dense_clusters(conn: sqlite3.Connection, caller: LLMCaller) -> str:
    """Split oversize clusters; write the POST-split set as a NEW clustering
    run (method='llm-split') and return its run_at.

    Contract (review fix C4): each oversize cluster's split is its own
    ledger-keyed call — replayed free on retry. The run marker (keyed on
    parent AND prompt_version) is written only when EVERY oversize cluster
    split validly; otherwise nothing is persisted and a RuntimeError names
    the failures — a re-run replays the successes and re-pays only the
    failures. A rejected (non-partition) output is a 'rejected' ledger row
    and is retried on the next run.
    """
    task = "split_cluster"
    system = load_prompt(task)
    version = PROMPT_VERSIONS[task]
    parent = _latest_parent_run(conn)
    if parent is None:
        raise RuntimeError("no clustering run to split — run `fi detect` first")
    existing = conn.execute(
        """SELECT run_at FROM cluster_runs WHERE method='llm-split' AND parent_run_at=?
           AND json_extract(detail, '$.prompt_version')=?""",
        (parent, version),
    ).fetchone()
    if existing:  # idempotency: this parent already split under this prompt
        return existing["run_at"]

    parent_clusters = _clusters(conn, parent)
    new_memberships: dict[str, list[str]] = {}
    failures: list[str] = []

    for key, members in parent_clusters.items():
        if len(members) <= SPLIT_THRESHOLD:
            new_memberships[key] = members
            continue
        lines = "\n".join(
            f"- id={m} | technique={_technique_of(conn, m)} | title={_title_of(conn, m)}"
            for m in members
        )
        parsed, run_id, _ = _replay_or_call(
            conn,
            caller,
            task=task,
            subject_id=f"{parent}/{key}",
            schema=ClusterSplit,
            system=system,
            user_text=_doc(lines),
            max_tokens=2048,
            est_output_tokens=700,
        )
        if parsed is None:
            failures.append(f"{key}: call failed")
            continue
        returned = [pid for g in parsed.groups for pid in g.member_ids]
        if sorted(returned) != sorted(members):
            conn.execute(
                "UPDATE llm_runs SET status='rejected', error_kind='invalid_partition',"
                " output_json=NULL WHERE id=?",
                (run_id,),
            )
            conn.commit()
            failures.append(f"{key}: invalid partition")
            continue
        for g in parsed.groups:
            new_memberships[min(g.member_ids)] = sorted(g.member_ids)

    if failures:
        raise RuntimeError(
            "cluster split incomplete — nothing persisted; re-run replays successes"
            f" free and retries: {'; '.join(failures)}"
        )

    new_run = _now()
    conn.execute(
        """INSERT OR IGNORE INTO cluster_runs (run_at, method, parent_run_at, detail)
           VALUES (?, 'llm-split', ?, ?)""",
        (
            new_run,
            parent,
            json.dumps({"split_threshold": SPLIT_THRESHOLD, "prompt_version": version}),
        ),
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
    stats = {"named": 0, "replayed": 0, "failed": 0}
    for key, members in _clusters(conn, run_at).items():
        lines = "\n".join(
            f"- {_title_of(conn, m)} [technique={_technique_of(conn, m)}]" for m in members
        )
        claim_lines = "\n".join(_sample_claims(conn, members, 10))
        body = f"PAPERS:\n{lines}\n\nSAMPLE CLAIMS:\n{claim_lines or '(none)'}"
        parsed, run_id, replayed = _replay_or_call(
            conn,
            caller,
            task=task,
            subject_id=f"{run_at}/{key}",
            schema=ClusterName,
            system=system,
            user_text=_doc(body),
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
        stats["replayed" if replayed else "named"] += 1
    return stats


def score_materiality(conn: sqlite3.Connection, caller: LLMCaller, run_at: str) -> dict[str, int]:
    """Per post-split cluster x persona. Consumes structured fields —
    grounded claim_text, technique labels, YAML value-chain data, and titles.
    NOTE (C5): claim_text and names are LLM-derived free text from untrusted
    papers; the enforced boundary is tickers (enum + pure lookup), and the
    rendering layer must treat these strings as tainted."""
    families = load_value_chain()
    stats = {"scored": 0, "replayed": 0, "failed": 0}
    personas = {
        "materiality_investment": InvestmentMateriality,
        "materiality_ai_team": AiTeamMateriality,
    }
    name_version = PROMPT_VERSIONS["name_cluster"]
    for key, members in _clusters(conn, run_at).items():
        name_row = conn.execute(
            "SELECT name, summary FROM cluster_names"
            " WHERE run_at=? AND cluster_key=? AND prompt_version=?",
            (run_at, key, name_version),
        ).fetchone()
        techniques = Counter(_technique_of(conn, m) for m in members)
        dominant = techniques.most_common(1)[0][0]
        fam = families.get(dominant)
        claim_lines = "\n".join(_sample_claims(conn, members, 12, with_type=True))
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
            parsed, run_id, replayed = _replay_or_call(
                conn,
                caller,
                task=task,
                subject_id=f"{run_at}/{key}",
                schema=schema,
                system=load_prompt(task),
                user_text=_doc(body),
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
            stats["replayed" if replayed else "scored"] += 1
    return stats


# ------------------------------------------------------------------ pipeline
def run_pipeline(conn: sqlite3.Connection, caller: LLMCaller) -> dict:
    """The full ordered pipeline (B2). Idempotent end to end: re-runs replay
    stored outputs and never re-spend on completed work."""
    out: dict = {}
    out["canonical"] = build_canonical_docs(conn)
    out["claims"] = extract_claims(conn, caller)
    out["techniques"] = classify_techniques(conn, caller)
    split_run = split_dense_clusters(conn, caller)
    out["split_run"] = split_run
    out["names"] = name_clusters(conn, caller, split_run)
    out["materiality"] = score_materiality(conn, caller, split_run)
    return out
