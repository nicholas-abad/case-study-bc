"use client";

import { useEffect, useMemo, useState } from "react";
import { AnimatePresence, motion } from "framer-motion";
import { ArrowRight, ChevronRight, Download, TrendingDown, TrendingUp, X } from "lucide-react";
import { Badge, Card, SourceLink } from "./ui";
import { ValueChainLine } from "./signals";
import { CompaniesProvider } from "./companies";
import { cn } from "@/lib/cn";
import { MOVER_NOISE_FLOOR } from "@/lib/constants";
import type { ViewKey } from "./shell";
import type {
  ExposureData,
  InsightItem,
  Movement,
  MovementsData,
  MovesData,
  PersonaTake,
  SignalsData,
} from "@/lib/types";

type Persona = "investment" | "ai_team";

function cap(s: string) {
  return s.replace(/\b\w/g, (c) => c.toUpperCase());
}

// Verdict → tone. Investment: watch < thesis-relevant < actionable.
// AI team: ignore < investigate < adopt.
const VERDICT_TONE: Record<string, "ok" | "accent" | "warn" | "mut"> = {
  actionable: "ok",
  adopt: "ok",
  "thesis-relevant": "accent",
  investigate: "accent",
  watch: "warn",
  ignore: "mut",
};

function scoreTone(s: number): "ok" | "accent" | "warn" | "mut" {
  return s >= 4 ? "ok" : s === 3 ? "accent" : s === 2 ? "warn" : "mut";
}

function take(m: Movement, p: Persona): PersonaTake | undefined {
  return m.takes[p];
}

function MovementRow({
  m,
  persona,
  onClick,
}: {
  m: Movement;
  persona: Persona;
  onClick: () => void;
}) {
  const t = take(m, persona);
  const nTickers = m.implications.reduce(
    (n, i) => n + i.tickers.length + i.midlarge_tickers.length,
    0,
  );
  return (
    <button onClick={onClick} className="w-full text-left">
      <Card className="p-3.5 transition-colors hover:border-accent/50">
        <div className="flex items-center gap-3">
          <div className="tnum flex h-8 w-8 shrink-0 items-center justify-center rounded-md bg-hair/50 font-mono text-[13px] font-semibold text-ink">
            {t?.score ?? "—"}
          </div>
          <div className="min-w-0 flex-1">
            <div className="flex flex-wrap items-center gap-2">
              <span className="truncate font-semibold text-ink">{m.name}</span>
              {t && <Badge tone={VERDICT_TONE[t.verdict] ?? "mut"}>{t.verdict}</Badge>}
              {persona === "investment" && nTickers > 0 && (
                <span className="font-mono text-[11px] text-faint">{nTickers} tickers</span>
              )}
            </div>
            <p className="mt-1 line-clamp-1 text-[12.5px] text-muted">{m.summary}</p>
          </div>
        </div>
      </Card>
    </button>
  );
}

function Drawer({
  m,
  persona,
  onClose,
}: {
  m: Movement;
  persona: Persona;
  onClose: () => void;
}) {
  const t = take(m, persona);
  return (
    <>
      <motion.div
        initial={{ opacity: 0 }}
        animate={{ opacity: 1 }}
        exit={{ opacity: 0 }}
        onClick={onClose}
        className="fixed inset-0 z-40 bg-black/30"
      />
      <motion.aside
        initial={{ x: "100%" }}
        animate={{ x: 0 }}
        exit={{ x: "100%" }}
        transition={{ type: "spring", damping: 30, stiffness: 300 }}
        className="fixed top-0 right-0 z-50 flex h-full w-full max-w-lg flex-col overflow-y-auto border-l border-hair bg-panel2 p-6 shadow-2xl"
      >
        <div className="mb-4 flex items-start justify-between gap-3">
          <div>
            <div className="text-lg font-semibold text-ink">{m.name}</div>
            {t && (
              <div className="mt-1 flex flex-wrap items-center gap-1.5">
                <Badge tone={scoreTone(t.score)}>{t.score}/5</Badge>
                <Badge tone={VERDICT_TONE[t.verdict] ?? "mut"}>{t.verdict}</Badge>
                <span className="font-mono text-[11px] text-faint">
                  {persona === "investment" ? "investment" : "AI team"} view
                </span>
              </div>
            )}
          </div>
          <button onClick={onClose} className="rounded-md p-1 text-faint hover:bg-hair/50">
            <X className="h-5 w-5" />
          </button>
        </div>

        <p className="text-[13.5px] text-inksoft">{m.summary}</p>

        {t?.rationale && (
          <div className="mt-4">
            <div className="mb-1 font-mono text-[10.5px] font-semibold tracking-wider text-faint uppercase">
              Why it matters {persona === "investment" ? "for investment" : "for the AI team"}
            </div>
            <p className="text-[13px] text-muted">{t.rationale}</p>
          </div>
        )}

        {persona === "investment" &&
          m.implications.some((i) => i.tickers.length || i.midlarge_tickers.length) && (
            <div className="mt-5">
              <div className="mb-2 font-mono text-[10.5px] font-semibold tracking-wider text-faint uppercase">
                Market implications
              </div>
              <div className="space-y-2.5">
                {m.implications
                  .filter((i) => i.tickers.length || i.midlarge_tickers.length)
                  .map((i, idx) => (
                    <div key={idx} className="rounded-lg border border-hair bg-panel/50 p-3">
                      <div className="flex flex-wrap items-center gap-2 text-[12.5px]">
                        <span className="font-medium text-inksoft">{i.value_accrues}</span>
                        <span className="text-faint">· {i.direction}</span>
                      </div>
                      {i.tickers.length > 0 && (
                        <div className="mt-1.5 flex flex-wrap gap-1.5">
                          {i.tickers.map((tk) => (
                            <Badge key={tk} tone="mut">{tk}</Badge>
                          ))}
                        </div>
                      )}
                      {i.midlarge_tickers.length > 0 && (
                        <div className="mt-1.5">
                          <div className="mb-1 font-mono text-[9.5px] tracking-wider text-faint uppercase">
                            mid/large-growth
                          </div>
                          <div className="flex flex-wrap gap-1.5">
                            {i.midlarge_tickers.map((tk) => (
                              <Badge key={tk} tone="accent">{tk}</Badge>
                            ))}
                          </div>
                        </div>
                      )}
                      <p className="mt-2 text-[12px] text-muted">{i.thesis}</p>
                    </div>
                  ))}
              </div>
            </div>
          )}

        {m.claims.length > 0 && (
          <div className="mt-5">
            <div className="mb-2 font-mono text-[10.5px] font-semibold tracking-wider text-faint uppercase">
              Evidence · grounded claims
            </div>
            <div className="space-y-3">
              {m.claims.slice(0, 6).map((c, idx) => (
                <div key={idx} className="text-[13px]">
                  <div className="flex items-center gap-2">
                    <span className="font-mono text-[9.5px] tracking-wider text-faint uppercase">
                      {c.claim_type}
                    </span>
                  </div>
                  <p className="mt-0.5 text-inksoft">{c.claim_text}</p>
                  {c.span_text && (
                    <blockquote className="mt-1 border-l-2 border-hair pl-3 text-[12px] text-muted italic">
                      {c.span_text}
                    </blockquote>
                  )}
                  {c.title && (
                    <div className="mt-1 flex flex-wrap items-baseline gap-x-2 text-[11px] text-faint">
                      <span>—</span>
                      {c.url ? (
                        <SourceLink href={c.url}>{c.title}</SourceLink>
                      ) : (
                        <span>{c.title}</span>
                      )}
                      {c.date && <span className="font-mono">· {c.date}</span>}
                      {c.paper_id && <span className="font-mono">· arXiv:{c.paper_id}</span>}
                    </div>
                  )}
                </div>
              ))}
            </div>
          </div>
        )}
      </motion.aside>
    </>
  );
}

function SignalCard({
  title,
  onOpen,
  children,
}: {
  title: string;
  onOpen: () => void;
  children: React.ReactNode;
}) {
  return (
    <Card className="flex flex-col p-4">
      <div className="mb-2 flex items-center justify-between">
        <h3 className="text-[14px] font-semibold text-ink">{title}</h3>
        <button
          onClick={onOpen}
          className="inline-flex items-center gap-1 font-mono text-[11px] text-accent hover:underline"
        >
          open <ArrowRight className="h-3 w-3" />
        </button>
      </div>
      <div className="flex-1">{children}</div>
    </Card>
  );
}

function SupportingSignals({
  moves,
  signals,
  exposure,
  nav,
}: {
  moves: MovesData;
  signals: SignalsData;
  exposure: ExposureData;
  nav: (v: ViewKey) => void;
}) {
  const verified = moves.moves.filter((m) => m.status === "verified");
  const rumor = moves.moves.length - verified.length;
  const moved = signals.movers.filter((m) => Math.abs(m.momentum) >= MOVER_NOISE_FLOOR);
  const rising = [...moved].filter((m) => m.momentum > 0).sort((a, b) => b.momentum - a.momentum);
  const falling = [...moved].filter((m) => m.momentum < 0).sort((a, b) => a.momentum - b.momentum);
  const expoTickers = exposure.families.flatMap((f) => f.candidates.map((c) => c.ticker));
  const uniqExpo = Array.from(new Set(expoTickers));

  return (
    <section className="mt-9">
      <div className="mb-1 font-mono text-[10.5px] font-semibold tracking-wider text-faint uppercase">
        Supporting signals
      </div>
      <p className="mb-3 max-w-2xl text-[12.5px] text-muted">
        The evidence layers this report is built on — each has its own view for the full detail.
      </p>
      <div className="grid gap-3 md:grid-cols-3">
        <SignalCard title="People moves" onOpen={() => nav("moves")}>
          <div className="mb-2 flex gap-2">
            <Badge tone="ok">{verified.length} verified</Badge>
            {rumor > 0 && <Badge tone="warn">{rumor} rumor</Badge>}
          </div>
          <ul className="space-y-1 text-[12.5px] text-muted">
            {verified.slice(0, 3).map((m, i) => (
              <li key={i} className="truncate">
                <span className="text-inksoft capitalize">{cap(m.person)}</span> →{" "}
                {cap(m.to_name || m.to_org)}
              </li>
            ))}
          </ul>
        </SignalCard>

        <SignalCard title="Model adoption" onOpen={() => nav("signals")}>
          <ul className="space-y-1.5 text-[12.5px]">
            {rising.slice(0, 2).map((m) => (
              <li key={m.canonical_key} className="flex items-center gap-1.5 text-muted">
                <TrendingUp className="h-3.5 w-3.5 shrink-0 text-ok" />
                <span className="truncate text-inksoft">{m.canonical_key}</span>
                <span className="tnum ml-auto font-mono text-ok">+{m.momentum.toFixed(2)}</span>
              </li>
            ))}
            {falling.slice(0, 2).map((m) => (
              <li key={m.canonical_key} className="flex items-center gap-1.5 text-muted">
                <TrendingDown className="h-3.5 w-3.5 shrink-0 text-crit" />
                <span className="truncate text-inksoft">{m.canonical_key}</span>
                <span className="tnum ml-auto font-mono text-crit">{m.momentum.toFixed(2)}</span>
              </li>
            ))}
          </ul>
        </SignalCard>

        <SignalCard title="Exposure candidates" onOpen={() => nav("exposure")}>
          <div className="mb-2 text-[12.5px] text-muted">
            {uniqExpo.length} companies across {exposure.families.length} families
          </div>
          <div className="flex flex-wrap gap-1.5">
            {uniqExpo.slice(0, 8).map((t) => (
              <Badge key={t} tone="accent">{t}</Badge>
            ))}
          </div>
        </SignalCard>
      </div>
    </section>
  );
}

// the materiality-score recipe (mirrors registry/insight_scoring WEIGHTS) — so the
// expanded item can explain WHY it scored what it did, per signal, not a bare number.
const MAT: Record<string, { w: number; label: string; gloss: string }> = {
  engagement: { w: 0.35, label: "engagement", gloss: "likes vs the handle's own median (neutral 0.5 for a card, which has no engagement signal)" },
  recency: { w: 0.3, label: "recency", gloss: "half-life decay on the event date — fresher scores higher" },
  authority: { w: 0.2, label: "authority", gloss: "source tier — a lab card outranks an org X post, which outranks a personal post" },
  corroboration: { w: 0.15, label: "corroboration", gloss: "how many independent sources carry it (saturates ~3)" },
};

function aiTeamTakeaway(kind: string): string {
  if (["capability", "benchmark", "architecture", "efficiency"].includes(kind))
    return "Adopt / investigate — evaluate this against the current stack.";
  if (kind === "release") return "Investigate — a shipped capability; assess whether to adopt.";
  if (kind === "safety") return "Investigate — safety / evaluation-relevant.";
  return "Situational awareness — no direct action.";
}

// A recent-developments item that expands on click to show the CITED source, WHY
// it got its score (per-signal), and WHAT TO DO (per persona). Actionable + cited.
function LeadItem({ i, persona }: { i: InsightItem; persona: Persona }) {
  const [open, setOpen] = useState(false);
  const bd = i.breakdown ?? {};
  const mat = i.materiality?.[persona];
  return (
    <div
      className={cn(
        "rounded-lg border bg-panel transition-all",
        open ? "border-accent/60 shadow-md ring-1 ring-accent/20" : "border-hair",
      )}
    >
      <button onClick={() => setOpen((v) => !v)} className="w-full p-3 text-left">
        <div className="flex flex-wrap items-center gap-2">
          <ChevronRight
            className={cn("h-3.5 w-3.5 shrink-0 text-faint transition-transform", open && "rotate-90")}
            aria-hidden
          />
          <Badge tone="accent">{i.lab_name}</Badge>
          <span className="font-mono text-[10px] text-faint uppercase">{i.kind}</span>
          {i.event_date && <span className="font-mono text-[11px] text-faint">{i.event_date}</span>}
          {/* cross-vendor materiality verdict (Option B) — the judged "what to do" */}
          {mat && <Badge tone={VERDICT_TONE[mat.verdict] ?? "mut"}>{mat.verdict}</Badge>}
          {mat?.contested && <Badge tone="warn">contested</Badge>}
          <span className="ml-auto tnum font-mono text-[11px] text-muted">{i.score.toFixed(2)}</span>
        </div>
        <p className="mt-1.5 text-[13px] text-inksoft">{i.summary}</p>
      </button>
      {persona === "investment" && (
        <div className="px-3 pb-2">
          <ValueChainLine i={i} showTickers />
        </div>
      )}
      <AnimatePresence initial={false}>
        {open && (
          <motion.div
            key="detail"
            initial={{ opacity: 0, height: 0 }}
            animate={{ opacity: 1, height: "auto" }}
            exit={{ opacity: 0, height: 0 }}
            transition={{ duration: 0.22, ease: "easeOut" }}
            className="overflow-hidden"
          >
            <div className="space-y-3.5 border-t-2 border-accent/40 bg-panel2/60 px-3 py-3.5">
          <div>
            <div className="mb-1 font-mono text-[10px] font-semibold tracking-wider text-faint uppercase">
              Source (the cited evidence)
            </div>
            {i.quote && (
              <blockquote className="border-l-2 border-hair pl-3 text-[12.5px] text-muted italic">
                {i.quote}
              </blockquote>
            )}
            <div className="mt-1.5 flex flex-wrap items-center gap-2 font-mono text-[11px] text-faint">
              <Badge tone="mut">{i.source_tier}</Badge>
              {i.corroboration > 1 && <span>{i.corroboration} sources</span>}
              {i.source_url && <SourceLink href={i.source_url}>source</SourceLink>}
            </div>
          </div>
          <div>
            <div className="mb-1.5 font-mono text-[10px] font-semibold tracking-wider text-faint uppercase">
              Why this score ({i.score.toFixed(2)})
            </div>
            <div className="space-y-1.5">
              {(["engagement", "recency", "authority", "corroboration"] as const).map((k) => {
                const m = MAT[k];
                const v = bd[k] ?? 0;
                const frac = Math.max(0, Math.min(1, v / m.w));
                return (
                  <div key={k}>
                    <div className="flex items-baseline justify-between gap-2 text-[11.5px]">
                      <span className="text-inksoft">
                        {m.label} <span className="text-faint">· {m.gloss}</span>
                      </span>
                      <span className="tnum shrink-0 font-mono text-muted">
                        {v.toFixed(2)}/{m.w.toFixed(2)}
                      </span>
                    </div>
                    <div className="mt-0.5 h-1.5 overflow-hidden rounded-full bg-hair/60">
                      <div className="h-full rounded-full bg-accent" style={{ width: `${frac * 100}%` }} />
                    </div>
                  </div>
                );
              })}
              {typeof bd.confidence_mult === "number" && bd.confidence_mult !== 1 && (
                <p className="text-[11px] text-faint">
                  × {bd.confidence_mult.toFixed(2)} confidence multiplier (source-confidence penalty)
                </p>
              )}
            </div>
          </div>
          <div>
            <div className="mb-1 font-mono text-[10px] font-semibold tracking-wider text-faint uppercase">
              What to do{mat ? ` — why it's “${mat.verdict}”` : ""}
            </div>
            {mat ? (
              // The cross-vendor judgment (Option B): the exact question asked and
              // BOTH judges' verbatim answers, then a concord/contested marker. A
              // contested item is flagged, never asserted.
              <div className="space-y-2">
                <p className="text-[11.5px] text-faint italic">Asked both judges: {mat.question}</p>
                {mat.verdicts.map((v) => (
                  <div key={v.vendor} className="rounded-md border border-hair bg-panel2/50 p-2">
                    <div className="flex flex-wrap items-center gap-1.5">
                      <span className="font-mono text-[10px] text-faint uppercase">{v.vendor}</span>
                      <Badge tone={VERDICT_TONE[v.verdict] ?? "mut"}>{v.verdict}</Badge>
                      <span className="tnum font-mono text-[11px] text-muted">{v.score}/5</span>
                    </div>
                    <p className="mt-1 text-[12px] text-muted">{v.rationale}</p>
                  </div>
                ))}
                {mat.contested ? (
                  <p className="text-[12px] text-warn">
                    ⚠ Contested — the judges disagree by a wide margin (
                    {mat.verdicts.map((v) => v.verdict).join(" vs ")}). Flagged for review;
                    shown at the conservative call ({mat.verdict}), not asserted.
                  </p>
                ) : mat.agree ? (
                  <p className="text-[12px] text-ok">✓ Both judges agree: {mat.verdict}.</p>
                ) : mat.verdicts.length > 1 ? (
                  <p className="text-[12px] text-muted">
                    ~ Judges differ by one notch (
                    {mat.verdicts.map((v) => v.verdict).join(" vs ")}); shown at the
                    conservative call ({mat.verdict}).
                  </p>
                ) : null}
                {persona === "investment" &&
                  i.value_chain &&
                  (i.value_chain.midlarge.length || i.value_chain.near.length) && (
                    <p className="text-[12px] text-muted">
                      Tradeable read: the value chain above ({i.value_chain.family_name}) — the
                      non-obvious mid-cap beneficiary, not the mega-cap lab.
                    </p>
                  )}
              </div>
            ) : (
              <p className="text-[12.5px] text-muted">
                {persona === "investment"
                  ? i.value_chain && (i.value_chain.midlarge.length || i.value_chain.near.length)
                    ? `The tradeable read is the value chain above (${i.value_chain.family_name}) — the non-obvious mid-cap beneficiary, not the mega-cap lab.`
                    : "No distinct value-chain edge — product/packaging, not a compute shift. Watch, don't trade."
                  : aiTeamTakeaway(i.kind)}
              </p>
            )}
          </div>
            </div>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}

export function Reports({
  data,
  moves,
  signals,
  exposure,
  nav,
}: {
  data: MovementsData;
  moves: MovesData;
  signals: SignalsData;
  exposure: ExposureData;
  nav: (v: ViewKey) => void;
}) {
  const [persona, setPersona] = useState<Persona>("investment");
  const [sel, setSel] = useState<Movement | null>(null);

  useEffect(() => {
    if (!sel) return;
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && setSel(null);
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [sel]);

  const rows = useMemo(() => {
    return [...data.movements]
      .filter((m) => take(m, persona))
      .sort((a, b) => (take(b, persona)?.score ?? 0) - (take(a, persona)?.score ?? 0));
  }, [data.movements, persona]);

  const topN = rows.filter((m) => (take(m, persona)?.score ?? 0) >= 3).length;
  const backtest = data.channel === "s2";
  const [showAppendix, setShowAppendix] = useState(false);
  const lead = signals.lead?.[persona] ?? [];

  return (
    <CompaniesProvider companies={signals.companies}>
      <main className="min-w-0 flex-1 px-5 py-6 md:px-9 md:py-8">
        <header className="mb-5">
          <div className="font-mono text-[11px] font-semibold tracking-[0.15em] text-accent uppercase">
            Persona reports · current window first
          </div>
          <h1 className="mt-1 text-2xl font-bold tracking-tight text-ink md:text-3xl">
            The report, as a reader gets it
          </h1>
          <p className="mt-1.5 max-w-2xl text-sm text-muted">
            Mirrors the delivered markdown reports: the <b className="text-inksoft">last-90-day
            lead</b> opens (dated, quote-grounded, persona-selected), people moves and adoption
            follow, and the 2023–24 citation-burst movement analysis is preserved as a{" "}
            <b className="text-inksoft">methodology appendix</b> at the end.
          </p>
        </header>

        <div className="mb-5 flex flex-wrap items-center gap-3">
          <div className="inline-flex rounded-lg border border-hair p-0.5">
            {(["investment", "ai_team"] as const).map((p) => (
              <button
                key={p}
                onClick={() => setPersona(p)}
                className={cn(
                  "rounded-md px-3.5 py-1.5 text-sm font-medium",
                  persona === p ? "bg-accentsoft text-accent" : "text-muted hover:text-ink",
                )}
              >
                {p === "investment" ? "Investment" : "AI team"}
              </button>
            ))}
          </div>
          <span className="text-[12.5px] text-faint">
            lead: {lead.length} shown of {signals.lead_pool_size ?? signals.insights.length}{" "}
            quality-gated
          </span>
          {/* Download the exact rendered PDF of the currently-viewed persona report
              (served from dashboard/public/reports/; regenerate with `just report-pdf`). */}
          <a
            href={`/reports/${persona}.pdf`}
            download
            className="ml-auto inline-flex items-center gap-1.5 rounded-lg border border-hair px-3 py-1.5 text-[13px] font-medium text-inksoft hover:border-accent hover:text-accent"
          >
            <Download className="h-3.5 w-3.5" />
            Download PDF
          </a>
        </div>

        {/* the lead — identical selection to the rendered reports */}
        <section className="mb-2">
          <h2 className="mb-1.5 text-[15px] font-semibold text-ink">
            Recent developments — last 90 days
          </h2>
          {/* Plain-language explainer: this section assumes NO prior knowledge of
              the project. Covers what the list is, the two lenses, how to read a
              card, what the verdict rungs mean, the two-judge/Contested method, and
              what the "value chain" is + why it's the actual tradeable read. */}
          <div className="mb-3 space-y-2 rounded-lg border border-hair bg-panel2/50 p-3 text-[12.5px] leading-relaxed text-muted">
            <p>
              <span className="font-semibold text-inksoft">What this is.</span> Everything
              notable the AI labs we track shipped or announced in the last 90 days — model
              launches, benchmarks, efficiency wins, corporate moves — most decision-relevant
              first. The <span className="font-medium text-inksoft">Investment</span> /{" "}
              <span className="font-medium text-inksoft">AI team</span> toggle reads the same
              events through two lenses: “what does this mean for our positions?” vs. “what
              should we adopt or investigate?” Click any item for the exact source we quoted,
              a breakdown of <span className="font-medium text-inksoft">why it scored what it
              did</span>, and a <span className="font-medium text-inksoft">“What to do.”</span>
            </p>
            <p>
              <span className="font-semibold text-inksoft">What the verdicts mean.</span> Each
              item is rated 1–5 on a three-rung ladder.{" "}
              {persona === "investment" ? (
                <>
                  <span className="font-medium text-inksoft">Watch</span> = note it, no clear
                  path to any public company yet;{" "}
                  <span className="font-medium text-inksoft">Thesis-relevant</span> = it
                  measurably strengthens or weakens a view we already hold;{" "}
                  <span className="font-medium text-inksoft">Actionable</span> = it directly
                  moves demand or margins for a company you can name, enough that a PM should
                  act now (not just track it).
                </>
              ) : (
                <>
                  <span className="font-medium text-inksoft">Ignore</span> = not relevant to
                  our tooling;{" "}
                  <span className="font-medium text-inksoft">Investigate</span> = real but
                  immature — worth a look, not a commitment;{" "}
                  <span className="font-medium text-inksoft">Adopt</span> = usable now (code or
                  API shipped) with a clear win for what we build.
                </>
              )}
            </p>
            <p>
              <span className="font-semibold text-inksoft">Judged twice.</span> Every verdict
              is decided independently by two AI models from different companies (Anthropic’s
              Claude and OpenAI). When they land close we show the shared call; when they{" "}
              <span className="font-medium text-warn">disagree by a lot</span> we mark it{" "}
              <span className="font-medium text-warn">Contested</span> and show{" "}
              <em>both</em> answers rather than pick one — you always see the disagreement,
              never a laundered single opinion.
            </p>
            {persona === "investment" && (
              <p>
                <span className="font-semibold text-inksoft">What “value chain” means.</span>{" "}
                Frontier AI is a stack of suppliers: labs train models on rented{" "}
                <span className="text-inksoft">cloud compute</span>, which runs on{" "}
                <span className="text-inksoft">chips</span>, which need fast{" "}
                <span className="text-inksoft">memory + networking</span>, housed in data
                centers that need <span className="text-inksoft">power + cooling</span>, built
                with specialized <span className="text-inksoft">equipment</span>. Each layer is
                where some of the money lands. The obvious trade — “buy the lab” — is almost
                always a mega-cap the whole market already owns, so the news is already in the
                price. The <span className="font-medium text-inksoft">value chain →</span> line
                on a card instead points one or two layers <em>down</em> to the non-obvious,
                often mid-sized company that actually benefits from <em>this specific</em>{" "}
                development — the part that isn’t priced in yet. That name is the tradeable
                read; the mega-cap lab is not.
              </p>
            )}
          </div>
          <div className="space-y-2">
            {lead.map((i, idx) => (
              <LeadItem key={`${i.lab_key}-${idx}`} i={i} persona={persona} />
            ))}
          </div>
        </section>

        <SupportingSignals moves={moves} signals={signals} exposure={exposure} nav={nav} />

        {/* the demoted movements — the methodology appendix, collapsed by default */}
        <section className="mt-9">
          <button
            onClick={() => setShowAppendix((v) => !v)}
            aria-expanded={showAppendix}
            className="flex w-full items-center gap-2 rounded-lg border border-hair bg-panel2 px-4 py-3 text-left"
          >
            <span className="text-[14px] font-semibold text-ink">
              Appendix — movements (citation-burst detector)
            </span>
            <span className="text-[12px] text-faint">
              {topN} material of {rows.length} scored
              {backtest && " · backtest replay (2023–24), not a live feed"}
            </span>
            <span className="ml-auto font-mono text-[11px] text-accent">
              {showAppendix ? "collapse" : "expand"}
            </span>
          </button>
          {showAppendix && (
            <div className="mt-3 space-y-2">
              {rows.map((m) => (
                <MovementRow key={m.cluster_key} m={m} persona={persona} onClick={() => setSel(m)} />
              ))}
            </div>
          )}
        </section>

        <div className="mt-10 border-t border-hair pt-4 font-mono text-[11px] text-faint">
          Snapshot {data.generated_at} · run {data.run_at?.slice(0, 10)} · channel {data.channel} ·
          score/verdict reframe per persona; only the investment view maps tickers
        </div>
      </main>

      <AnimatePresence>
        {sel && <Drawer m={sel} persona={persona} onClose={() => setSel(null)} />}
      </AnimatePresence>
    </CompaniesProvider>
  );
}
