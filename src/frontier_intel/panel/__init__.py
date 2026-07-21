"""Scoring-validation panel — blind pairwise "who matters more?" comparisons.

Validates the contributor score (registry/scoring.py) against a cheap 3-vendor
LLM jury + a human, judging researchers from ANONYMIZED, fame-stripped evidence
dossiers. See docs/artifacts/scoring-validation.html and the plan for the design
(honesty guards: judge from evidence, blind to score & fame; stratify to the
layer-below; report CIs + lift over a fame baseline).
"""
