"""Delivery layer: the two tailored last-mile reports (case study item 7).

One shared core (scored movements + grounded claims) rendered into two
persona-specific Markdown reports:

  * build.py  — impure: DB -> neutral report model (delivery.model);
  * model.py  — [PURE] dataclasses, no DB/network/LLM;
  * render.py — [PURE] model -> Markdown, per persona.

The honesty rules the case study rewards live in render.py (filter don't dump,
tickers always with direction, cite the verbatim span, stamp the data vintage);
build.py enforces the two-version pin (which prompt_version each fact comes
from). See docs for the full rationale.
"""
