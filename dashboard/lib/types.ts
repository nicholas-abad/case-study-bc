// Mirrors eval/labels/register_gold.yaml (exported to public/data/gold.json).

export type Confidence = "high" | "med" | "low";
export type Verified = boolean | string; // false | true | ISO date

export interface Proxy {
  ticker: string;
  via: string;
  strength: "direct" | "strong" | "med";
  source?: string;
  verify?: Verified;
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
  identities: { arxiv?: string | null; github?: string | null; x?: string | null; website?: string | null };
  urls?: { arxiv?: string; github?: string; x?: string };
  confidence?: Confidence;
  verify?: boolean;
  manually_verified?: Verified;
  // Departed the tracked world: `lab` stays the rediscovery ANCHOR (origin lab), while
  // `current_org` records where they went — the founder/flight signal (cross-refs known_moves).
  departed?: boolean;
  current_org?: string;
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
// BIT Capital overlay (staged in gold.json ahead of UI; sourced from public
// disclosures — reference data, touches no eval metric).
export interface BitHolding {
  ticker: string;
  fund?: string;
  weight_pct?: number;
  as_of?: string;
  verify?: Verified;
}
export interface BitCapital {
  aum_eur_bn?: number;
  source?: string;
  tilt?: string[];
  tilt_note?: string;
  holdings?: BitHolding[];
  other_ai_holdings?: string[];
}
export interface GoldData {
  generated_at: string;
  pre_registered_at?: string;
  labs: Lab[];
  rosters: Roster[];
  held_out_people: Person[];
  er_pairs: ERPair[];
  known_moves: Move[];
  bit_capital?: BitCapital;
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
