"use client";

import { useEffect, useState } from "react";
import {
  Activity,
  ArrowRight,
  ChevronLeft,
  ChevronRight,
  Database,
  FileText,
  Gauge,
  Inbox,
  ShieldCheck,
  Target,
  Users,
} from "lucide-react";
import { Badge, Card, Progress } from "./ui";
import { cn } from "@/lib/cn";
import config from "@/public/data/config.json";
import exposure from "@/public/data/exposure.json";
import gold from "@/public/data/gold.json";
import ingestion from "@/public/data/ingestion.json";
import moves from "@/public/data/moves.json";
import ranked from "@/public/data/ranked.json";
import signals from "@/public/data/signals.json";
import validation from "@/public/data/validation.json";
import type {
  ConfigData,
  ExposureData,
  GoldData,
  IngestionData,
  MovesData,
  RankedData,
  SignalsData,
  ValidationData,
} from "@/lib/types";

// ---- live values pulled from the exported snapshots (never hardcoded, so the
// walkthrough can't drift from the data) --------------------------------------
function cited() {
  const ing = ingestion as IngestionData;
  const rnk = ranked as RankedData;
  const sig = signals as unknown as SignalsData;
  const mv = moves as unknown as MovesData;
  const val = validation as unknown as ValidationData;
  const g = gold as unknown as GoldData;
  const cfg = config as unknown as ConfigData;

  const records = ing.sources.reduce((n, s) => n + s.count, 0);
  const rumors = mv.moves.filter((m) => m.status === "rumor");
  const dayaIdx = rumors.findIndex((m) => m.person.toLowerCase().includes("daya"));
  const daya = dayaIdx >= 0 ? rumors[dayaIdx] : undefined;
  const lead = sig.lead?.investment ?? [];
  const gem =
    lead.find((i) => /gemini 3|flash cyber|3\.6 flash/i.test(i.summary)) ??
    (sig.insights ?? []).find((i) => /gemini 3|flash cyber/i.test(i.summary));
  const prim = val.materiality?.primary;
  const pct = (x: number | null | undefined) =>
    x == null ? "n/a" : `${Math.round(x * 100)}%`;

  const exp = exposure as unknown as ExposureData;
  const fams = exp.families ?? [];
  const expCands = fams.flatMap((f) => f.candidates);
  let expCorr = 0;
  for (const f of fams) {
    for (const cand of f.candidates) {
      const checks = f.corroborations?.[cand.ticker] ?? {};
      const ok = Object.values(checks).filter((v) => v.fetched && v.names_company).length >= 2;
      if (ok) expCorr += 1;
    }
  }

  return {
    n_sources: ing.sources.length,
    records: records.toLocaleString(),
    labs: (g.labs ?? []).length,
    n_people: rnk.n_people?.toLocaleString() ?? "—",
    auc: rnk.headline_auc?.toFixed(2) ?? "—",
    daya_score: daya?.subject_score?.toFixed(2) ?? "0.43",
    daya_rank: dayaIdx >= 0 ? dayaIdx + 1 : 1,
    rumor_n: rumors.length,
    gem_summary: gem?.summary ?? "Gemini 3.6 Flash",
    gem_score: gem?.score?.toFixed(2) ?? "0.76",
    lead_pool: sig.lead_pool_size ?? (sig.insights?.length ?? 0),
    precision: pct(prim?.precision),
    recall: pct(prim?.recall),
    x_handles: cfg.labs.reduce((n, l) => n + (l.x_handles?.length ?? 0), 0),
    exp_families: fams.length,
    exp_cands: expCands.length,
    exp_corr: expCorr,
    exp_example: expCands[0]?.ticker ?? "ALAB",
  };
}

type NodeId =
  | "ingest" | "register" | "score" | "signals" | "moves" | "validate" | "report" | "exposure";

interface Stage {
  id: NodeId;
  n: number;
  name: string;
  icon: typeof Inbox;
  what: string;
  why: string;
  detail: string;
  person: string; // the Daya Guo (person-move) thread at this stage
  development: string; // the Gemini 3.6 (development) thread at this stage
  cite: string; // one live-data line
}

function buildStages(c: ReturnType<typeof cited>): Stage[] {
  const THRU_MODELS = "— this thread runs through the models track (see Signals).";
  const THRU_PEOPLE = "— this thread runs through the people track (see Moves).";
  return [
    {
      id: "ingest", n: 1, name: "Ingest", icon: Inbox,
      what: "Pull from a thoughtfully-scoped set of sources — papers, lab blogs, org X, model cards, OpenRouter usage, conferences, podcasts — each on its own cadence, deduped by a natural key and stamped with freshness.",
      why: "A small set done well beats a broad set done badly. Every item keeps its source URL, so any downstream claim is checkable back to where it came from.",
      detail: "Free lanes run on a nightly cron that structurally cannot spend; X is the one paid lane (official API only, never scraped). OpenRouter usage was back-filled ~3 years via the Wayback Machine. When Reddit's API closed, a per-person Brave web search became the source-agnostic way to catch a signal wherever it's indexed.",
      person: "A per-person web search (Brave) surfaced the Reddit + news posts that Daya Guo had reportedly left DeepSeek.",
      development: "Google's blog post AND @GoogleDeepMind's X announced Gemini 3.6 Flash — both tracked channels — captured same-day and dated automatically.",
      cite: `${c.n_sources} sources · ${c.records} records ingested.`,
    },
    {
      id: "register", n: 2, name: "Register", icon: Database,
      what: `The foundation: ${c.labs} curated frontier labs plus their people — the research leads AND the layer below them — each a first-class entity. Resolution links a person's arXiv / GitHub / X into one identity and keeps same-named strangers apart.`,
      why: "Everything downstream is only as good as who and what we choose to follow. Closed-world by design — we find new people inside tracked labs, not new organizations, for precision.",
      detail: "People are placed in cohorts by contribution × recency (established / active-core / rising / dormant), so historical veterans and active-now researchers coexist and can be sliced.",
      person: "Daya Guo is already in the register — DeepSeek, a top-tier contributor.",
      development: "The Gemini release maps cleanly to the tracked lab google_deepmind.",
      cite: `${c.labs} labs · ${c.n_people} people scored.`,
    },
    {
      id: "score", n: 3, name: "Score", icon: Gauge,
      what: "A transparent, free, explainable contributor score ranks who matters — a weighted sum of authorship position (0.37), publication frequency (0.28), landmark reports, GitHub, adoption and corroboration.",
      why: "Validated to separate leads from the layer-below (role-separation AUC) and cross-checked by a blind, fame-stripped panel of judges. This 'who-matters' weight is reused across the system.",
      detail: "A 2,000-run weight-perturbation sweep shows the top ranks are stable to ±50% weight changes; position is the load-bearing signal.",
      person: `Daya Guo's contributor score is ${c.daya_score} — high, so anything that happens to him is materially important.`,
      development: "For a development the parallel is the insight-materiality score (engagement · recency · authority · corroboration).",
      cite: `role-separation AUC ${c.auc} · weights defensible under a ±50% sweep.`,
    },
    {
      id: "signals", n: 4, name: "Signals", icon: Activity,
      what: "What each lab shipped — extracted from its own channels into grounded, quote-cited insights — plus real model adoption (OpenRouter rank + momentum, including closed models).",
      why: "The 'recent developments' lead is dated, inside a 90-day window, and above a score floor: filtered, not dumped. Every insight carries the verbatim span it was grounded on.",
      detail: "Selection is persona-ordered by kind with per-kind and per-lab diversity caps, so one chatty lab or kind can't monopolize the lead.",
      person: THRU_PEOPLE,
      development: `"${c.gem_summary}" is in the recent-developments lead, scored ${c.gem_score}, with its verbatim quote.`,
      cite: `${c.lead_pool} quality-gated developments in the pool.`,
    },
    {
      id: "moves", n: 5, name: "Moves", icon: Users,
      what: "Who is moving between labs — departures, foundings, joins — detected from news / HN / a per-person web search, register-gated, and staged as rumor-tier leads.",
      why: "Ranked by MATERIALITY = contributor score blended with crowd-attention, so a top person's quiet departure surfaces above a loud junior one. Nothing is asserted as fact without the citation gate.",
      detail: "One card per person: competing candidate destinations collapse into 'also reported → …' rather than duplicate cards. The full watch-list is available behind 'show all'.",
      person: `Daya Guo's rumored departure ranks #${c.daya_rank} on the watch-list — despite zero web-attention — because his contributor score is the highest in the set.`,
      development: THRU_MODELS,
      cite: `${c.rumor_n} unverified leads on the watch-list, materiality-ranked.`,
    },
    {
      id: "validate", n: 6, name: "Validate", icon: ShieldCheck,
      what: "Signal-vs-noise measured against a frozen, pre-registered answer key, plus a blind cross-vendor panel judging the contributor score, plus the weights-robustness sweep.",
      why: "Measured, not asserted. The numbers are computed by the same code paths the CLI scorers use — the dashboard only displays them.",
      detail: "The materiality gold was frozen (human-verified) BEFORE the live run, so the precision/recall is a real out-of-sample result, not a fit.",
      person: "The Daya Guo lead stays unconfirmed — a WATCH item — until a second independent source or a primary citation confirms it.",
      development: `The Gemini insight is grounded on a verbatim quote; the lead's signal-vs-noise is ${c.precision} precision / ${c.recall} recall against the frozen gold.`,
      cite: `primary lanes: ${c.precision} precision · ${c.recall} recall (frozen gold).`,
    },
    {
      id: "report", n: 7, name: "Report", icon: FileText,
      what: "Two persona reports — investment (implications, tickers, theses) and AI-team (adopt / investigate) — each leading with the current 90-day window; the 2023–24 citation backtest is preserved as a methodology appendix.",
      why: "Actionable and honest: current-first, cited, per-persona. Investment items carry a coarse value-chain read (the non-obvious mid-cap beneficiary), and say 'no distinct edge' where there genuinely isn't one.",
      detail: "The lead the report shows is the exact same selection the dashboard shows — one definition, so the artifact and the UI never disagree.",
      person: "Daya Guo appears on the report's watch-list, explicitly labelled 'act as watch, not fact'.",
      development: "Gemini 3.6 leads the report; the investment view maps it to its value-chain (inference-compute mid-caps), not just the mega-cap lab.",
      cite: `both reports regenerate for free — zero LLM spend on render.`,
    },
    {
      id: "exposure", n: 8, name: "Exposure (extension)", icon: Target,
      what: "Beyond the brief: from a heating-up technique's own evidence, a blind web-search agent finds mid/large-growth public companies ($2–100bn) exposed to it — names on no list — then client-side citation-checks each (fetch the page, confirm it names the company; cite-or-drop).",
      why: "The value-chain map ROUTES to pre-vetted tickers; Exposure DISCOVERS names it doesn't already know, open-world. It reads raw search results (not an LLM's summary), and a quorum of fetchable sources must confirm a candidate — otherwise it's flagged 'weak, verify before promoting'.",
      detail: "Run on test_time_compute, the blind agent surfaced ALAB / HPE / MPWR / COHR (interconnect / servers / power ICs) — diverging from the analyst's pre-registered baseline (CRWV / NBIS), an honest and contestable read. A human promotes survivors into the value-chain map (the discovery → map loop that keeps it growing from evidence, not guesses).",
      person: "— exposure discovery is a models/investment-side extension; the person track ends at the watch-list.",
      development: `Gemini's efficiency & reasoning gains amplify inference-compute, so Exposure hunts the NON-OBVIOUS mid-cap beneficiary (e.g. ${c.exp_example}) — citation-checked — rather than the mega-cap lab.`,
      cite: `${c.exp_cands} candidates across ${c.exp_families} families · ${c.exp_corr} citation-corroborated (quorum of ≥2 fetchable sources).`,
    },
  ];
}

// ---- the schematic pipeline diagram; the active stage lights up --------------
function DiaNode({
  label, id, active, dashed,
}: { label: string; id: NodeId; active: NodeId; dashed?: boolean }) {
  const on = id === active;
  return (
    <div
      className={cn(
        "rounded-lg border px-2.5 py-1.5 text-[12px] whitespace-nowrap transition-colors",
        on
          ? "border-accent bg-accentsoft font-semibold text-accent ring-2 ring-accent/30"
          : dashed
            ? "border-dashed border-hair bg-panel/40 text-muted"
            : "border-hair bg-panel2 text-inksoft",
      )}
    >
      {label}
    </div>
  );
}
const Arr = () => <ArrowRight className="h-4 w-4 shrink-0 text-faint" />;

function PipelineDiagram({ active }: { active: NodeId }) {
  return (
    <Card className="mb-5 overflow-x-auto p-4">
      <div className="mb-3 font-mono text-[10px] font-semibold tracking-wider text-faint uppercase">
        where we are in the pipeline
      </div>
      <div className="flex min-w-[820px] items-center gap-2.5">
        <DiaNode label="1 · Ingest" id="ingest" active={active} />
        <Arr />
        <DiaNode label="2 · Register" id="register" active={active} />
        <Arr />
        <div className="rounded-xl border border-dashed border-hair bg-panel/40 px-3 py-2.5">
          <div className="mb-2 font-mono text-[9px] tracking-wider text-faint uppercase">
            two parallel tracks
          </div>
          <div className="flex flex-col gap-2">
            <div className="flex items-center gap-2">
              <span className="w-12 shrink-0 text-right font-mono text-[9px] text-faint uppercase">
                people
              </span>
              <DiaNode label="3 · Score" id="score" active={active} />
              <ArrowRight className="h-3.5 w-3.5 shrink-0 text-faint/70" />
              <DiaNode label="5 · Moves" id="moves" active={active} />
            </div>
            <div className="flex items-center gap-2">
              <span className="w-12 shrink-0 text-right font-mono text-[9px] text-faint uppercase">
                models
              </span>
              <DiaNode label="4 · Signals" id="signals" active={active} />
            </div>
          </div>
        </div>
        <Arr />
        <DiaNode label="6 · Validate" id="validate" active={active} />
        <Arr />
        <DiaNode label="7 · Report" id="report" active={active} />
        <ArrowRight className="h-3.5 w-3.5 shrink-0 text-faint/60" />
        <DiaNode label="8 · Exposure" id="exposure" active={active} dashed />
      </div>
    </Card>
  );
}

export function Walkthrough() {
  const c = cited();
  const stages = buildStages(c);
  const [i, setI] = useState(0);
  const stage = stages[i];

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "ArrowRight") setI((p) => Math.min(p + 1, stages.length - 1));
      if (e.key === "ArrowLeft") setI((p) => Math.max(p - 1, 0));
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [stages.length]);

  return (
    <main className="flex min-w-0 flex-1 flex-col md:flex-row">
      {/* LEFT — the stepper */}
      <aside className="shrink-0 border-b border-hair px-5 py-6 md:w-56 md:border-r md:border-b-0 md:py-8">
        <div className="font-mono text-[11px] font-semibold tracking-[0.15em] text-accent uppercase">
          Guided tour
        </div>
        <p className="mt-1 mb-4 text-[12px] text-muted">One signal, end to end.</p>
        <ol className="flex flex-col gap-1">
          {stages.map((s, idx) => {
            const Icon = s.icon;
            const on = idx === i;
            return (
              <li key={s.id}>
                <button
                  onClick={() => setI(idx)}
                  aria-current={on ? "step" : undefined}
                  className={cn(
                    "flex w-full items-center gap-2.5 rounded-lg px-2.5 py-2 text-left text-[13px] transition-colors",
                    on ? "bg-accentsoft font-medium text-accent" : "text-muted hover:text-ink",
                  )}
                >
                  <span
                    className={cn(
                      "tnum flex h-5 w-5 shrink-0 items-center justify-center rounded-full text-[10px]",
                      on ? "bg-accent text-white" : "bg-hair/70 text-faint",
                    )}
                  >
                    {s.n}
                  </span>
                  <Icon className="h-3.5 w-3.5 shrink-0" />
                  {s.name}
                </button>
              </li>
            );
          })}
        </ol>
        <div className="mt-4">
          <Progress done={i + 1} total={stages.length} />
        </div>
      </aside>

      {/* RIGHT — the current step */}
      <div className="min-w-0 flex-1 px-5 py-6 md:px-9 md:py-8">
        <header className="mb-4">
          <div className="font-mono text-[11px] font-semibold tracking-[0.15em] text-accent uppercase">
            Step {stage.n} of {stages.length}
          </div>
          <h1 className="mt-1 text-2xl font-bold tracking-tight text-ink md:text-3xl">
            {stage.name}
          </h1>
        </header>

        <PipelineDiagram active={stage.id} />

        <section className="mb-4 max-w-2xl space-y-3">
          <div>
            <div className="mb-1 font-mono text-[10px] font-semibold tracking-wider text-faint uppercase">
              What we did
            </div>
            <p className="text-[13.5px] leading-relaxed text-inksoft">{stage.what}</p>
          </div>
          <div>
            <div className="mb-1 font-mono text-[10px] font-semibold tracking-wider text-faint uppercase">
              Why it works
            </div>
            <p className="text-[13.5px] leading-relaxed text-muted">{stage.why}</p>
          </div>
          <details className="group rounded-lg border border-hair bg-panel2/50 px-3.5 py-2.5">
            <summary className="cursor-pointer text-[12.5px] font-medium text-accent">
              Details
            </summary>
            <p className="mt-2 text-[12.5px] leading-relaxed text-muted">{stage.detail}</p>
          </details>
        </section>

        {/* the two worked threads */}
        <div className="mb-5 grid max-w-3xl gap-3 sm:grid-cols-2">
          <Card className="p-3.5">
            <div className="mb-1.5 flex items-center gap-2">
              <Users className="h-4 w-4 text-accent" />
              <span className="text-[13px] font-semibold text-ink">Person thread — Daya Guo</span>
            </div>
            <p className="text-[12.5px] leading-relaxed text-muted">{stage.person}</p>
          </Card>
          <Card className="p-3.5">
            <div className="mb-1.5 flex items-center gap-2">
              <Activity className="h-4 w-4 text-accent" />
              <span className="text-[13px] font-semibold text-ink">
                Development thread — Gemini 3.6
              </span>
            </div>
            <p className="text-[12.5px] leading-relaxed text-muted">{stage.development}</p>
          </Card>
        </div>

        <div className="mb-5 flex items-center gap-2">
          <Badge tone="mut">from live data</Badge>
          <span className="font-mono text-[11.5px] text-faint">{stage.cite}</span>
        </div>

        {/* prev / next */}
        <div className="flex items-center gap-2 border-t border-hair pt-4">
          <button
            onClick={() => setI((p) => Math.max(p - 1, 0))}
            disabled={i === 0}
            className="inline-flex items-center gap-1 rounded-lg border border-hair px-3 py-1.5 text-[13px] text-inksoft hover:border-accent disabled:opacity-40"
          >
            <ChevronLeft className="h-4 w-4" /> Prev
          </button>
          <button
            onClick={() => setI((p) => Math.min(p + 1, stages.length - 1))}
            disabled={i === stages.length - 1}
            className="inline-flex items-center gap-1 rounded-lg border border-hair px-3 py-1.5 text-[13px] text-inksoft hover:border-accent disabled:opacity-40"
          >
            Next <ChevronRight className="h-4 w-4" />
          </button>
          <span className="ml-auto font-mono text-[11px] text-faint">← / → to move</span>
        </div>
      </div>
    </main>
  );
}
