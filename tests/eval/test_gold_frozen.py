"""The freeze guard: the pre-registered gold answer key cannot drift silently.

register_gold.sha256 records the hash of register_gold.yaml as frozen on
2026-07-17. Any edit to the gold changes the hash and FAILS this test — forcing
a deliberate re-freeze (update the .sha256 + the PROVENANCE note) rather than an
unnoticed change to the answers the eval is scored against. That is what makes
"pre-registered" a checkable claim, not just a comment.
"""

from __future__ import annotations

import hashlib
from pathlib import Path

_GOLD = Path(__file__).resolve().parents[2] / "eval" / "labels" / "register_gold.yaml"
_HASH = _GOLD.with_suffix(".sha256")


def test_gold_matches_recorded_freeze_hash():
    assert _GOLD.exists() and _HASH.exists(), "gold + freeze-hash files must both exist"
    recorded = _HASH.read_text().split()[0]
    actual = hashlib.sha256(_GOLD.read_bytes()).hexdigest()
    assert actual == recorded, (
        "register_gold.yaml changed since it was frozen. If the change is intended, "
        "re-freeze deliberately: update the PROVENANCE note in the gold header, then "
        "`python -c \"import hashlib,pathlib; p=pathlib.Path('eval/labels/register_gold.yaml'); "
        "pathlib.Path('eval/labels/register_gold.sha256').write_text("
        "hashlib.sha256(p.read_bytes()).hexdigest()+'  register_gold.yaml\\n')\"`. "
        f"recorded={recorded[:12]}… actual={actual[:12]}…"
    )
