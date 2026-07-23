"use client";

import { Badge, Card, SourceLink } from "./ui";
import { PipelineDiagram } from "./pipeline-diagram";
import type { ViewKey } from "./shell";
import type { GoldData } from "@/lib/types";

function Section({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <section className="mb-7">
      <h2 className="mb-2 text-[15px] font-semibold text-ink">{title}</h2>
      <div className="max-w-2xl space-y-2 text-[13.5px] leading-relaxed text-muted">{children}</div>
    </section>
  );
}

// the shared pipeline diagram, in click-to-navigate mode + Framing's caption
function FlowMap({ nav }: { nav: (v: ViewKey) => void }) {
  return (
    <PipelineDiagram
      nav={nav}
      title="How the parts connect — one map, two tracks, one deliverable"
      caption={
        <>
          Read it left to right. The <b className="text-inksoft">register</b> of labs &amp; people is
          the foundation; from it run <b className="text-inksoft">two parallel tracks</b> — one
          about <b className="text-inksoft">people</b> (rank them, detect their moves), one about{" "}
          <b className="text-inksoft">models</b> (what labs ship, how their models get used). The two
          meet at <b className="text-inksoft">Validate</b> and become the{" "}
          <b className="text-inksoft">two persona reports</b>; Exposure is a beyond-brief extension.
          Every box is a screen — click to jump there.
        </>
      }
    />
  );
}

export function Framing({ data, nav }: { data: GoldData; nav: (v: ViewKey) => void }) {
  const labs = data.labs ?? [];
  return (
    <main className="min-w-0 flex-1 px-5 py-6 md:px-9 md:py-8">
      <header className="mb-6">
        <div className="font-mono text-[11px] font-semibold tracking-[0.15em] text-accent uppercase">
          1 · Frame the problem
        </div>
        <h1 className="mt-1 text-2xl font-bold tracking-tight text-ink md:text-3xl">
          Who &amp; what to track — and why
        </h1>
        <p className="mt-1.5 max-w-2xl text-sm text-muted">
          The foundation: everything downstream is only as good as who and what we choose to
          follow, and how we keep it current as people move.
        </p>
      </header>

      <FlowMap nav={nav} />

      <Section title="Which labs">
        <p>
          A curated set of <b className="text-inksoft">{labs.length} frontier labs</b> — the ones
          whose people and releases move markets. Each is tracked as a{" "}
          <b className="text-inksoft">first-class entity</b> via its own official channels, because
          a lot of the highest-value signal (releases, system cards, announcements) is published by
          the lab, not a named person.
        </p>
        <div className="mt-3 grid gap-2 sm:grid-cols-2">
          {labs.map((l) => (
            <Card key={l.key} className="p-3">
              <div className="flex items-center gap-2">
                <span className="font-semibold text-ink">{l.name}</span>
                <Badge tone={l.status === "private" ? "warn" : "mut"}>
                  {l.status === "private" ? "private" : "public parent"}
                </Badge>
              </div>
              <div className="mt-1.5 flex flex-wrap gap-2 text-[11.5px]">
                {l.channels?.blog && <SourceLink href={l.channels.blog}>blog</SourceLink>}
                {l.channels?.x && <SourceLink href={`https://x.com/${l.channels.x}`}>X</SourceLink>}
                {l.channels?.github && (
                  <SourceLink href={`https://github.com/${l.channels.github}`}>github</SourceLink>
                )}
              </div>
            </Card>
          ))}
        </div>
      </Section>

      <Section title="How we define “key”">
        <p>
          Founders and research leads are the obvious names — but the real signal is often{" "}
          <b className="text-inksoft">one layer down</b>: the ICs who actually did the work on a
          flagship paper. So the register deliberately includes the layer below the leads, and the
          scoring (part 5) is tuned to surface them rather than only the famous names.
        </p>
      </Section>

      <Section title="Two kinds of entity">
        <p>
          <b className="text-inksoft">Labs</b> — via research blog, org X, publication index, GitHub
          org, model/system cards, newsroom. <b className="text-inksoft">Individuals</b> — the leads
          and the layer below. Entity resolution links a person&rsquo;s arXiv name, GitHub, and X
          handle into one identity, while keeping same-named strangers apart — and distinguishes a
          personal post from an official lab post.
        </p>
      </Section>

      <Section title="Closed-world, kept current">
        <p>
          Scope is <b className="text-inksoft">closed-world by design</b>: the system finds new{" "}
          <em>people</em> inside the curated labs, not new <em>organizations</em> — a deliberate
          precision choice (open-world org surfacing has a far worse false-positive profile and no
          ground truth to score against). The list stays current through the moves lane (part 4):
          when someone leaves for a new lab or founds a company, that&rsquo;s detected and the
          register updates.
        </p>
      </Section>
    </main>
  );
}
