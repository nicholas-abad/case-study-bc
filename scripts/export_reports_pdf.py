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

# Print stylesheet — an equity-research-note treatment: serif display (Charter/
# Georgia) + sans body + mono for data; a warm neutral palette with the BIT green
# used sparingly; each development a subtle left-accent card; break rules so a
# quote/card/heading never splits across a page. Light-only (it's print).
_CSS = """
@page { size: A4; margin: 17mm 16mm 16mm 16mm; }
:root {
  --ink:#1b1c1e; --soft:#565a62; --faint:#8b9098; --line:#e7e3da;
  --accent:#2f6f4f; --accent-soft:#eef3ef; --card:#fcfcfa;
}
* { -webkit-print-color-adjust: exact; print-color-adjust: exact; box-sizing: border-box; }
body { font: 10.5pt/1.55 -apple-system, "Helvetica Neue", Arial, sans-serif;
       color: var(--ink); margin: 0; }
.serif { font-family: "Charter", "Georgia", "Times New Roman", serif; }

/* masthead: publication kicker + a heavy rule, like a research note */
.masthead { display: flex; justify-content: space-between; align-items: baseline;
            border-bottom: 2pt solid var(--ink); padding-bottom: 6pt; }
.masthead .brand { font: 700 8pt/1 "SF Mono", ui-monospace, Menlo, monospace;
                   letter-spacing: 0.2em; text-transform: uppercase; color: var(--accent); }
.masthead .tag { font: 8pt/1 "SF Mono", ui-monospace, Menlo, monospace;
                 letter-spacing: 0.12em; text-transform: uppercase; color: var(--faint); }

/* title block (markdown h1 + the persona-question deck that follows it) */
h1 { font-family: "Charter","Georgia",serif; font-size: 25pt; font-weight: 700;
     letter-spacing: -0.01em; line-height: 1.08; margin: 13pt 0 3pt; }
h1 + p { font-family: "Charter","Georgia",serif; font-style: italic; font-size: 13pt;
         color: var(--soft); margin: 0 0 2pt; }

h2 { font-family: "Charter","Georgia",serif; font-size: 13.5pt; font-weight: 700;
     margin: 22pt 0 7pt; padding-bottom: 4pt; border-bottom: 1pt solid var(--line);
     break-after: avoid; }
h3 { font-family: "Charter","Georgia",serif; font-size: 11.5pt; font-weight: 700;
     margin: 15pt 0 4pt; break-after: avoid; }
p { margin: 5pt 0; orphans: 3; widows: 3; }
em { color: var(--soft); }
strong { color: var(--ink); font-weight: 700; }
code { font: 9.5pt/1.4 "SF Mono", ui-monospace, Menlo, monospace;
       font-variant-numeric: tabular-nums; }
a { color: var(--soft); text-decoration: none; word-break: break-all; font-size: 8.8pt; }

/* each top-level list item = a discrete intelligence card */
ul { list-style: none; padding: 0; margin: 9pt 0; }
li { break-inside: avoid; margin: 0 0 8pt; padding: 8pt 11pt;
     background: var(--card); border: 0.75pt solid var(--line);
     border-left: 2.5pt solid var(--accent); border-radius: 3pt; }
li p { margin: 3pt 0; }
li li { background: none; border: 0; border-left: 0; padding: 1pt 0; margin: 1pt 0;
        border-radius: 0; list-style: disc; }
ul ul { margin: 3pt 0 1pt; padding-left: 15pt; }

blockquote { margin: 5pt 0; padding: 2pt 0 2pt 11pt; border-left: 2pt solid var(--line);
             color: var(--soft); font-style: italic; font-size: 9.8pt; line-height: 1.45;
             break-inside: avoid; }
hr { border: 0; border-top: 1pt solid var(--line); margin: 16pt 0; }
"""

_HTML = """<!doctype html><html lang="en"><head><meta charset="utf-8">
<title>{title}</title><style>{css}</style></head>
<body>
<div class="masthead"><span class="brand">Frontier Lab Intelligence</span>
<span class="tag">AI-lab intelligence briefing</span></div>
{body}
</body></html>"""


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


def _md_to_pdf(src: Path, out: Path, title: str, chrome: str, scratch: Path, stem: str) -> Path:
    """Render one markdown file to a styled PDF via headless Chrome."""
    if not src.exists():
        sys.exit(f"missing {src}")
    html_body = md.markdown(
        src.read_text(encoding="utf-8"),
        extensions=["extra", "sane_lists", "nl2br", "tables"],
    )
    html = _HTML.format(title=title, css=_CSS, body=html_body)
    html_path = scratch / f"{stem}.html"
    html_path.write_text(html, encoding="utf-8")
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
        sys.exit(f"Chrome produced no PDF for {src}")
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--open", action="store_true", help="open the PDFs when done (macOS)")
    ap.add_argument("--doc", help="render an ARBITRARY markdown file to a PDF beside it")
    ap.add_argument("--title", default="", help="title for --doc (defaults to the filename)")
    args = ap.parse_args()
    chrome = _chrome()
    scratch = Path(".pdf-build")
    scratch.mkdir(exist_ok=True)
    try:
        if args.doc:  # one-off: any markdown -> <same-path>.pdf
            src = Path(args.doc)
            out = src.with_suffix(".pdf")
            title = args.title or src.stem.replace("-", " ").replace("_", " ").title()
            _md_to_pdf(src, out, title, chrome, scratch, src.stem)
            print(f"wrote {out}  ({out.stat().st_size // 1024} KB)")
            if args.open:
                subprocess.run(["open", str(out)], check=False)
            return
        for persona, title in PERSONAS.items():  # the two persona reports
            out = _md_to_pdf(REPORTS / f"{persona}.md", REPORTS / f"{persona}.pdf",
                             title, chrome, scratch, persona)
            SERVED.mkdir(parents=True, exist_ok=True)  # served copy for the Download button
            shutil.copyfile(out, SERVED / f"{persona}.pdf")
            print(f"wrote {out}  ({out.stat().st_size // 1024} KB)")
            if args.open:
                subprocess.run(["open", str(out)], check=False)
    finally:
        shutil.rmtree(scratch, ignore_errors=True)


if __name__ == "__main__":
    main()
