"use client";

import { useState } from "react";
import { ChevronRight } from "lucide-react";
import { Badge, Card, SourceLink } from "./ui";
import { cn } from "@/lib/cn";
import type { IngestionData, IngestionSource } from "@/lib/types";

function SourceRow({ s }: { s: IngestionSource }) {
  const [open, setOpen] = useState(false);
  const canExpand = Boolean(s.detail);
  return (
    <>
      <tr
        className={cn(
          "border-b border-hair/60 last:border-0",
          canExpand && "cursor-pointer hover:bg-panel2/60",
        )}
        onClick={() => canExpand && setOpen((v) => !v)}
      >
        <td className="px-4 py-2.5 text-inksoft">
          <span className="flex items-center gap-1.5">
            {canExpand && (
              <ChevronRight
                className={cn(
                  "h-3.5 w-3.5 shrink-0 text-faint transition-transform",
                  open && "rotate-90",
                )}
                aria-hidden
              />
            )}
            {s.label}
          </span>
        </td>
        <td className="tnum px-4 py-2.5 text-right font-mono text-ink">
          {s.count.toLocaleString()}
        </td>
        <td className="px-4 py-2.5 font-mono text-[12px] text-muted">{s.latest || "—"}</td>
        <td className="px-4 py-2.5 text-[12.5px] text-muted">{s.cadence}</td>
        <td className="px-4 py-2.5">
          <Badge tone={s.cost === "paid" ? "warn" : "ok"}>{s.cost}</Badge>
        </td>
      </tr>
      {open && canExpand && (
        <tr className="border-b border-hair/60 bg-panel2/40 last:border-0">
          <td colSpan={5} className="px-4 py-3.5">
            <div className="max-w-3xl space-y-3">
              <div>
                <div className="mb-1 font-mono text-[10px] font-semibold tracking-wider text-faint uppercase">
                  What it gets &amp; how
                </div>
                <p className="text-[13px] leading-relaxed text-muted">{s.detail}</p>
              </div>
              {s.example && (
                <div>
                  <div className="mb-1 font-mono text-[10px] font-semibold tracking-wider text-faint uppercase">
                    Live example (from the DB)
                  </div>
                  <div className="rounded-lg border border-hair bg-panel px-3 py-2">
                    <p className="text-[13px] text-inksoft">{s.example.text}</p>
                    <div className="mt-1 flex flex-wrap items-center gap-2 font-mono text-[11px] text-faint">
                      {s.example.sub && <span>{s.example.sub}</span>}
                      {s.example.url && (
                        <span className="ml-auto">
                          <SourceLink href={s.example.url}>source</SourceLink>
                        </span>
                      )}
                    </div>
                  </div>
                </div>
              )}
            </div>
          </td>
        </tr>
      )}
    </>
  );
}

export function Ingestion({ data }: { data: IngestionData }) {
  const total = data.sources.reduce((n, s) => n + s.count, 0);
  return (
    <main className="min-w-0 flex-1 px-5 py-6 md:px-9 md:py-8">
      <header className="mb-6">
        <div className="font-mono text-[11px] font-semibold tracking-[0.15em] text-accent uppercase">
          2 · Ingestion pipeline
        </div>
        <h1 className="mt-1 text-2xl font-bold tracking-tight text-ink md:text-3xl">
          Heterogeneous sources, on a schedule
        </h1>
        <p className="mt-1.5 max-w-2xl text-sm text-muted">
          A thoughtfully-scoped set of sources done well beats a broad set done badly. Each source
          below is pulled on its own cadence, deduplicated by natural key, and stamped with
          freshness. <b className="text-inksoft">{total.toLocaleString()}</b> records ingested.
          <span className="text-faint"> Click any source for what it captures, how, and a live example.</span>
        </p>
      </header>

      <Card className="mb-6 overflow-x-auto">
        <table className="w-full min-w-[560px] text-sm">
          <thead>
            <tr className="border-b border-hair text-left font-mono text-[10.5px] tracking-wider text-faint uppercase">
              <th className="px-4 py-2.5 font-semibold">Source</th>
              <th className="px-4 py-2.5 text-right font-semibold">Records</th>
              <th className="px-4 py-2.5 font-semibold">Freshest</th>
              <th className="px-4 py-2.5 font-semibold">Cadence</th>
              <th className="px-4 py-2.5 font-semibold">Cost</th>
            </tr>
          </thead>
          <tbody>
            {data.sources.map((s) => (
              <SourceRow key={s.label} s={s} />
            ))}
          </tbody>
        </table>
      </Card>

      <div className="grid max-w-4xl gap-3 md:grid-cols-2">
        <Card className="p-4">
          <h3 className="mb-1.5 text-[14px] font-semibold text-ink">Source selection</h3>
          <p className="text-[13px] text-muted">
            Free, authoritative, and high-signal first: papers (arXiv/OpenAlex), the labs&rsquo; own
            blogs and cards, GitHub, conferences, and podcasts. The one paid lane — X — is used only
            through the official API, because the fresh lab-to-lab and founder-exit moves show up
            there before publication data can see them.
          </p>
        </Card>
        <Card className="p-4">
          <h3 className="mb-1.5 text-[14px] font-semibold text-ink">Rate limits &amp; freshness</h3>
          <p className="text-[13px] text-muted">
            Each lane runs on its own cadence (papers daily, podcasts weekly, X on manual dispatch)
            via a scheduler; a nightly cron runs the free lanes and structurally cannot spend. The
            OpenRouter usage series was back-filled ~3 years through the Wayback Machine.
          </p>
        </Card>
        <Card className="p-4">
          <h3 className="mb-1.5 text-[14px] font-semibold text-ink">Deduplication</h3>
          <p className="text-[13px] text-muted">
            Every row has a natural key (arXiv id, post id, handle+date), so a re-pull is
            idempotent — the same item never lands twice, and detection can re-scan stored content
            for free when the logic improves.
          </p>
        </Card>
        <Card className="p-4">
          <h3 className="mb-1.5 text-[14px] font-semibold text-ink">Coverage, honestly scoped</h3>
          <p className="text-[13px] text-muted">
            LinkedIn scraping is off the table (ToS); the licensed equivalent (PDL) is documented
            and spend-deferred. Enterprise-direct model usage isn&rsquo;t visible via OpenRouter —
            noted, and blunted by using rank/momentum rather than raw volume.
          </p>
        </Card>
      </div>

      <div className="mt-8 border-t border-hair pt-4 font-mono text-[11px] text-faint">
        Snapshot {data.generated_at} · counts read from the live DB, no API calls
      </div>
    </main>
  );
}
