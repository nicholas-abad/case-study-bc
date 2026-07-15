"""Throwaway spike: measure arXiv e-print parse rates before building the real pipeline.

Questions this answers (decision gates in parentheses):
  1. % of papers with fetchable LaTeX source        (<80% -> add PDF/GROBID to backlog)
  2. % with a parseable .bbl / bibliography block
  3. mean refs/paper
  4. % of refs resolvable to arXiv IDs by regex     (<50% -> prioritize S2 fallback)
  5. % of papers with extractable affiliation spans

Usage: uv run python scripts/spike_arxiv.py [--date YYYY-MM-DD] [--n 50]
"""

from __future__ import annotations

import argparse
import gzip
import io
import re
import tarfile
import time
from dataclasses import dataclass, field
from datetime import date, timedelta

import feedparser
import httpx

API = "https://export.arxiv.org/api/query"
EPRINT = "https://arxiv.org/e-print/{arxiv_id}"
CATEGORIES = ["cs.LG", "cs.CL", "cs.AI"]
POLITE_SECONDS = 3.0

# arXiv ID patterns: new style (2312.00752, optional version) and old style (cs/0301012)
NEW_ID = re.compile(r"\b(\d{4}\.\d{4,5})(?:v\d+)?\b")
OLD_ID = re.compile(r"\b([a-z-]+(?:\.[A-Z]{2})?/\d{7})(?:v\d+)?\b")
ARXIV_HINT = re.compile(r"arxiv", re.IGNORECASE)

# Bibliography item splitters for .bbl files
BIBITEM = re.compile(r"\\bibitem(?:\[[^\]]*\])?\{[^}]*\}")

# Affiliation heuristics in LaTeX preambles
AFFIL_PATTERNS = [
    re.compile(r"\\affiliation\{", re.IGNORECASE),
    re.compile(r"\\affil(?:\[[^\]]*\])?\{", re.IGNORECASE),
    re.compile(r"\\institute\{", re.IGNORECASE),
    re.compile(r"\\icmlaffiliation\{", re.IGNORECASE),
    re.compile(
        r"\\author.*?\\\\.*?(university|institute|lab|research|google|meta|openai|anthropic|deepmind|microsoft|nvidia|alibaba|tencent|deepseek)",
        re.IGNORECASE | re.DOTALL,
    ),
]
ACK_PATTERN = re.compile(r"\\section\*?\{\s*acknowledg", re.IGNORECASE)


@dataclass
class PaperResult:
    arxiv_id: str
    has_source: bool = False
    source_kind: str = "none"  # tar | single-tex | gzip-tex | pdf-only | none
    has_bbl: bool = False
    has_bibitems: bool = False
    n_refs: int = 0
    n_arxiv_resolved: int = 0
    n_arxiv_hinted: int = 0  # refs that mention arXiv but didn't regex-resolve
    has_affiliation: bool = False
    has_acknowledgements: bool = False
    error: str = ""


@dataclass
class Spike:
    results: list[PaperResult] = field(default_factory=list)


def fetch_day_metadata(client: httpx.Client, day: date, max_results: int = 400) -> list[str]:
    """Return arXiv IDs submitted on `day` in our categories."""
    start = day.strftime("%Y%m%d") + "0000"
    end = (day + timedelta(days=1)).strftime("%Y%m%d") + "0000"
    cat_q = "+OR+".join(f"cat:{c}" for c in CATEGORIES)
    ids: list[str] = []
    per_page = 200
    for offset in range(0, max_results, per_page):
        url = (
            f"{API}?search_query=%28{cat_q}%29+AND+submittedDate:[{start}+TO+{end}]"
            f"&start={offset}&max_results={per_page}&sortBy=submittedDate&sortOrder=descending"
        )
        resp = client.get(url, timeout=30)
        resp.raise_for_status()
        feed = feedparser.parse(resp.text)
        batch = [e.id.split("/abs/")[-1].split("v")[0] for e in feed.entries]
        ids.extend(batch)
        if len(batch) < per_page:
            break
        time.sleep(POLITE_SECONDS)
    return ids


def analyze_source(blob: bytes, result: PaperResult) -> None:
    """Fill parse metrics from an e-print blob (tar.gz, gzipped tex, or pdf)."""
    if blob[:4] == b"%PDF":
        result.source_kind = "pdf-only"
        return

    tex_contents: list[bytes] = []
    bbl_contents: list[bytes] = []

    # Try tar.gz first (most common), then plain gzip single-file
    try:
        with tarfile.open(fileobj=io.BytesIO(blob), mode="r:*") as tar:
            result.source_kind = "tar"
            for member in tar.getmembers():
                if not member.isfile() or member.size > 20_000_000:
                    continue
                name = member.name.lower()
                if name.endswith((".tex", ".ltx")):
                    f = tar.extractfile(member)
                    if f:
                        tex_contents.append(f.read())
                elif name.endswith(".bbl"):
                    f = tar.extractfile(member)
                    if f:
                        bbl_contents.append(f.read())
    except tarfile.TarError:
        try:
            decompressed = gzip.decompress(blob)
            result.source_kind = "gzip-tex"
            tex_contents.append(decompressed)
        except Exception:
            result.source_kind = "single-tex"
            tex_contents.append(blob)

    result.has_source = bool(tex_contents or bbl_contents)
    all_tex = b"\n".join(tex_contents)

    # Some papers inline thebibliography in the .tex instead of a .bbl
    ref_blob = b"\n".join(bbl_contents) if bbl_contents else all_tex
    result.has_bbl = bool(bbl_contents)

    items = BIBITEM.split(ref_blob.decode("utf-8", errors="replace"))[1:]
    result.has_bibitems = len(items) > 0
    result.n_refs = len(items)
    for item in items:
        if NEW_ID.search(item) or OLD_ID.search(item):
            result.n_arxiv_resolved += 1
        elif ARXIV_HINT.search(item):
            result.n_arxiv_hinted += 1

    text = all_tex.decode("utf-8", errors="replace")
    result.has_affiliation = any(p.search(text) for p in AFFIL_PATTERNS)
    result.has_acknowledgements = bool(ACK_PATTERN.search(text))


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--date", type=str, default=None, help="Submission day (YYYY-MM-DD)")
    parser.add_argument("--n", type=int, default=50, help="Number of e-prints to sample")
    args = parser.parse_args()

    day = date.fromisoformat(args.date) if args.date else date.today() - timedelta(days=3)
    # Back up to a weekday (arXiv announces weekdays only)
    while day.weekday() >= 5:
        day -= timedelta(days=1)

    headers = {"User-Agent": "frontier-intel-spike/0.1 (research prototype; polite)"}
    with httpx.Client(headers=headers, follow_redirects=True) as client:
        print(f"[1/2] Fetching metadata for {day} ({', '.join(CATEGORIES)}) ...")
        ids = fetch_day_metadata(client, day)
        print(f"      {len(ids)} papers found; sampling {min(args.n, len(ids))} e-prints\n")

        spike = Spike()
        sample = ids[: args.n]
        for i, arxiv_id in enumerate(sample, 1):
            result = PaperResult(arxiv_id=arxiv_id)
            spike.results.append(result)
            try:
                resp = client.get(EPRINT.format(arxiv_id=arxiv_id), timeout=60)
                if resp.status_code == 200:
                    analyze_source(resp.content, result)
                else:
                    result.error = f"http {resp.status_code}"
            except Exception as exc:  # spike: tolerate and record everything
                result.error = str(exc)[:80]
            print(
                f"  [{i:>3}/{len(sample)}] {arxiv_id:<14} kind={result.source_kind:<10} "
                f"refs={result.n_refs:<4} arxiv-resolved={result.n_arxiv_resolved:<4} "
                f"affil={'y' if result.has_affiliation else 'n'} {result.error}"
            )
            time.sleep(POLITE_SECONDS)

    # ---- report ----
    rs = spike.results
    n = len(rs)
    with_source = [r for r in rs if r.has_source]
    with_refs = [r for r in rs if r.n_refs > 0]
    total_refs = sum(r.n_refs for r in with_refs)
    total_resolved = sum(r.n_arxiv_resolved for r in with_refs)
    total_hinted = sum(r.n_arxiv_hinted for r in with_refs)

    def pct(a: int, b: int) -> str:
        return f"{100 * a / b:.0f}%" if b else "n/a"

    print("\n" + "=" * 62)
    print(f"SPIKE REPORT — {day}, sample n={n}")
    print("=" * 62)
    print(f"papers in day (3 cats):        {len(ids)}")
    print(
        f"LaTeX source fetchable:        {pct(len(with_source), n)}   (gate: <80% -> PDF/GROBID backlog)"
    )
    print(
        f"  kinds: "
        + ", ".join(
            f"{k}={sum(1 for r in rs if r.source_kind == k)}"
            for k in ("tar", "gzip-tex", "single-tex", "pdf-only", "none")
        )
    )
    print(f"papers w/ parseable refs:      {pct(len(with_refs), n)}")
    print(
        f"mean refs/paper (w/ refs):     {total_refs / len(with_refs):.1f}"
        if with_refs
        else "mean refs/paper: n/a"
    )
    print(
        f"refs regex-resolved to arXiv:  {pct(total_resolved, total_refs)}   (gate: <50% -> S2 fallback priority)"
    )
    print(f"refs arXiv-hinted unresolved:  {pct(total_hinted, total_refs)}")
    print(f"papers w/ affiliation spans:   {pct(sum(1 for r in rs if r.has_affiliation), n)}")
    print(f"papers w/ acknowledgements:    {pct(sum(1 for r in rs if r.has_acknowledgements), n)}")
    print(f"errors:                        {sum(1 for r in rs if r.error)}")


if __name__ == "__main__":
    main()
