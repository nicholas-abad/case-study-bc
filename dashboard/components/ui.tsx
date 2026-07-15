import { ExternalLink } from "lucide-react";
import { cn } from "@/lib/cn";

export function Card({ className, children }: { className?: string; children: React.ReactNode }) {
  return (
    <div
      className={cn(
        "rounded-xl border border-hair bg-panel2 shadow-[0_1px_2px_rgba(11,14,23,0.04)]",
        className,
      )}
    >
      {children}
    </div>
  );
}

type Tone = "ok" | "warn" | "crit" | "mut" | "accent";
const TONE: Record<Tone, string> = {
  ok: "bg-okbg text-ok",
  warn: "bg-warnbg text-warn",
  crit: "bg-critbg text-crit",
  mut: "bg-hair/60 text-muted",
  accent: "bg-accentsoft text-accent",
};

export function Badge({ tone = "mut", children }: { tone?: Tone; children: React.ReactNode }) {
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1 rounded-md px-2 py-0.5 font-mono text-[10.5px] font-semibold tracking-wide whitespace-nowrap",
        TONE[tone],
      )}
    >
      {children}
    </span>
  );
}

export function Progress({ done, total }: { done: number; total: number }) {
  const pct = total ? Math.round((100 * done) / total) : 0;
  return (
    <div className="flex items-center gap-2">
      <div className="h-1.5 flex-1 overflow-hidden rounded-full bg-hair">
        <div className="h-full rounded-full bg-accent transition-all" style={{ width: `${pct}%` }} />
      </div>
      <span className="tnum font-mono text-[11px] whitespace-nowrap text-muted">
        {done}/{total}
      </span>
    </div>
  );
}

export function SourceLink({ href, children }: { href?: string; children?: React.ReactNode }) {
  if (!href) return <>{children}</>;
  return (
    <a
      href={href}
      target="_blank"
      rel="noopener noreferrer"
      className="inline-flex items-center gap-0.5 text-accent hover:underline"
    >
      {children ?? href}
      <ExternalLink className="h-3 w-3 opacity-70" />
    </a>
  );
}
