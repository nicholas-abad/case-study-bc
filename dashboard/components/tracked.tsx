"use client";

import { Settings2, Rss, AtSign } from "lucide-react";
import { Badge, Card, SourceLink } from "./ui";
import type { ConfigData } from "@/lib/types";

export function Tracked({ data }: { data: ConfigData }) {
  return (
    <main className="min-w-0 flex-1 px-5 py-6 md:px-9 md:py-8">
      <header className="mb-6">
        <div className="font-mono text-[11px] font-semibold tracking-[0.15em] text-accent uppercase">
          Tracked · what the system watches
        </div>
        <h1 className="mt-1 text-2xl font-bold tracking-tight text-ink md:text-3xl">
          Tracked configuration
        </h1>
        <p className="mt-1.5 max-w-2xl text-sm text-muted">
          The full watch surface, read straight from the live configuration: every lab&rsquo;s
          channels (research blog, X accounts including <b className="text-inksoft">product and
          developer handles</b>, GitHub org) and the quality gates the recent lane enforces.
          Read-only by design — changing what&rsquo;s tracked is a reviewed config-file change,
          not a UI click.
        </p>
      </header>

      {/* gates */}
      <section className="mb-7">
        <div className="mb-3 flex items-center gap-2">
          <Settings2 className="h-4 w-4 text-accent" />
          <h2 className="text-[15px] font-semibold text-ink">Quality gates (enforced in code)</h2>
        </div>
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <Card className="p-3.5">
            <div className="tnum font-mono text-xl font-bold text-ink">
              {data.gates.lead_window_days}d
            </div>
            <div className="mt-0.5 text-[11px] text-faint">lead window (dated items only)</div>
          </Card>
          <Card className="p-3.5">
            <div className="tnum font-mono text-xl font-bold text-ink">
              ≥ {data.gates.lead_score_floor}
            </div>
            <div className="mt-0.5 text-[11px] text-faint">lead score floor</div>
          </Card>
          <Card className="p-3.5">
            <div className="font-mono text-[12px] font-semibold text-ink">2× handle median</div>
            <div className="mt-0.5 text-[11px] text-faint">X-post engagement gate</div>
          </Card>
          <Card className="p-3.5">
            <div className="font-mono text-[12px] font-semibold text-ink">author + vetted</div>
            <div className="mt-0.5 text-[11px] text-faint">paper gate (register author AND HN/HF)</div>
          </Card>
        </div>
      </section>

      {/* labs */}
      <section className="mb-7">
        <div className="mb-3 flex items-center gap-2">
          <AtSign className="h-4 w-4 text-accent" />
          <h2 className="text-[15px] font-semibold text-ink">
            Labs &amp; channels ({data.labs.length})
          </h2>
        </div>
        <div className="grid gap-3 lg:grid-cols-2">
          {data.labs.map((lab) => (
            <Card key={lab.key} className="p-4">
              <div className="flex items-center gap-2">
                <h3 className="text-[14px] font-semibold text-ink">{lab.name}</h3>
                <span className="font-mono text-[10.5px] text-faint">{lab.key}</span>
              </div>
              <div className="mt-2 flex flex-wrap gap-1.5">
                {lab.x_handles.map((h) => (
                  <Badge key={h} tone={lab.supplementary_x.includes(h) ? "ok" : "accent"}>
                    @{h}
                  </Badge>
                ))}
              </div>
              <div className="mt-2 space-y-0.5 text-[12px] text-muted">
                {lab.channels.blog && (
                  <div>
                    blog: <SourceLink href={lab.channels.blog}>{lab.channels.blog}</SourceLink>
                  </div>
                )}
                {lab.channels.github && (
                  <div>
                    github: <SourceLink href={lab.channels.github}>{lab.channels.github}</SourceLink>
                  </div>
                )}
              </div>
              {lab.public_proxies.length > 0 && (
                <div className="mt-2.5 flex flex-wrap items-center gap-1.5">
                  <span className="font-mono text-[10px] text-faint uppercase">proxies</span>
                  {lab.public_proxies.map(
                    (p) => p.ticker && <Badge key={p.ticker} tone="mut">{p.ticker}</Badge>,
                  )}
                </div>
              )}
            </Card>
          ))}
        </div>
        <p className="mt-2.5 text-[11.5px] text-muted">
          <Badge tone="ok">green</Badge> handles are the supplementary product/developer accounts —
          where launch, pricing, and API signal lands first.
        </p>
      </section>

      {/* blog sources */}
      <section>
        <div className="mb-3 flex items-center gap-2">
          <Rss className="h-4 w-4 text-accent" />
          <h2 className="text-[15px] font-semibold text-ink">
            Blog sources ({data.blog_sources.length})
          </h2>
        </div>
        <div className="flex flex-wrap gap-2">
          {data.blog_sources.map((b) => (
            <Card key={b.publisher} className="px-3 py-2">
              <span className="text-[12.5px] text-inksoft">{b.publisher}</span>{" "}
              <span className="font-mono text-[10.5px] text-faint">({b.mode})</span>
            </Card>
          ))}
        </div>
      </section>

      <div className="mt-10 border-t border-hair pt-4 font-mono text-[11px] text-faint">
        Snapshot {data.generated_at} · sources: config/registry.yaml + the ingestion pipelines
        (SUPPLEMENTARY_HANDLES, BLOG_SOURCES) + delivery gate constants.
      </div>
    </main>
  );
}
