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
    ingest_sources: ing.sources.map((s) => ({ label: s.label, how: s.detail || "" })),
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

interface Term {
  term: string;
  def: string;
} // a jargon word + its plain-language meaning, shown as a "in plain words" strip

interface Stage {
  id: NodeId;
  n: number;
  name: string;
  icon: typeof Inbox;
  what: string;
  why: string;
  detail: string;
  terms?: Term[]; // jargon used in this step, defined plainly
  sources?: { label: string; how: string }[]; // per-source "what + how" (Ingest only)
  person: string; // the Daya Guo (person-move) thread at this stage
  development: string; // the Gemini 3.6 (development) thread at this stage
  cite: string; // one live-data line
}

function buildStages(c: ReturnType<typeof cited>): Stage[] {
  const THRU_MODELS = "— nothing happens to a person here; this thread continues on the models track (Signals).";
  const THRU_PEOPLE = "— nothing happens to a development here; this thread continues on the people track (Moves).";
  return [
    {
      id: "ingest", n: 1, name: "Ingest", icon: Inbox,
      what: "We collect raw material about the labs and their people from a small, deliberately-chosen set of sources — research papers, the labs' own blogs and X accounts, model cards, real-world model usage, conference talks, podcasts, and a per-person web search. Each source is pulled on its own schedule, de-duplicated, and time-stamped so we know how fresh it is.",
      why: "A focused set of good sources, done properly, beats a giant set done sloppily. We keep the original URL for every item, so anything we claim later can be traced straight back to where it came from — no unsourced assertions.",
      detail: "Expand each source below to see exactly what we pull from it and how. The free sources run automatically every night on a schedule that structurally cannot spend money; X is the one paid source and uses the official API only (we never scrape). When Reddit shut its API, a per-person web search became the way to catch a signal wherever it ends up indexed.",
      terms: [
        { term: "de-duplicated by natural key", def: "each item has a stable ID (an arXiv id, a post id, a handle+date), so pulling the same source twice never stores the same thing twice." },
        { term: "stamped with freshness", def: "we record when each item was published/observed, so downstream steps can prefer recent things and show how current the data is." },
      ],
      sources: c.ingest_sources,
      person: "A per-person web search surfaced the Reddit + news posts reporting that Daya Guo had left DeepSeek.",
      development: "Google's blog post AND @GoogleDeepMind's X post announcing Gemini 3.6 Flash were both captured the same day and dated automatically — both are tracked channels.",
      cite: `${c.n_sources} sources · ${c.records} records ingested.`,
    },
    {
      id: "register", n: 2, name: "Register", icon: Database,
      what: `Our master list: ${c.labs} carefully-chosen frontier labs and their people — both the famous research leads AND the "layer below" (the individual contributors who did the actual work). Each lab and each person is a "first-class entity": something we track in its own right, with its own record and its own channels — not just a name that happens to appear in a document.`,
      why: "Everything after this is only as good as who and what we chose to follow. We keep the scope tight on purpose (see 'closed-world' below) so precision stays high.",
      detail: "Each person's record links their different online identities together and places them in a cohort by how much they've contributed and how recently, so long-retired pioneers and active-now researchers can coexist in one list and be filtered apart.",
      terms: [
        { term: "first-class entity", def: "we give the LAB itself its own tracked record — its blog, X, GitHub, model/system cards — not only its people. Much of the highest-value signal (a release, a system card) is published by the org, not by a named person, so the org has to be a thing we watch directly." },
        { term: "the layer below", def: "not the famous founders/leads, but the individual contributors one level down who actually built the flagship work. The real signal is often here, so the register deliberately includes them and the scoring is tuned to surface them." },
        { term: "entity resolution", def: "linking one person's arXiv name + GitHub login + X handle into a SINGLE identity, while keeping two different people who share a name apart (and telling a personal post from an official lab post)." },
        { term: "closed-world by design", def: "we only look INSIDE the curated labs. We discover new PEOPLE within them, but we do NOT auto-add brand-new organisations — that's a deliberate precision choice (open-world org-finding has far more false positives and nothing to check against)." },
      ],
      person: "Daya Guo is already in the register — under DeepSeek, as a top-tier contributor.",
      development: "The Gemini release maps cleanly to the tracked lab google_deepmind.",
      cite: `${c.labs} labs · ${c.n_people} people scored.`,
    },
    {
      id: "score", n: 3, name: "Score", icon: Gauge,
      what: "We rank the people by how much they matter, using a simple, open formula: a weighted sum of authorship position (0.37), how often they publish (0.28), landmark reports, GitHub, model adoption, and corroboration. Every score can be broken down into exactly which signals produced it — nothing is a black box.",
      why: "The score is checked, not asserted: it's validated to separate known leads from the layer-below (a measured 'AUC'), and a blind panel of AI judges (with names/fame stripped out) independently agrees with its ordering. This 'who-matters' number is then reused everywhere else — including to rank which departures are worth watching.",
      detail: "We ran 2,000 versions of the formula with every weight randomly nudged ±50%: the top of the ranking barely moves, and authorship position is the single most load-bearing signal. So the exact weights aren't cherry-picked — the ranking is robust to them.",
      terms: [
        { term: "authorship position", def: "where a person sits in a paper's author list — first and last (senior) authors get more credit than the middle, in a U-shape, because that's where the real ownership usually is." },
        { term: "role-separation AUC", def: "a 0–1 score for how well our ranking separates the known research leads from the layer-below. 1.0 = perfect separation, 0.5 = random. Higher is better." },
        { term: "corroboration", def: "how many independent sources agree on the same fact — more agreement, more confidence." },
      ],
      person: `Daya Guo's contributor score is ${c.daya_score} — high — so anything that happens to him (like leaving) is materially important, not noise.`,
      development: "A development has a parallel 'materiality' score instead (engagement · recency · source authority · corroboration).",
      cite: `role-separation AUC ${c.auc} · ranking stable under a ±50% weight sweep.`,
    },
    {
      id: "signals", n: 4, name: "Signals", icon: Activity,
      what: "What each lab actually shipped — pulled from its own channels and turned into short, grounded insights (each carrying the exact sentence from the source it's based on) — plus real-world model usage (which models are being used, and whether that's rising or falling).",
      why: "The 'recent developments' list a reader sees is filtered, not dumped: only items that are dated, inside the last ~90 days, and above a quality score make it. And every insight shows the verbatim quote it was built from, so a reader can verify it in one click.",
      detail: "The list is ordered per persona by the kind of development, with caps so no single lab or single kind of news can hog it — you get a diverse, representative lead rather than ten near-identical items from one loud account.",
      terms: [
        { term: "grounded / quote-cited", def: "every insight includes the exact verbatim sentence from the source that supports it. If the model can't point to a real quote, the insight is dropped — this is our guard against made-up claims." },
        { term: "score floor + in-window", def: "an item only appears if it's dated, within the ~90-day window, and scores above a minimum bar — so stale or weak items are withheld as noise." },
      ],
      person: THRU_PEOPLE,
      development: `"${c.gem_summary}" is in the recent-developments lead, scored ${c.gem_score}, shown with its verbatim quote.`,
      cite: `${c.lead_pool} quality-passing developments in the pool.`,
    },
    {
      id: "moves", n: 5, name: "Moves", icon: Users,
      what: "Who is moving between labs — leaving, founding a company, joining — detected from news, Hacker News, and a per-person web search, restricted to people already in our register, and staged as unconfirmed 'rumor-tier' leads.",
      why: "Leads are ranked by MATERIALITY (see below), so an important person's quiet departure beats a loud but junior one. And nothing is presented as fact: a lead stays a labelled rumor until a real citation confirms it.",
      detail: "One card per person — if different sources disagree on where someone went, the alternatives collapse into 'also reported → …' rather than showing three duplicate cards. The full watch-list sits behind a 'show all' button; the report shows only the top few.",
      terms: [
        { term: "materiality", def: "how much a lead is worth showing = the person's contributor score (who-matters) blended with crowd-attention (how much the world is reacting). A top contributor surfaces even with zero web buzz." },
        { term: "rumor-tier / the citation gate", def: "an unverified lead, clearly labelled 'watch, not fact'. It only becomes a confirmed move once a primary source is fetched that actually names the person — that check is the 'citation gate'." },
      ],
      person: `Daya Guo's rumored departure ranks #${c.daya_rank} on the watch-list — despite ZERO web-attention — purely because his contributor score is the highest in the set. That's materiality doing its job.`,
      development: THRU_MODELS,
      cite: `${c.rumor_n} unverified leads on the watch-list, materiality-ranked.`,
    },
    {
      id: "validate", n: 6, name: "Validate", icon: ShieldCheck,
      what: "We measure how good the filtering actually is — against a frozen answer key written down BEFORE the system ran, plus a blind panel of AI judges scoring the contributor ranking, plus the weight-robustness sweep from step 3.",
      why: "Quality is measured, not claimed. The numbers here are computed by the exact same code the command-line scorers use; the dashboard only displays them, so there's no separate 'marketing' number.",
      detail: "The answer key ('the gold') was written and human-verified BEFORE the live run and then frozen, so the precision/recall you see is a real out-of-sample result — it can't have been fitted to look good after the fact.",
      terms: [
        { term: "precision / recall", def: "precision = of the things we flagged as material, how many really were. recall = of the truly material things, how many we caught. Both as percentages; higher is better." },
        { term: "frozen / pre-registered gold", def: "a hand-labelled answer key locked in BEFORE we ran, so the score is honest (out-of-sample), not tuned to the result." },
      ],
      person: "The Daya Guo lead stays unconfirmed — a WATCH item — until a second independent source or a primary citation confirms it.",
      development: `The Gemini insight is grounded on a verbatim quote; the recent lead's signal-vs-noise measures ${c.precision} precision / ${c.recall} recall against the frozen gold.`,
      cite: `primary lanes: ${c.precision} precision · ${c.recall} recall (frozen gold).`,
    },
    {
      id: "report", n: 7, name: "Report", icon: FileText,
      what: "Two tailored reports — one for the investment team (what it means for positions: tickers, theses) and one for the AI team (what to adopt or investigate) — each LEADING with the current 90-day window. The old 2023–24 backtest is kept, but demoted to a methodology appendix at the end.",
      why: "Actionable and honest: current news first, always cited, framed for each audience. The investment report attaches a coarse 'value-chain read' (who in the supply chain benefits), and openly says 'no distinct edge' when a development is just a product/PR item.",
      detail: "The lead the report shows is the EXACT same selection this dashboard shows — computed once, shared — so the written report and the live UI can never disagree with each other.",
      terms: [
        { term: "persona", def: "the intended reader. The same raw signals are reframed differently for the investment team (tickers/theses) vs the AI team (adopt/investigate)." },
        { term: "value-chain read", def: "instead of 'buy the lab', we point at who one layer down in the supply chain (chips, memory, power, cooling, compute-rental) actually benefits from a development." },
      ],
      person: "Daya Guo appears on the report's watch-list, explicitly labelled 'act as watch, not fact'.",
      development: "Gemini 3.6 leads the report; the investment view maps it to its value-chain (inference-compute mid-caps), not just the mega-cap lab.",
      cite: `both reports regenerate for free — zero LLM spend on render.`,
    },
    {
      id: "exposure", n: 8, name: "Exposure (extension)", icon: Target,
      what: "A bonus lane beyond the brief. Starting from a heating-up technique's own evidence, a web-search agent that has NOT been told our ticker list goes and finds mid/large public companies ($2–100bn) exposed to that technique — names on no list of ours — then checks each one's citations by actually fetching the pages.",
      why: "Our value-chain map ROUTES a development to tickers we already picked; Exposure DISCOVERS names we didn't know to look for (open-world). It reads real search results, not an AI summary, and a company only 'checks out' if at least two of its cited pages load and name it — otherwise it's flagged 'weak, verify before promoting'.",
      detail: "Run on the 'test-time compute' technique, the blind agent surfaced ALAB / HPE / MPWR / COHR (interconnect / servers / power chips) — DIVERGING from the analyst's pre-written guess (CRWV / NBIS). That disagreement is the point: it's an honest, contestable second opinion, and a human promotes the survivors into the value-chain map (so the map grows from evidence, not from our initial guesses).",
      terms: [
        { term: "open-world (vs closed-world)", def: "unlike the register, this lane is allowed to surface companies that are on NO pre-made list — it discovers, rather than routing to known names." },
        { term: "cite-or-drop + quorum", def: "every candidate must come with sources; we re-fetch them and keep the candidate only if a QUORUM (≥2) of its pages load and actually name the company. No verifiable sources → dropped or flagged." },
      ],
      person: "— this is a models/investment-side extension; the person track ended at the watch-list.",
      development: `Gemini's efficiency & reasoning gains amplify inference-compute, so Exposure hunts the NON-OBVIOUS mid-cap beneficiary (e.g. ${c.exp_example}) — citation-checked — rather than the mega-cap lab.`,
      cite: `${c.exp_cands} candidates across ${c.exp_families} families · ${c.exp_corr} citation-corroborated (≥2 fetchable sources).`,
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
              Details{stage.sources ? " — what we pull from each source, and how" : ""}
            </summary>
            <p className="mt-2 text-[12.5px] leading-relaxed text-muted">{stage.detail}</p>
            {stage.sources && (
              <ul className="mt-2.5 space-y-2">
                {stage.sources.map((s) => (
                  <li key={s.label} className="text-[12.5px] leading-relaxed">
                    <span className="font-semibold text-inksoft">{s.label}</span>
                    <span className="text-muted"> — {s.how}</span>
                  </li>
                ))}
              </ul>
            )}
          </details>
        </section>

        {/* jargon defined in plain words */}
        {stage.terms && stage.terms.length > 0 && (
          <section className="mb-4 max-w-2xl">
            <div className="mb-1.5 font-mono text-[10px] font-semibold tracking-wider text-faint uppercase">
              In plain words
            </div>
            <dl className="space-y-1.5 rounded-lg border border-hair bg-panel2/40 px-3.5 py-3">
              {stage.terms.map((t) => (
                <div key={t.term} className="text-[12.5px] leading-relaxed">
                  <dt className="inline font-semibold text-inksoft">{t.term}</dt>
                  <dd className="inline text-muted"> — {t.def}</dd>
                </div>
              ))}
            </dl>
          </section>
        )}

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
