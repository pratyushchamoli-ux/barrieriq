/**
 * Verbatim TypeScript mirrors of `backend/app/api/schemas.py`,
 * `backend/app/engine/models.py`, `backend/app/rag/models.py`, and `backend/app/llm/schemas.py`.
 */

export type PhysicalState = "solid" | "liquid" | "powder" | "semi_solid";
export type FormatType =
  | "flexible_pouch"
  | "lidding_film"
  | "rigid_bottle"
  | "rigid_tray"
  | "aseptic_carton";
export type StorageType = "ambient" | "chilled" | "frozen";
export type EvidenceLevel = "optimal" | "acceptable" | "conditional" | "inferred";
export type AtmosphereMode =
  | "ambient_air"
  | "vacuum"
  | "map_gas_flush"
  | "emap_breathable"
  | "aseptic";
export type SensitivityLevel = "low" | "medium" | "high";
export type HandlingStress = "low" | "medium" | "high";
export type LightBarrier = "none" | "partial" | "full";
export type Sealability = "poor" | "fair" | "good" | "excellent";
export type ShelfLifeStatus = "supported" | "below_target" | "unverified";
export type SustainabilityGrade = "A" | "B" | "C" | "D" | "E";
export type EngineStatus = "ok" | "no_feasible_solution" | "insufficient_data";
export type Jurisdiction = "FSSAI" | "FDA";
export type ExplanationMode = "llm_grounded" | "template_fallback" | "none";
export type CitationTopic =
  | "map_atmosphere"
  | "material_barrier"
  | "food_safety"
  | "regulation"
  | "respiration_produce"
  | "shelf_life_compatibility";

// ---- Health ----------------------------------------------------------------
export interface ComponentStatus {
  status: "ok" | "unavailable" | "not_configured";
  detail: string | null;
}

export interface HealthResponse {
  status: "ok" | "degraded";
  database: ComponentStatus;
  vector_store: ComponentStatus;
  llm: ComponentStatus;
  versions: Record<string, string>;
}

// ---- Commodities & Structures ----------------------------------------------
export interface SensitivitiesModel {
  oxygen: SensitivityLevel;
  moisture: SensitivityLevel;
  light: SensitivityLevel;
  crush_sensitive: boolean;
}

export interface DefaultStorageModel {
  type: StorageType;
  temp_c: number | null;
  rh_pct: number | null;
  shelf_life_days: number | null;
}

export interface CommodityListItem {
  id: number;
  slug: string;
  name: string;
  category: string;
  physical_state: PhysicalState;
}

export interface CommodityList {
  items: CommodityListItem[];
}

export interface CommodityDetail {
  id: number;
  slug: string;
  name: string;
  category: string;
  physical_state: PhysicalState;
  moisture_pct: number | null;
  water_activity: number | null;
  fat_pct: number | null;
  ph_min: number | null;
  ph_max: number | null;
  respiration_rate: number | null;
  respiration_ref_temp_c: number | null;
  sensitivities: SensitivitiesModel;
  default_storage: DefaultStorageModel;
  spoilage_modes: string[];
  req_otr_min: number | null;
  req_otr_max: number | null;
  req_wvtr_max: number | null;
  source: string;
}

export interface LayerSpec {
  position: number;
  material: string;
  thickness_um: number;
  function: string;
}

export interface StructureListItem {
  id: number;
  code: string;
  name: string;
  format_type: FormatType;
  compatible_states: PhysicalState[];
  total_thickness_um: number;
  otr_dry: number;
  otr_wet: number | null;
  wvtr: number;
  light_barrier: LightBarrier;
  sealability: Sealability;
  cost_tier: number;
  sustainability_score: number;
  compliance: string[];
  atmosphere_modes: AtmosphereMode[];
}

export interface StructureList {
  items: StructureListItem[];
}

export interface StructureDetail extends StructureListItem {
  layers: LayerSpec[];
  humidity_sensitive: boolean;
  temp_min_c: number;
  temp_max_c: number;
  fat_acid_safe: boolean;
  puncture_strength_n: number | null;
  recyclability_note: string | null;
  source: string;
}

// ---- Request Inputs --------------------------------------------------------
export interface FoodOverrides {
  physical_state?: PhysicalState | null;
  moisture_pct?: number | null;
  water_activity?: number | null;
  fat_pct?: number | null;
  ph_min?: number | null;
  ph_max?: number | null;
  respiration_rate?: number | null;
  oxygen_sensitivity?: SensitivityLevel | null;
  moisture_sensitivity?: SensitivityLevel | null;
  light_sensitivity?: SensitivityLevel | null;
  crush_sensitive?: boolean | null;
  req_otr_min?: number | null;
  req_otr_max?: number | null;
  req_wvtr_max?: number | null;
}

export interface CustomFoodInput {
  name?: string;
  category?: string | null;
  physical_state: PhysicalState;
  crush_sensitive: boolean;
  moisture_pct?: number | null;
  water_activity?: number | null;
  fat_pct?: number | null;
  ph_min?: number | null;
  ph_max?: number | null;
  respiration_rate?: number | null;
  oxygen_sensitivity?: SensitivityLevel | null;
  moisture_sensitivity?: SensitivityLevel | null;
  light_sensitivity?: SensitivityLevel;
  req_otr_min?: number | null;
  req_otr_max?: number | null;
  req_wvtr_max?: number | null;
}

export interface StorageInput {
  type?: StorageType | null;
  temp_c?: number | null;
  rh_pct?: number | null;
  shelf_life_days?: number | null;
}

export interface TransportInput {
  duration_hours?: number | null;
  refrigerated?: boolean | null;
  handling_stress?: HandlingStress | null;
  temp_min_c?: number | null;
  temp_max_c?: number | null;
  rh_pct?: number | null;
}

export interface PriorityWeights {
  protection: number;
  cost: number;
  sustainability: number;
}

// ---- Parse Contracts -------------------------------------------------------
export interface ParseRequest {
  text: string;
  commodity_id?: number | null;
  commodity_slug?: string | null;
}

export interface ParseResponse {
  matched_preset: boolean;
  commodity_slug: string | null;
  overrides: FoodOverrides;
  custom_food: CustomFoodInput | null;
  storage: StorageInput;
  transport: TransportInput;
  jurisdiction: Jurisdiction | null;
  assumptions: string[];
  missing_fields: string[];
  unmapped_notes: string[];
  requires_confirmation: boolean;
}

// ---- Recommendation Contracts ----------------------------------------------
export interface RecommendationRequest {
  commodity_id?: number | null;
  commodity_slug?: string | null;
  custom_food?: CustomFoodInput | null;
  overrides?: FoodOverrides;
  storage?: StorageInput;
  transport?: TransportInput;
  priorities?: PriorityWeights | null;
  jurisdiction?: Jurisdiction | null;
  explain?: boolean;
}

export interface EffectiveProfile {
  commodity_slug: string | null;
  name: string;
  category: string | null;
  is_custom: boolean;
  physical_state: PhysicalState;
  physical_state_overridden: boolean;
  moisture_pct: number | null;
  water_activity: number | null;
  fat_pct: number | null;
  ph_min: number | null;
  ph_max: number | null;
  respiration_rate: number | null;
  sensitivities: SensitivitiesModel;
  storage_type: StorageType;
  storage_temp_c: number;
  storage_rh_pct: number;
  target_shelf_life_days: number | null;
  min_expected_temp_c: number;
  max_expected_temp_c: number;
  rh_eff_pct: number;
  handling_stress: HandlingStress;
  transport_refrigerated: boolean | null;
  jurisdiction: string | null;
  req_otr_min: number | null;
  req_otr_max: number | null;
  req_wvtr_max: number | null;
  field_origins: Record<string, "preset" | "override" | "custom" | "default" | "derived">;
}

export interface RejectionRecord {
  code: string;
  rule_id: string;
  message: string;
  mode: AtmosphereMode | null;
  measured: number | string | null;
  limit: number | string | null;
}

export interface SafetyFlag {
  flag: "ANAEROBIC_PATHOGEN_RISK" | "LOW_ACID_AMBIENT" | "COLD_CHAIN_BREAK";
  message: string;
  ph_unverified: boolean;
}

export interface MapConfiguration {
  mode: AtmosphereMode;
  gas_label: "flush_gas" | "equilibrium_target" | "none";
  o2_pct: number | null;
  co2_pct: number | null;
  n2_pct: number | null;
  literature_source: string | null;
}

export interface ShelfLifeResult {
  documented_days: number | null;
  target_days: number | null;
  status: ShelfLifeStatus;
}

export interface ScoreBreakdown {
  total: number;
  protection: number;
  cost: number;
  sustainability: number;
  evidence_factor: number;
  barrier_margin: number;
  compatibility_subscore: number;
  shelf_life_margin: number;
  mechanical_subscore: number;
  weights: [number, number, number];
}

export interface SustainabilitySummary {
  score: number;
  grade: SustainabilityGrade;
  recyclability_note: string | null;
}

export interface CandidateEvaluation {
  code: string;
  name: string;
  format_type: FormatType;
  layers: LayerSpec[];
  total_thickness_um: number;
  targets: Record<string, number | null>;
  achieved: Record<string, number>;
  sealability: Sealability;
  light_barrier: LightBarrier;
  puncture_strength_n: number | null;
  map: MapConfiguration;
  shelf_life: ShelfLifeResult;
  cost_tier: number;
  sustainability: SustainabilitySummary;
  evidence_level: EvidenceLevel;
  score: ScoreBreakdown;
  safety_flags: SafetyFlag[];
  known_failure_modes: string[];
  audit_notes: string[];
  contrast_reason: "lowest_cost" | "most_sustainable" | "maximum_protection" | null;
}

export interface ExplanationOutput {
  summary: string;
  barrier_rationale: string;
  map_rationale: string;
  safety_notes: string[];
  tradeoffs_vs_alternatives: string[];
  cited_chunk_ids: string[];
}

export interface Citation {
  chunk_id: string;
  source_file: string;
  page_number: number;
  doc_type: string;
  title: string;
  excerpt: string;
  relevance_score: number;
  topic: CitationTopic;
}

export interface RecommendationResponse {
  request_id: string;
  status: EngineStatus;
  versions: Record<string, string>;
  effective_profile: EffectiveProfile;
  recommendation: CandidateEvaluation | null;
  alternatives: CandidateEvaluation[];
  ranked_candidates: CandidateEvaluation[];
  rejected: RejectionRecord[];
  safety_flags: SafetyFlag[];
  warnings: string[];
  alternatives_note: string | null;
  explanation_mode: ExplanationMode;
  explanation: ExplanationOutput | null;
  citations: Citation[];
}

export interface ApiErrorBody {
  code: string;
  message: string;
  details: Array<Record<string, unknown>> | null;
}

export interface ApiErrorEnvelope {
  error: ApiErrorBody;
}
