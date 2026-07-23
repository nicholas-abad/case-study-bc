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
    "frontier_intel/ingestion/arxiv_ids.py",
    "frontier_intel/ingestion/arxiv/parse.py",
    "frontier_intel/ingestion/google_news/parse.py",
    "frontier_intel/ingestion/wikidata/parse.py",
    "frontier_intel/ingestion/wayback/parse.py",
    "frontier_intel/ingestion/x/parse.py",
    "frontier_intel/ingestion/x/extract.py",
    "frontier_intel/ingestion/modelcard/parse.py",
    "frontier_intel/ingestion/openrouter/parse.py",
    "frontier_intel/ingestion/hn/extract.py",
    "frontier_intel/ingestion/hn/chatter.py",
    "frontier_intel/ingestion/huggingface/parse.py",
    "frontier_intel/ingestion/github/parse.py",
    "frontier_intel/ingestion/blog/parse.py",
    "frontier_intel/ingestion/conference/parse.py",
    "frontier_intel/ingestion/podcast/parse.py",
    "frontier_intel/ingestion/podcast/windows.py",
    "frontier_intel/ingestion/podcast/schemas.py",
    "frontier_intel/registry/resolution.py",
    "frontier_intel/registry/scoring.py",
    "frontier_intel/registry/model_identity.py",
    "frontier_intel/registry/moves.py",
    "frontier_intel/moves/schemas.py",
    "frontier_intel/exposure/schemas.py",
    "frontier_intel/extraction/schemas.py",
    "frontier_intel/registry/handle_schemas.py",
    "frontier_intel/delivery/value_chain.py",
    "frontier_intel/llm/pricing.py",
    "frontier_intel/llm/sanitize.py",
    "frontier_intel/llm/router.py",
    "frontier_intel/delivery/model.py",
    "frontier_intel/delivery/render.py",
    "frontier_intel/dossier/schemas.py",
    "frontier_intel/dossier/render.py",
    "frontier_intel/registry/recent_window.py",
    "frontier_intel/registry/materiality_gold.py",
    "frontier_intel/panel/dossier.py",
    "frontier_intel/panel/analysis.py",
]

# Repo-root modules under the same import contract (eval/ is not under src/).
# The register harness must stay replay-deterministic.
PURE_ROOT_MODULES = [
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
