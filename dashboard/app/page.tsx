"use client";

import { useState } from "react";
import { GoldDashboard } from "@/components/gold-dashboard";
import { RegisterScoring } from "@/components/register-scoring";
import { Sidebar, useTheme, type ViewKey } from "@/components/shell";
import type { GoldData, RankedData } from "@/lib/types";
import gold from "@/public/data/gold.json";
import ranked from "@/public/data/ranked.json";

export default function Home() {
  const [view, setView] = useState<ViewKey>("register");
  const { dark, toggle } = useTheme();
  return (
    <div className="flex min-h-full">
      <Sidebar view={view} onView={setView} dark={dark} onToggle={toggle} />
      {view === "gold" ? (
        <GoldDashboard data={gold as GoldData} />
      ) : (
        <RegisterScoring data={ranked as RankedData} />
      )}
    </div>
  );
}
