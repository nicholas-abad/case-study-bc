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
  date_manually_verified?: string;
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
  date_manually_verified?: string;
  notes?: string;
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
  notes?: string; // gold emits `notes` (was mis-declared `note`)
  verify?: boolean;
  manually_verified?: Verified;
  date_manually_verified?: string;
}
export interface Move {
  person: string;
  from_lab: string;
  to: string;
  date?: string;
  type: "lab_to_lab" | "founder_exit" | "join";
  notes?: string; // gold emits `notes` (was mis-declared `connecting_field`)
  confidence?: Confidence;
  verify?: boolean;
  manually_verified?: Verified;
  date_manually_verified?: string;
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
export interface BitFund {
  name: string;
  isin?: string;
  aum_eur_m?: number;
  as_of?: string;
  source?: string;
  verify?: Verified;
}
export interface BitCapital {
  aum_eur_bn?: number;
  source?: string;
  tilt?: string[];
  tilt_note?: string;
  funds?: BitFund[];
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
  latest_year: number | null; // most recent observed activity (vintage signal)
  cohort: string; // established | active_core | rising | dormant (contribution x recency)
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
  cohorts: {
    as_of_year: number;
    counts: Record<string, number>;
    latest_year_coverage: { dated: number; total: number };
    // top-by-score members WITHIN each cohort (over the full register) — the
    // `people` top-N is nearly all `established`, so cohort filtering reads
    // from here to surface real rising/dormant/active-core members.
    samples: Record<string, RankedPerson[]>;
  };
}

// --- Moves view (public/data/moves.json) ---

export interface MoveItem {
  person: string;
  from_org: string | null;
  to_org: string;
  when: string | null;
  status: "verified" | "rumor";
  n_sources: number;
  attention: number;
  evidence_url: string | null;
  tickers: string[];
  note: string;
  from_name: string | null;
  to_name: string | null;
  subject_score?: number; // contributor score — the who-matters weight in rumor ranking
  alt_destinations?: string[]; // other candidate destinations (one card per person)
  review?: string; // non-empty = needs manual review before trusting (e.g. LinkedIn source), with the reason
}
export interface MovesData {
  generated_at: string;
  channel: string;
  moves: MoveItem[];
}

// --- Signals view (public/data/signals.json) ---

export interface LeadValueChain {
  family: string;
  family_name: string;
  accrues: string;
  direction: string;
  near: string[];
  midlarge: string[]; // the non-obvious mid-cap beneficiary ($2-100bn)
  thesis: string;
  confidence: string; // high | med | low
  rationale?: string; // LLM's per-development reasoning: WHY this dev maps to the family
}
export interface VendorVerdict {
  vendor: string; // sonnet | openai
  score: number; // 1..5
  verdict: string; // investment: watch|thesis-relevant|actionable; ai_team: ignore|investigate|adopt
  rationale: string; // two sentences, grounded in the development
}
export interface LeadMateriality {
  persona: string;
  question: string; // the exact question asked of both models (transparency)
  verdicts: VendorVerdict[]; // both blind judges' verbatim answers
  score: number; // consensus (conservative — lower when contested); drives re-rank
  verdict: string;
  agree: boolean; // ≥2 vendors within 1 on the scale
  contested: boolean; // ≥2 vendors ≥2 apart — flagged, never asserted
}
export interface InsightItem {
  lab_key: string;
  lab_name: string;
  kind: string;
  summary: string;
  quote: string;
  source_url: string;
  source_tier: string;
  event_date: string | null;
  score: number;
  corroboration: number;
  tickers: string[]; // lab-level public proxies (coarse fallback; direction unassessed)
  value_chain?: LeadValueChain | null; // per-development value-chain read (Option B)
  breakdown?: Record<string, number>; // per-signal score contributions (why the score)
  materiality?: Record<string, LeadMateriality>; // persona -> cross-vendor verdict (Option B)
}
export interface MaterialPerson {
  name: string;
  lab: string | null;
  n_insights: number;
  top_score: number;
  evidence: string;
}
export interface Mover {
  canonical_key: string;
  lab_key: string;
  lab_name: string;
  adoption_pct: number;
  momentum: number;
  direction: "rising" | "falling" | "flat";
  tickers: string[];
  thesis: string;
  ai_team_note: string;
}
export interface CompanyInfo {
  ticker: string;
  name: string;
  exchange: string;
  note: string; // one line: what they do + which layer of the AI stack
  market_cap_usd_bn?: number | null; // measured + dated, only where the Exposure lane found it
  cap_as_of?: string | null;
  exposed_segment?: string | null;
  source_urls?: string[];
}
export interface SignalsData {
  generated_at: string;
  channel: string;
  movers_as_of: string;
  insights: InsightItem[]; // the FULL quality-gated pool (dated + in-window + floor)
  lead: { investment: InsightItem[]; ai_team: InsightItem[] }; // = the report lead, same select_lead
  lead_pool_size: number;
  material_people: MaterialPerson[];
  material_since: string;
  movers: Mover[];
  companies?: Record<string, CompanyInfo>; // ticker -> company reference (name, exchange, business)
}

// --- Exposure view (public/data/exposure.json) ---

export interface ExposureCandidate {
  ticker: string;
  company: string;
  exchange: string;
  market_cap_usd_bn: number;
  cap_as_of: string;
  cap_source_url: string;
  exposed_segment: string;
  segment_source_url: string;
  thesis: string;
  quotes: string[];
  source_urls: string[];
}
export interface Competitor {
  name: string;
  ticker: string | null;
  competes_on: string;
  source_url: string;
}
export interface Comparison {
  ticker: string;
  segment: string;
  competitors: Competitor[];
  edge: string;
  edge_source_url: string | null;
  edge_quotes: string[];
  none_found_reason: string | null;
}
export interface CorroborationCheck {
  fetched: boolean;
  names_company: boolean;
  quote_found: boolean;
}
export interface ExposureFamily {
  family: string;
  run_at: string | null;
  status: string;
  candidates: ExposureCandidate[];
  corroborations: Record<string, Record<string, CorroborationCheck>>;
  comparisons: Record<string, Comparison | null>;
}
export interface ExposureData {
  generated_at: string;
  families: ExposureFamily[];
}

// --- Reports view (public/data/reports.json) ---

export interface ReportsData {
  generated_at: string;
  investment: string;
  ai_team: string;
}

// --- Movements (public/data/movements.json) — the persona-report overview ---

export interface Claim {
  claim_type: string;
  claim_text: string;
  span_text: string;
  paper_id: string;
  title: string;
  date: string;
  url: string;
}
export interface TickerImplication {
  family_key: string;
  family_name: string;
  value_accrues: string;
  direction: string;
  tickers: string[];
  thesis: string;
  midlarge_tickers: string[];
}
export interface PersonaTake {
  persona: string;
  score: number;
  verdict: string;
  rationale: string;
}
export interface Movement {
  cluster_key: string;
  name: string;
  summary: string;
  claims: Claim[];
  implications: TickerImplication[];
  takes: Record<string, PersonaTake | undefined>;
}
export interface MovementsData {
  generated_at: string;
  channel: string;
  run_at: string;
  total_movements: number;
  movements: Movement[];
}

// --- Ingestion (public/data/ingestion.json) ---

export interface IngestionExample {
  text: string;
  sub: string | null;
  url: string | null;
}
export interface IngestionSource {
  label: string;
  count: number;
  latest: string;
  cadence: string;
  cost: string;
  detail: string; // what it gets + how (authored)
  example: IngestionExample | null; // a live representative row from the DB
}
export interface IngestionData {
  generated_at: string;
  sources: IngestionSource[];
}

// --- Validation view (public/data/validation.json) ---

export interface LaneConfusion {
  n: number;
  tp: number;
  fp: number;
  fn: number;
  tn: number;
  precision: number | null;
  recall: number | null;
  noise_rejection: number | null;
}
export interface PanelProportion {
  k: number;
  n: number;
  p: number | null;
  lo: number | null;
  hi: number | null;
}
export interface ValidationData {
  generated_at: string;
  materiality: {
    frozen_at: string | null;
    primary: LaneConfusion;
    primary_by_lane: Record<string, LaneConfusion>;
    secondary_papers: LaneConfusion;
    caveat: string;
  };
  panel: {
    inter_model_agreement: PanelProportion;
    human_jury_agreement: PanelProportion;
    score_jury_concordance: PanelProportion;
    score_jury_concordance_p: number | null; // null when the permutation test has no decisive pair (n==0)
    layer_below_concordance: PanelProportion;
    caveat: string;
  } | null;
  contributor_robustness: { headline: string; source: string };
}

// --- Tracked-config view (public/data/config.json) ---

export interface TrackedLab {
  key: string;
  name: string;
  channels: { blog?: string | null; x?: string | null; github?: string | null };
  x_handles: string[];
  supplementary_x: string[];
  public_proxies: { ticker: string | null; via: string | null; strength: string | null }[];
}
export interface ConfigData {
  generated_at: string;
  labs: TrackedLab[];
  blog_sources: { publisher: string; lab_key: string; mode: string }[];
  gates: {
    lead_window_days: number;
    lead_score_floor: number;
    post_engagement_gate: string;
    paper_gate: string;
  };
}
