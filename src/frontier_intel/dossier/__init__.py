"""Dossier agent: a bounded, read-only, tool-using deep-dive on a top movement.

A prototype agentic surface (predates the moves + exposure web-search agents,
which are the current agentic lanes). It ran on the 2023-24 citation-burst
backtest (now a methodology appendix), NOT the current live recent-developments
lane; the dashboard view is `live:false`. An Opus agent reads the already-computed
core (grounded claims, abstracts, co-citation neighbours, value-chain map) through
read-only tools and synthesises a structured dossier, then submits it via a
terminal `submit_dossier` tool.

Containment (mirrors the extraction layer's discipline):
  * every turn runs through the LiteLLM LLMCaller -> two-phase spend ledger ->
    hard budget gate (no separate agent SDK that would bypass that backbone);
  * the loop is bounded by a turn cap on top of the $12 ceiling;
  * evidence is cited by claim_id, not quote text — the model SELECTS which
    grounded claim to cite; the verbatim span is filled from the DB. Papers are
    validated against the movement's set. Nothing the model writes becomes a
    fact without a DB-side anchor (same boundary as ticker containment, M6).

Layout:
  schemas.py [PURE]  — the LLM-facing Dossier + the resolved/persisted form;
  tools.py           — read-only tool schemas + DB handlers (web-search-ready);
  agent.py           — the manual read->submit loop + grounding resolution;
  render.py  [PURE]  — resolved dossier -> Markdown.
"""
