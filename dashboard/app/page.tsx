import { GoldDashboard } from "@/components/gold-dashboard";
import type { GoldData } from "@/lib/types";
import gold from "@/public/data/gold.json";

export default function Home() {
  return <GoldDashboard data={gold as GoldData} />;
}
