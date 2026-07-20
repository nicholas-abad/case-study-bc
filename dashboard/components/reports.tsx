"use client";

import { useEffect, useMemo, useState } from "react";
import { AnimatePresence, motion } from "framer-motion";
import { X } from "lucide-react";
import { Badge, Card, SourceLink } from "./ui";
import { cn } from "@/lib/cn";
import type { Movement, MovementsData, PersonaTake } from "@/lib/types";

type Persona = "investment" | "ai_team";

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

export function Reports({ data }: { data: MovementsData }) {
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

  return (
    <>
      <main className="min-w-0 flex-1 px-5 py-6 md:px-9 md:py-8">
        <header className="mb-5">
          <div className="font-mono text-[11px] font-semibold tracking-[0.15em] text-accent uppercase">
            Persona reports · movements
          </div>
          <h1 className="mt-1 text-2xl font-bold tracking-tight text-ink md:text-3xl">
            What&rsquo;s moving in the research
          </h1>
          <p className="mt-1.5 max-w-2xl text-sm text-muted">
            The research families the pipeline surfaced, scored and framed for two audiences.
            Pick a persona, then click any movement to drill into its take, ticker implications,
            and the grounded evidence. People moves, signals, and exposure each have their own view.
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
            {topN} material of {rows.length} scored
            {backtest && " · backtest replay (2023–24), not a live feed"}
          </span>
        </div>

        <div className="space-y-2">
          {rows.map((m) => (
            <MovementRow key={m.cluster_key} m={m} persona={persona} onClick={() => setSel(m)} />
          ))}
        </div>

        <div className="mt-10 border-t border-hair pt-4 font-mono text-[11px] text-faint">
          Snapshot {data.generated_at} · run {data.run_at?.slice(0, 10)} · channel {data.channel} ·
          score/verdict reframe per persona; only the investment view maps tickers
        </div>
      </main>

      <AnimatePresence>
        {sel && <Drawer m={sel} persona={persona} onClose={() => setSel(null)} />}
      </AnimatePresence>
    </>
  );
}
