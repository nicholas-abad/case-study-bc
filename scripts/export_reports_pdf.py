"""Render the two persona reports to PDF — the shareable deliverable.

Scope (deliberate): ONLY the two persona reports (the intelligence a reader acts
on), each self-contained — recent developments (cited, per-persona verdict, value
chain), people moves + rumor watch-list, adoption movers, the citation-burst
backtest as a methodology appendix, and a provenance footer. The dashboard, the
gold-set curation, the full register, and the exposure lane are exploration/QA/
methodology and are NOT in the PDF (they live in the dashboard + docs/).

Pipeline: reports/<persona>.md  ->  styled print HTML  ->  headless-Chrome PDF.
No server, no network. Chrome (installed on macOS) does the HTML->PDF step.

  uv run python scripts/export_reports_pdf.py            # both -> reports/*.pdf
  uv run python scripts/export_reports_pdf.py --open      # ...and open them
"""

from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
from pathlib import Path

import markdown as md

REPORTS = Path("reports")
# Served copy: Next serves dashboard/public/reports/<persona>.pdf at
# /reports/<persona>.pdf, which the dashboard's "Download PDF" button links to.
SERVED = Path("dashboard/public/reports")
PERSONAS = {"investment": "Investment Team Report", "ai_team": "AI Team Report"}

# macOS Chrome/Chromium candidates (first that exists wins); headless print-to-pdf.
_CHROME_CANDIDATES = [
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "/Applications/Chromium.app/Contents/MacOS/Chromium",
    "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
]

# Print stylesheet: readable measure, A4 with margins, and break rules so a quote,
# list item, or heading is never orphaned across a page. Light-only (it's print).
_CSS = """
@page { size: A4; margin: 18mm 16mm 16mm 16mm; }
* { -webkit-print-color-adjust: exact; print-color-adjust: exact; }
body { font: 10.5pt/1.5 -apple-system, "Helvetica Neue", Arial, sans-serif;
       color: #1a1c20; max-width: 100%; margin: 0; }
h1 { font-size: 20pt; letter-spacing: -0.01em; margin: 0 0 2pt; }
h2 { font-size: 13.5pt; margin: 20pt 0 6pt; padding-bottom: 3pt;
     border-bottom: 1.5pt solid #e6e3dc; break-after: avoid; }
h3 { font-size: 11.5pt; margin: 14pt 0 4pt; break-after: avoid; }
p, li { orphans: 3; widows: 3; }
em { color: #55585f; }
strong { color: #111317; }
blockquote { margin: 4pt 0 4pt 0; padding: 2pt 0 2pt 10pt;
             border-left: 2pt solid #c9c4ba; color: #55585f; font-style: italic;
             break-inside: avoid; }
ul { padding-left: 16pt; }
li { margin: 2pt 0; break-inside: avoid; }
a { color: #2f6f4f; text-decoration: none; word-break: break-all; }
code { font: 9.5pt/1.4 "SF Mono", ui-monospace, Menlo, monospace; }
hr { border: 0; border-top: 1pt solid #e6e3dc; margin: 14pt 0; }
.masthead { color: #2f6f4f; font: 700 8.5pt/1 ui-monospace, Menlo, monospace;
            letter-spacing: 0.18em; text-transform: uppercase; margin-bottom: 6pt; }
"""

_HTML = """<!doctype html><html><head><meta charset="utf-8">
<title>{title}</title><style>{css}</style></head>
<body><div class="masthead">Frontier Lab Intelligence · {title}</div>
{body}</body></html>"""


def _chrome() -> str:
    for c in _CHROME_CANDIDATES:
        if Path(c).exists():
            return c
    found = shutil.which("chromium") or shutil.which("google-chrome-stable")
    if found:
        return found
    sys.exit(
        "No Chrome/Chromium found for HTML->PDF. Install Chrome, or export the "
        "reports another way (the markdown lives in reports/*.md)."
    )


def _render(persona: str, title: str, chrome: str, scratch: Path) -> Path:
    src = REPORTS / f"{persona}.md"
    if not src.exists():
        sys.exit(f"missing {src} — run `uv run fi report --persona both` first.")
    html_body = md.markdown(
        src.read_text(encoding="utf-8"),
        extensions=["extra", "sane_lists", "nl2br"],
    )
    html = _HTML.format(title=title, css=_CSS, body=html_body)
    html_path = scratch / f"{persona}.html"
    html_path.write_text(html, encoding="utf-8")
    out = REPORTS / f"{persona}.pdf"
    subprocess.run(
        [
            chrome, "--headless=new", "--disable-gpu", "--no-pdf-header-footer",
            f"--print-to-pdf={out}", html_path.resolve().as_uri(),
        ],
        check=True,
        capture_output=True,
        timeout=60,
    )
    if not out.exists() or out.stat().st_size == 0:
        sys.exit(f"Chrome produced no PDF for {persona}")
    # also place a served copy so the dashboard can offer a Download button
    SERVED.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(out, SERVED / f"{persona}.pdf")
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--open", action="store_true", help="open the PDFs when done (macOS)")
    args = ap.parse_args()
    chrome = _chrome()
    scratch = Path(".pdf-build")
    scratch.mkdir(exist_ok=True)
    try:
        for persona, title in PERSONAS.items():
            out = _render(persona, title, chrome, scratch)
            print(f"wrote {out}  ({out.stat().st_size // 1024} KB)")
            if args.open:
                subprocess.run(["open", str(out)], check=False)
    finally:
        shutil.rmtree(scratch, ignore_errors=True)


if __name__ == "__main__":
    main()
