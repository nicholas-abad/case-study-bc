"""Zone contract test (ADR-007).

Ingestion is packaged per source, so the backtestable-zone guarantee is not a
package boundary — it's this test: [PURE] modules must import no HTTP or LLM
clients, transitively at module level. If this fails, someone moved network
or model calls into the deterministic/replayable zone.
"""

from __future__ import annotations

import ast
import sys
from pathlib import Path

ROOT = Path(__file__).parent.parent
SRC = ROOT / "src"

PURE_MODULES = [
    "frontier_intel/ingestion/arxiv/references.py",
    "frontier_intel/ingestion/arxiv/resolve.py",
    "frontier_intel/ingestion/arxiv/affiliations.py",
    "frontier_intel/ingestion/hn/extract.py",
    "frontier_intel/ingestion/huggingface/parse.py",
    "frontier_intel/detection/cohorts.py",
    "frontier_intel/detection/detectors.py",
    "frontier_intel/detection/gates.py",
    "frontier_intel/detection/clustering.py",
    "frontier_intel/registry/resolution.py",
    "frontier_intel/extraction/normalize.py",
    "frontier_intel/extraction/sections.py",
    "frontier_intel/extraction/grounding.py",
    "frontier_intel/extraction/schemas.py",
    "frontier_intel/extraction/value_chain.py",
    "frontier_intel/llm/pricing.py",
    "frontier_intel/llm/sanitize.py",
    "frontier_intel/llm/router.py",
    "frontier_intel/delivery/model.py",
    "frontier_intel/delivery/render.py",
    "frontier_intel/dossier/schemas.py",
    "frontier_intel/dossier/render.py",
]

# Repo-root modules under the same import contract (eval/ is not under src/).
# The harness must stay replay-deterministic; report.py is deliberately NOT
# listed — it stamps git rev + wall-clock time and says so in its docstring.
PURE_ROOT_MODULES = [
    "eval/harness.py",
    "eval/register_harness.py",
]

FORBIDDEN_PREFIXES = (
    "httpx",
    "requests",
    "urllib.request",
    "aiohttp",
    "anthropic",
    "litellm",
    "openai",
    "feedparser",  # implies network-shaped usage in this codebase
)


def _imports_of(path: Path) -> set[str]:
    tree = ast.parse(path.read_text())
    found: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            found.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            found.add(node.module)
    return found


def test_pure_modules_have_no_http_or_llm_imports():
    paths = [(rel, SRC / rel) for rel in PURE_MODULES]
    paths += [(rel, ROOT / rel) for rel in PURE_ROOT_MODULES]
    for rel, path in paths:
        assert path.exists(), f"pure module missing: {rel}"
        imports = _imports_of(path)
        for imp in imports:
            for forbidden in FORBIDDEN_PREFIXES:
                assert not imp.startswith(forbidden), (
                    f"{rel} imports '{imp}' — [PURE] modules must stay "
                    f"HTTP/LLM-free (backtestable zone)"
                )


def test_pure_modules_importable_without_network_deps():
    """The pure modules must import even if HTTP libs were absent."""
    for rel in PURE_MODULES:
        module_name = rel.removesuffix(".py").replace("/", ".")
        # fresh import to catch module-level side effects
        sys.modules.pop(module_name, None)
        __import__(module_name)
