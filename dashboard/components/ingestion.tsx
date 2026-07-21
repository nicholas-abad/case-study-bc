"use client";

import { Badge, Card } from "./ui";
import type { IngestionData } from "@/lib/types";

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
              <tr key={s.label} className="border-b border-hair/60 last:border-0">
                <td className="px-4 py-2.5 text-inksoft">{s.label}</td>
                <td className="tnum px-4 py-2.5 text-right font-mono text-ink">
                  {s.count.toLocaleString()}
                </td>
                <td className="px-4 py-2.5 font-mono text-[12px] text-muted">{s.latest || "—"}</td>
                <td className="px-4 py-2.5 text-[12.5px] text-muted">{s.cadence}</td>
                <td className="px-4 py-2.5">
                  <Badge tone={s.cost === "paid" ? "warn" : "ok"}>{s.cost}</Badge>
                </td>
              </tr>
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
