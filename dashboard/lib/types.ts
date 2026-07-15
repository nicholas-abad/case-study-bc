// Mirrors eval/labels/register_gold.yaml (exported to public/data/gold.json).

export type Confidence = "high" | "med" | "low";
export type Verified = boolean | string; // false | true | ISO date

export interface Proxy {
  ticker: string;
  via: string;
  strength: "direct" | "strong" | "med";
  source?: string;
}
export interface Lab {
  key: string;
  name: string;
  status: "public_parent" | "private";
  channels: { blog?: string | null; x?: string | null; github?: string | null };
  public_proxies: Proxy[];
  manually_verified?: Verified;
}
export interface Roster {
  arxiv: string;
  lab: string;
  verify?: boolean;
  manually_verified?: Verified;
}
export interface Person {
  name: string;
  lab: string;
  role: "lead" | "layer_below";
  identities: { arxiv?: string | null; github?: string | null; x?: string | null };
  urls?: { arxiv?: string; github?: string; x?: string };
  confidence?: Confidence;
  verify?: boolean;
  manually_verified?: Verified;
}
export interface ERIdent {
  source: string;
  id: string;
  url?: string;
}
export interface ERPair {
  a: ERIdent;
  b: ERIdent;
  same: boolean;
  confidence?: Confidence;
  note?: string;
  verify?: boolean;
  manually_verified?: Verified;
}
export interface Move {
  person: string;
  from_lab: string;
  to: string;
  date?: string;
  type: "lab_to_lab" | "founder_exit" | "join";
  connecting_field?: string;
  confidence?: Confidence;
  verify?: boolean;
  manually_verified?: Verified;
}
export interface GoldData {
  generated_at: string;
  pre_registered_at?: string;
  labs: Lab[];
  rosters: Roster[];
  held_out_people: Person[];
  er_pairs: ERPair[];
  known_moves: Move[];
}

export function isVerified(v?: Verified): boolean {
  return Boolean(v);
}

// --- Scoring view (exported to public/data/ranked.json) ---

export interface RankedPerson {
  rank: number;
  name: string;
  lab: string | null;
  score: number;
  sources: string[];
  breakdown: Record<string, number>; // signal -> weighted contribution (sums to score)
}
export interface SweepRow {
  name: string;
  auc: number;
}
export interface RankedData {
  generated_at: string;
  n_people: number;
  headline_auc: number;
  n_lead: number;
  n_low: number;
  default_transform: string;
  default_position_model: string;
  weights: Record<string, number>;
  people: RankedPerson[];
  transform_sweep: SweepRow[];
  position_sweep: SweepRow[];
}
