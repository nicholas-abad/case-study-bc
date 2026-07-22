"use client";

import { ArrowRight } from "lucide-react";
import { Card } from "./ui";
import { cn } from "@/lib/cn";
import type { ViewKey } from "./shell";

// THE single pipeline diagram — used by both the Walkthrough (highlight the
// active stage) and Framing (click a node to jump to its view). One definition
// so the two can never drift apart again.
export type PipelineStage =
  | "ingest" | "register" | "score" | "signals" | "moves" | "validate" | "report" | "exposure";
// "adoption" is a sub-node of the models track, not a walkthrough step, so it
// never takes the active highlight — kept distinct from "signals" for that reason.
type NodeStage = PipelineStage | "adoption";

function Node({
  num, label, stage, view, active, nav, dashed,
}: {
  num?: number;
  label: string;
  stage: NodeStage;
  view: ViewKey;
  active?: PipelineStage;
  nav?: (v: ViewKey) => void;
  dashed?: boolean;
}) {
  const on = stage === active;
  const clickable = !!nav;
  const cls = cn(
    "rounded-lg border px-2.5 py-1.5 text-[12px] whitespace-nowrap transition-colors",
    on
      ? "border-accent bg-accentsoft font-semibold text-accent ring-2 ring-accent/30"
      : dashed
        ? "border-dashed border-hair bg-panel/40 text-muted"
        : "border-hair bg-panel2 text-inksoft",
    clickable && "hover:border-accent cursor-pointer",
  );
  const body = (
    <>
      {num ? `${num} · ` : ""}
      {label}
    </>
  );
  return nav ? (
    <button onClick={() => nav(view)} className={cls}>
      {body}
    </button>
  ) : (
    <div className={cls}>{body}</div>
  );
}

const Arr = () => <ArrowRight className="h-4 w-4 shrink-0 text-faint" />;
const MiniArr = () => <ArrowRight className="h-3.5 w-3.5 shrink-0 text-faint/70" />;

export function PipelineDiagram({
  active,
  nav,
  title = "where we are in the pipeline",
  caption,
}: {
  active?: PipelineStage;
  nav?: (v: ViewKey) => void;
  title?: string;
  caption?: React.ReactNode;
}) {
  const p = { active, nav };
  return (
    <Card className="mb-5 overflow-x-auto p-4">
      <div className="mb-3 font-mono text-[10px] font-semibold tracking-wider text-faint uppercase">
        {title}
      </div>
      <div className="flex min-w-[860px] items-center gap-2.5">
        <Node num={1} label="Ingest" stage="ingest" view="ingestion" {...p} />
        <Arr />
        <Node num={2} label="Register" stage="register" view="register" {...p} />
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
              <Node num={3} label="Score" stage="score" view="scoring" {...p} />
              <MiniArr />
              <Node num={5} label="Moves" stage="moves" view="moves" {...p} />
            </div>
            <div className="flex items-center gap-2">
              <span className="w-12 shrink-0 text-right font-mono text-[9px] text-faint uppercase">
                models
              </span>
              <Node num={4} label="Signals" stage="signals" view="signals" {...p} />
              <MiniArr />
              <Node label="Adoption" stage="adoption" view="signals" {...p} />
            </div>
          </div>
        </div>
        <Arr />
        <Node num={6} label="Validate" stage="validate" view="validation" {...p} />
        <Arr />
        <Node num={7} label="Report" stage="report" view="reports" {...p} />
        <MiniArr />
        <Node num={8} label="Exposure" stage="exposure" view="exposure" dashed {...p} />
      </div>
      {caption && (
        <p className="mt-4 max-w-3xl text-[12.5px] leading-relaxed text-muted">{caption}</p>
      )}
    </Card>
  );
}
