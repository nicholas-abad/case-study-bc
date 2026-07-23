"use client";

// Ticker → company reference, surfaced on click. A reader who doesn't recognize a
// symbol (VRT, MOD, …) clicks the badge and sees the company NAME, exchange, a
// one-line description of what it does + which layer of the AI stack it sits in,
// and — where the Exposure lane measured it — a dated market cap, segment, and
// sources. Implemented as a small context so any TickerBadge anywhere can open the
// shared popover without threading the companies map through every component.

import { createContext, useContext, useState } from "react";
import { AnimatePresence, motion } from "framer-motion";
import { X } from "lucide-react";
import { Badge, SourceLink } from "./ui";
import type { CompanyInfo } from "@/lib/types";

type Tone = "ok" | "warn" | "crit" | "mut" | "accent";

type Ctx = {
  companies: Record<string, CompanyInfo>;
  open: (ticker: string) => void;
};
const CompaniesContext = createContext<Ctx>({ companies: {}, open: () => {} });

export function CompaniesProvider({
  companies,
  children,
}: {
  companies?: Record<string, CompanyInfo>;
  children: React.ReactNode;
}) {
  const map = companies ?? {};
  const [sel, setSel] = useState<string | null>(null);
  const c = sel ? map[sel] : null;
  return (
    <CompaniesContext.Provider value={{ companies: map, open: setSel }}>
      {children}
      <AnimatePresence>
        {c && (
          <>
            <motion.div
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              exit={{ opacity: 0 }}
              onClick={() => setSel(null)}
              className="fixed inset-0 z-50 bg-black/40"
            />
            <motion.div
              initial={{ opacity: 0, scale: 0.96, y: 8 }}
              animate={{ opacity: 1, scale: 1, y: 0 }}
              exit={{ opacity: 0, scale: 0.96, y: 8 }}
              transition={{ type: "spring", damping: 26, stiffness: 320 }}
              role="dialog"
              aria-modal="true"
              className="fixed top-1/2 left-1/2 z-50 w-[min(92vw,26rem)] -translate-x-1/2 -translate-y-1/2 rounded-xl border border-hair bg-panel2 p-5 shadow-2xl"
            >
              <div className="flex items-start justify-between gap-3">
                <div>
                  <div className="flex items-center gap-2">
                    <span className="font-mono text-[13px] font-semibold text-accent">{c.ticker}</span>
                    {c.exchange && (
                      <span className="font-mono text-[10.5px] text-faint">{c.exchange}</span>
                    )}
                  </div>
                  <div className="mt-0.5 text-[15px] font-semibold text-ink">{c.name}</div>
                </div>
                <button
                  onClick={() => setSel(null)}
                  className="rounded-md p-1 text-faint hover:bg-hair/50"
                  aria-label="Close"
                >
                  <X className="h-4.5 w-4.5" />
                </button>
              </div>

              {c.note && <p className="mt-3 text-[13px] leading-relaxed text-muted">{c.note}</p>}

              {(typeof c.market_cap_usd_bn === "number" || c.exposed_segment) && (
                <div className="mt-3 space-y-1.5 rounded-lg border border-hair bg-panel/50 p-3 text-[12.5px]">
                  {typeof c.market_cap_usd_bn === "number" && (
                    <div className="flex items-baseline justify-between gap-2">
                      <span className="text-faint">Market cap</span>
                      <span className="tnum font-mono text-inksoft">
                        ${c.market_cap_usd_bn.toFixed(1)}bn
                        {c.cap_as_of && (
                          <span className="ml-1 text-faint">· as of {c.cap_as_of}</span>
                        )}
                      </span>
                    </div>
                  )}
                  {c.exposed_segment && (
                    <div className="flex items-baseline justify-between gap-2">
                      <span className="shrink-0 text-faint">Exposed segment</span>
                      <span className="text-right text-inksoft">{c.exposed_segment}</span>
                    </div>
                  )}
                </div>
              )}

              {c.source_urls && c.source_urls.length > 0 && (
                <div className="mt-3">
                  <div className="mb-1 font-mono text-[10px] font-semibold tracking-wider text-faint uppercase">
                    Sources
                  </div>
                  <div className="flex flex-col gap-1">
                    {c.source_urls.slice(0, 4).map((u, idx) => (
                      <SourceLink key={idx} href={u}>
                        {new URL(u).hostname.replace(/^www\./, "")}
                      </SourceLink>
                    ))}
                  </div>
                </div>
              )}

              <p className="mt-3 border-t border-hair pt-2 text-[10.5px] text-faint">
                Reference only — not investment advice. Names/exchanges are static; any market
                cap is a dated snapshot from the discovery lane.
              </p>
            </motion.div>
          </>
        )}
      </AnimatePresence>
    </CompaniesContext.Provider>
  );
}

// A ticker badge. If we know the company it's a button that opens the popover
// (with a dotted underline affordance); otherwise it renders as a plain badge.
export function TickerBadge({ ticker, tone = "mut" }: { ticker: string; tone?: Tone }) {
  const { companies, open } = useContext(CompaniesContext);
  const known = Boolean(companies[ticker]);
  if (!known) return <Badge tone={tone}>{ticker}</Badge>;
  return (
    <button
      type="button"
      onClick={(e) => {
        e.stopPropagation();
        open(ticker);
      }}
      title={`${companies[ticker].name} — click for details`}
      className="rounded-md focus:outline-none focus-visible:ring-2 focus-visible:ring-accent/60"
    >
      <span className="underline decoration-dotted decoration-faint underline-offset-2">
        <Badge tone={tone}>{ticker}</Badge>
      </span>
    </button>
  );
}
