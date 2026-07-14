"""Read-only tools for the dossier agent (impure: reads the DB).

Each tool is a (LiteLLM/OpenAI-shape spec, handler) pair. Handlers take a
ToolContext and keyword args parsed from the model's tool call, and return a
JSON string. All are READ-ONLY over the existing tables; nothing here writes,
and nothing calls the network — which is exactly why a web_search tool would
slot in as one more Tool with an http client on the context (the interface is
already shaped for it).

Version pinning matches the delivery layer (single source of truth): v2
materiality/names/claims, v1 techniques.
"""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Callable
from dataclasses import dataclass

from pydantic import BaseModel

from frontier_intel.delivery.build import (
    CLAIMS_VERSION,
    MATERIALITY_VERSION,
    TECHNIQUES_VERSION,
)
from frontier_intel.delivery.render import PERSONAS
from frontier_intel.extraction.value_chain import Family
from frontier_intel.llm.sanitize import sanitize_schema


@dataclass
class ToolContext:
    conn: sqlite3.Connection
    run_at: str
    target_cluster_key: str
    families: dict[str, Family]


Handler = Callable[..., str]


@dataclass(frozen=True)
class Tool:
    name: str
    description: str
    parameters: dict  # JSON schema for the tool input
    handler: Handler

    def spec(self) -> dict:
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": self.parameters,
            },
        }


def _obj(props: dict, required: list[str]) -> dict:
    return {"type": "object", "properties": props, "required": required}


# --- handlers --------------------------------------------------------------


def _movement_papers(ctx: ToolContext, cluster_key: str) -> list[dict]:
    rows = ctx.conn.execute(
        """SELECT bc.paper_id, p.title
           FROM burst_clusters bc LEFT JOIN papers p ON p.arxiv_id = bc.paper_id
           WHERE bc.run_at = ? AND bc.cluster_key = ? ORDER BY bc.paper_id""",
        (ctx.run_at, cluster_key),
    ).fetchall()
    return [{"paper_id": r[0], "title": r[1] or ""} for r in rows]


def get_movement(ctx: ToolContext, cluster_key: str | None = None) -> str:
    key = cluster_key or ctx.target_cluster_key
    name_row = ctx.conn.execute(
        "SELECT name, summary FROM cluster_names"
        " WHERE run_at=? AND cluster_key=? AND prompt_version=?",
        (ctx.run_at, key, MATERIALITY_VERSION),
    ).fetchone()
    if name_row is None:
        return json.dumps({"error": f"no movement '{key}' in run {ctx.run_at}"})
    takes = {
        r[0]: {"score": r[1], "verdict": r[2], "rationale": r[3]}
        for r in ctx.conn.execute(
            """SELECT persona, score, verdict, rationale FROM cluster_materiality
               WHERE run_at=? AND cluster_key=? AND prompt_version=?""",
            (ctx.run_at, key, MATERIALITY_VERSION),
        ).fetchall()
        if r[0] in PERSONAS
    }
    papers = _movement_papers(ctx, key)
    techniques = (
        sorted(
            {
                r[0]
                for r in ctx.conn.execute(
                    f"""SELECT technique FROM paper_techniques
                    WHERE prompt_version=? AND paper_id IN
                    ({",".join("?" * len(papers))})""",
                    (TECHNIQUES_VERSION, *[p["paper_id"] for p in papers]),
                ).fetchall()
            }
        )
        if papers
        else []
    )
    return json.dumps(
        {
            "cluster_key": key,
            "name": name_row[0],
            "summary": name_row[1],
            "materiality": takes,
            "papers": papers,
            "technique_families": techniques,
        }
    )


def get_grounded_claims(ctx: ToolContext, paper_id: str) -> str:
    rows = ctx.conn.execute(
        """SELECT id, claim_type, claim_text, span_text FROM claims
           WHERE paper_id=? AND prompt_version=? AND grounded=1 ORDER BY id""",
        (paper_id, CLAIMS_VERSION),
    ).fetchall()
    claims = [
        {"claim_id": r[0], "claim_type": r[1], "claim_text": r[2], "span_text": r[3]} for r in rows
    ]
    return json.dumps({"paper_id": paper_id, "claims": claims})


def get_paper_abstract(ctx: ToolContext, paper_id: str) -> str:
    row = ctx.conn.execute(
        "SELECT title, abstract, primary_category, published_at FROM papers WHERE arxiv_id=?",
        (paper_id,),
    ).fetchone()
    if row is None:
        return json.dumps({"error": f"no paper {paper_id}"})
    return json.dumps(
        {
            "paper_id": paper_id,
            "title": row[0],
            "abstract": row[1] or "",
            "primary_category": row[2],
            "published_at": row[3],
        }
    )


def list_movements(ctx: ToolContext) -> str:
    """Every named movement in the run (name + top scores) so the agent can
    situate this one competitively without dumping full detail."""
    rows = ctx.conn.execute(
        """SELECT cn.cluster_key, cn.name,
                  MAX(CASE WHEN cm.persona='investment' THEN cm.score END) inv,
                  MAX(CASE WHEN cm.persona='ai_team' THEN cm.score END) ai
           FROM cluster_names cn
           LEFT JOIN cluster_materiality cm
             ON cm.run_at=cn.run_at AND cm.cluster_key=cn.cluster_key
                AND cm.prompt_version=cn.prompt_version
           WHERE cn.run_at=? AND cn.prompt_version=?
           GROUP BY cn.cluster_key, cn.name ORDER BY inv DESC""",
        (ctx.run_at, MATERIALITY_VERSION),
    ).fetchall()
    movements = [
        {
            "cluster_key": r[0],
            "name": r[1],
            "investment_score": r[2],
            "ai_team_score": r[3],
            "is_target": r[0] == ctx.target_cluster_key,
        }
        for r in rows
    ]
    return json.dumps({"movements": movements})


def get_value_chain_reading(ctx: ToolContext, technique_key: str) -> str:
    fam = ctx.families.get(technique_key)
    if fam is None:
        return json.dumps(
            {"error": f"unknown technique '{technique_key}'", "known": sorted(ctx.families)}
        )
    return json.dumps(
        {
            "technique_key": fam.key,
            "name": fam.name,
            "value_accrues": fam.value_accrues,
            "direction": fam.direction,
            "tickers": list(fam.tickers),
            "thesis": fam.thesis,
        }
    )


# --- registry --------------------------------------------------------------

READ_TOOLS: list[Tool] = [
    Tool(
        "get_movement",
        "Overview of a movement: name, summary, per-persona materiality "
        "(score/verdict/rationale), member papers, and technique families. "
        "Omit cluster_key for the target movement.",
        _obj({"cluster_key": {"type": "string"}}, []),
        get_movement,
    ),
    Tool(
        "get_grounded_claims",
        "Grounded, span-verified claims for a paper. Cite evidence by the "
        "returned claim_id — the verbatim quote is filled from the database.",
        _obj({"paper_id": {"type": "string"}}, ["paper_id"]),
        get_grounded_claims,
    ),
    Tool(
        "get_paper_abstract",
        "Title + abstract + category + date for one paper (background context).",
        _obj({"paper_id": {"type": "string"}}, ["paper_id"]),
        get_paper_abstract,
    ),
    Tool(
        "list_movements",
        "All named movements in this run with their persona scores — use to "
        "situate the target movement competitively.",
        _obj({}, []),
        list_movements,
    ),
    Tool(
        "get_value_chain_reading",
        "The value-chain reading for a technique family: where value accrues, "
        "the demand-direction, illustrative tickers, and the one-line thesis.",
        _obj({"technique_key": {"type": "string"}}, ["technique_key"]),
        get_value_chain_reading,
    ),
]

SUBMIT_TOOL_NAME = "submit_dossier"


def submit_tool_spec(dossier_schema: type[BaseModel]) -> dict:
    """Terminal tool whose input schema IS the Dossier — calling it ends the
    loop. Sanitized for the Anthropic tool path (same stripper the structured-
    output path uses)."""
    return {
        "type": "function",
        "function": {
            "name": SUBMIT_TOOL_NAME,
            "description": "Submit the finished dossier. Call this exactly once when done. "
            "Cite evidence by claim_id and key papers by paper_id from the movement.",
            "parameters": sanitize_schema(dossier_schema.model_json_schema()),
        },
    }


def all_tool_specs(dossier_schema: type[BaseModel]) -> list[dict]:
    return [t.spec() for t in READ_TOOLS] + [submit_tool_spec(dossier_schema)]


HANDLERS: dict[str, Handler] = {t.name: t.handler for t in READ_TOOLS}
