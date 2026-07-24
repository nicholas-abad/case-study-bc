# Frontier Lab Intelligence — dashboard

A Next.js read-only view of the system's output. It renders **committed JSON
snapshots** in `public/data/`, so it runs **standalone — no database, no API keys,
no Python** required. A fresh clone can view everything the pipeline produced.

## Run it

```bash
npm install
npm run dev            # http://localhost:3000
```

Or serve the optimized production build instead:

```bash
npm install
npm run build
npm run start          # http://localhost:3000
```

That's it — the pages read `public/data/*.json`, which are checked into the repo.

## What you can see

Left-nav, in pipeline order:

- **Guided tour** — an 8-step, plain-language walk of one signal end-to-end.
- **Framing** — the flow map (click a node to jump to its view).
- **Ingestion → Register → Scoring → Signals → Moves → Validation → Reports** —
  each stage of the system, with its live numbers.
- **Reports** — the two persona reports as a reader gets them (recent-developments
  lead with per-persona cross-vendor verdicts + the value chain in words); a
  **Download PDF** button serves the rendered report from `public/reports/`.
- **Exposure** (beyond-brief extension) — the open-world discovery lane.

## Where the data comes from

The Python pipeline writes these snapshots; the dashboard only reads them:

```
scripts/export_dashboard_data.py   ->  public/data/*.json   (gold, ranked, signals,
                                                              moves, reports, exposure,
                                                              validation, config, …)
scripts/export_reports_pdf.py      ->  public/reports/*.pdf  (the Download-PDF targets)
```

Regenerate after refreshing the pipeline: `just export-dashboard` and `just report-pdf`
from the repo root (see the root `README.md`). The dashboard never talks to the DB or
an LLM directly — it's a pure view, so the UI can't drift from the exported truth.

## Stack

Next.js (App Router) · TypeScript · Tailwind · framer-motion · lucide-react. Theme-aware
(light/dark). `npm run build` for a production build; `npx tsc --noEmit` to typecheck.
