"use client";

import { ArrowUp } from "lucide-react";
import type { ViewKey } from "./shell";

// Each view is a stop on the flow, not an island — this line shows where it sits
// (what feeds in) and links up to the report it ultimately feeds.
export function FeedsReport({ nav, from }: { nav: (v: ViewKey) => void; from?: string }) {
  return (
    <button
      onClick={() => nav("reports")}
      className="mb-3 inline-flex items-center gap-1 font-mono text-[10.5px] tracking-wide text-faint uppercase hover:text-accent"
    >
      <ArrowUp className="h-3 w-3" />
      {from ? `from ${from} · ` : ""}feeds the Persona report
    </button>
  );
}
