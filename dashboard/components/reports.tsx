"use client";

import { Fragment, useState, type ReactNode } from "react";
import { cn } from "@/lib/cn";
import type { ReportsData } from "@/lib/types";

// Compact markdown renderer for OUR generated reports (headings, bold, italic,
// links, bare URLs, blockquotes, lists, hr). Not a general parser — the reports
// come from our own deterministic renderer, so the constructs are regular.
const INLINE =
  /\[([^\]]+)\]\((https?:\/\/[^)]+)\)|(https?:\/\/[^\s)]+)|\*\*([^*]+)\*\*|_([^_]+)_/g;

function shortUrl(u: string): string {
  try {
    return new URL(u).hostname.replace(/^www\./, "");
  } catch {
    return u;
  }
}

function inline(text: string): ReactNode[] {
  const out: ReactNode[] = [];
  let last = 0;
  let m: RegExpExecArray | null;
  let k = 0;
  INLINE.lastIndex = 0;
  while ((m = INLINE.exec(text))) {
    if (m.index > last) out.push(text.slice(last, m.index));
    if (m[1]) {
      out.push(
        <a key={k++} href={m[2]} target="_blank" rel="noopener noreferrer" className="text-accent hover:underline">
          {m[1]}
        </a>,
      );
    } else if (m[3]) {
      out.push(
        <a key={k++} href={m[3]} target="_blank" rel="noopener noreferrer" className="text-accent hover:underline">
          {shortUrl(m[3])}
        </a>,
      );
    } else if (m[4]) {
      out.push(<strong key={k++} className="font-semibold text-ink">{m[4]}</strong>);
    } else if (m[5]) {
      out.push(<em key={k++}>{m[5]}</em>);
    }
    last = INLINE.lastIndex;
  }
  if (last < text.length) out.push(text.slice(last));
  return out;
}

function Markdown({ src }: { src: string }) {
  const lines = src.split("\n");
  const blocks: ReactNode[] = [];
  let key = 0;
  for (const raw of lines) {
    const line = raw.trimEnd();
    if (!line.trim()) continue;
    const indent = line.length - line.trimStart().length;
    const t = line.trim();
    if (t.startsWith("#### ")) {
      blocks.push(<h4 key={key++} className="mt-4 mb-1 text-[13px] font-semibold text-ink">{inline(t.slice(5))}</h4>);
    } else if (t.startsWith("### ")) {
      blocks.push(<h3 key={key++} className="mt-5 mb-1.5 text-[15px] font-semibold text-ink">{inline(t.slice(4))}</h3>);
    } else if (t.startsWith("## ")) {
      blocks.push(<h2 key={key++} className="mt-7 mb-2 border-b border-hair pb-1 text-[17px] font-bold text-ink">{inline(t.slice(3))}</h2>);
    } else if (t.startsWith("# ")) {
      blocks.push(<h1 key={key++} className="mb-2 text-2xl font-bold text-ink">{inline(t.slice(2))}</h1>);
    } else if (t === "---") {
      blocks.push(<hr key={key++} className="my-4 border-hair" />);
    } else if (t.startsWith("> ")) {
      blocks.push(
        <blockquote key={key++} className="my-1.5 border-l-2 border-accent/40 bg-panel2 py-1 pl-3 text-[13px] text-muted italic">
          {inline(t.slice(2))}
        </blockquote>,
      );
    } else if (t.startsWith("- ")) {
      blocks.push(
        <div key={key++} className="flex gap-2 text-[13.5px] text-inksoft" style={{ paddingLeft: 4 + (indent / 2) * 16 }}>
          <span className="text-faint">•</span>
          <span>{inline(t.slice(2))}</span>
        </div>,
      );
    } else {
      blocks.push(<p key={key++} className="my-1.5 text-[13.5px] leading-relaxed text-inksoft">{inline(t)}</p>);
    }
  }
  return <Fragment>{blocks}</Fragment>;
}

export function Reports({ data }: { data: ReportsData }) {
  const [tab, setTab] = useState<"investment" | "ai_team">("investment");
  const src = tab === "investment" ? data.investment : data.ai_team;
  return (
    <main className="min-w-0 flex-1 px-5 py-6 md:px-9 md:py-8">
      <header className="mb-5">
        <div className="font-mono text-[11px] font-semibold tracking-[0.15em] text-accent uppercase">
          Deliverable · the two persona reports
        </div>
        <h1 className="mt-1 text-2xl font-bold tracking-tight text-ink md:text-3xl">
          Persona reports
        </h1>
        <p className="mt-1.5 max-w-2xl text-sm text-muted">
          The same underlying facts, shaped for two audiences: the{" "}
          <b className="text-inksoft">investment team</b> (moves &amp; models → tickers &amp; theses)
          and the <b className="text-inksoft">AI team</b> (adopt / investigate). Rendered verbatim
          from the generated markdown.
        </p>
      </header>

      <div className="mb-5 inline-flex rounded-lg border border-hair p-0.5">
        {(["investment", "ai_team"] as const).map((t) => (
          <button
            key={t}
            onClick={() => setTab(t)}
            className={cn(
              "rounded-md px-3.5 py-1.5 text-sm font-medium",
              tab === t ? "bg-accentsoft text-accent" : "text-muted hover:text-ink",
            )}
          >
            {t === "investment" ? "Investment" : "AI team"}
          </button>
        ))}
      </div>

      <article className="max-w-3xl rounded-xl border border-hair bg-panel2 px-5 py-4 md:px-7 md:py-6">
        <Markdown src={src} />
      </article>

      <div className="mt-6 border-t border-hair pt-4 font-mono text-[11px] text-faint">
        Snapshot {data.generated_at} · rendered from reports/{tab === "investment" ? "investment" : "ai_team"}.md
      </div>
    </main>
  );
}
