"""Model routing from config/models.yaml — swap or A/B models without code.

The config is the single source of truth for which model runs which task;
`candidates` powers head-to-head comparison harnesses. Unknown tasks fall back
to the anthropic default so a missing entry is never a crash.
"""

from __future__ import annotations

from pathlib import Path

import yaml

DEFAULT_MODEL = "anthropic/claude-opus-4-8"
CONFIG_PATH = Path("config/models.yaml")


def _load(path: Path | None = None) -> dict:
    p = path or CONFIG_PATH
    if not p.exists():
        return {}
    return yaml.safe_load(p.read_text()) or {}


def task_model(task: str, *, path: Path | None = None) -> str:
    """The production model for a task (config `default`, else the global default)."""
    return (_load(path).get(task) or {}).get("default", DEFAULT_MODEL)


def task_candidates(task: str, *, path: Path | None = None) -> list[str]:
    """The A/B candidate set for a task (falls back to [default])."""
    entry = _load(path).get(task) or {}
    return entry.get("candidates") or [entry.get("default", DEFAULT_MODEL)]
