"""Safe e-print decoding, including hostile archives (danger-register #2).

Fixture tarballs are generated in-test rather than committed as binaries —
the attack shapes are explicit and reviewable.
"""

from __future__ import annotations

import gzip
import io
import tarfile

from frontier_intel.ingestion.arxiv.client import decode_eprint


def make_tar(members: dict[str, bytes], *, member_names: dict[str, str] | None = None) -> bytes:
    """Build an in-memory tar.gz. member_names overrides stored paths (attacks)."""
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:gz") as tar:
        for name, content in members.items():
            stored = (member_names or {}).get(name, name)
            info = tarfile.TarInfo(name=stored)
            info.size = len(content)
            tar.addfile(info, io.BytesIO(content))
    return buf.getvalue()


def test_normal_tar():
    blob = make_tar(
        {
            "main.tex": b"\\documentclass{article}\\author{A}\\begin{document}x\\end{document}",
            "refs.bbl": b"\\bibitem{a} A ref.",
            "refs.bib": b"@article{a, title={T}}",
        }
    )
    kind, files = decode_eprint(blob)
    assert kind == "tar"
    assert len(files.tex) == 1 and len(files.bbl) == 1 and len(files.bib) == 1


def test_path_traversal_member_rejected():
    blob = make_tar(
        {"evil.tex": b"\\evil"},
        member_names={"evil.tex": "../../../../tmp/evil.tex"},
    )
    kind, files = decode_eprint(blob)
    assert kind == "tar"
    assert files.tex == ()  # traversal member skipped, nothing read


def test_absolute_path_member_rejected():
    blob = make_tar(
        {"abs.tex": b"\\abs"},
        member_names={"abs.tex": "/etc/cron.d/abs.tex"},
    )
    _, files = decode_eprint(blob)
    assert files.tex == ()


def test_oversized_member_skipped():
    big = b"x" * (21_000_000)  # over MAX_MEMBER_BYTES
    blob = make_tar({"big.tex": big, "ok.tex": b"\\ok"})
    _, files = decode_eprint(blob)
    assert len(files.tex) == 1  # only ok.tex survives


def test_pdf_only_submission():
    kind, files = decode_eprint(b"%PDF-1.5 rest-of-pdf")
    assert kind == "pdf-only"
    assert files.tex == ()


def test_gzipped_single_tex():
    blob = gzip.compress(b"\\documentclass{article} single-file paper")
    kind, files = decode_eprint(blob)
    assert kind == "gzip-tex"
    assert "single-file paper" in files.tex[0]


def test_garbage_bytes_degrade_gracefully():
    kind, files = decode_eprint(b"\x00\x01\x02 not latex not tar not gzip")
    assert kind == "single-tex"  # decoded with replacement chars, yields no refs downstream


def test_gzip_bomb_capped():
    """Deep-dive C5: a small gzip expanding past the decompression budget
    must be rejected, not expanded into memory."""
    from frontier_intel.ingestion.arxiv import client as client_mod

    # b"A"s are not valid tar headers, so this reaches the gzip path
    # (all-zero payloads read as an empty tar: end-of-archive markers)
    bomb = gzip.compress(b"A" * (client_mod.MAX_TOTAL_EXTRACTED + 1024))
    assert len(bomb) < 1_000_000  # the whole point: tiny compressed, huge expanded
    kind, files = decode_eprint(bomb)
    assert kind == "gzip-tex"
    assert files.tex == ()  # rejected, nothing kept


def test_tar_aggregate_budget(monkeypatch):
    """Deep-dive C5: many under-cap members must not exceed the aggregate
    extraction budget."""
    from frontier_intel.ingestion.arxiv import client as client_mod

    monkeypatch.setattr(client_mod, "MAX_TOTAL_EXTRACTED", 1000)
    members = {f"f{i}.tex": b"x" * 400 for i in range(5)}  # 2000 bytes total
    _, files = decode_eprint(make_tar(members))
    assert len(files.tex) <= 3  # stopped at the budget, not all 5
