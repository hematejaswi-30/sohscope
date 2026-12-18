export type MarketCode = "IN" | "GLOBAL";
export type CurrencyCode = "INR" | "USD";
export type CityClimateId =
  | "temperate"
  | "moderate"
  | "hot_humid"
  | "extreme_seasonal"
  | "cold_winter";
export type DrivingMixId = "city_heavy" | "mixed" | "highway_heavy";
export type BuyerTabId =
  | "overview"
  | "range"
  | "valuation"
  | "red_flags"
  | "passport"
  | "validation";
export type AppMode = "buyer" | "pro";

export interface EVModel {
  id: string;
  model_name: string;
  market: MarketCode;
  currency: CurrencyCode;
  currency_symbol: "₹" | "$";
  battery_capacity_kwh: number;
  chemistry: string;
  cell_format: string;
  nominal_voltage_v: number;
  cooling: string;
  claimed_range_km: number;
  range_standard: "ARAI" | "MIDC" | "EPA" | "WLTP";
  baseline_used_price: number;
  thermal_sensitivity: number;
  fast_charge_sensitivity: number;
  chem_cycle_life_km: number;
  base_annual_fade_pct: number;
  heat_pump: boolean;
}

export interface ClimateProfile {
  id: CityClimateId;
  label: string;
  ambient_temp_c: number;
  thermal_factor: number;
}

export interface DrivingMixProfile {
  id: DrivingMixId;
  label: string;
  hwy_bias: number;
}

export interface DemoPreset {
  id: string;
  label: string;
  market: MarketCode;
  description: string;
  ev_model_id: string;
  age_years: number;
  odometer_km: number;
  fast_charging_pct: number;
  city_climate: CityClimateId;
  driving_mix: DrivingMixId;
  seller_asking_price: number;
}

export interface ProCsvColumn {
  name: string;
  type: string;
  unit: string;
  bounds: string;
  description: string;
}

export interface CatalogResponse {
  models: EVModel[];
  climates: ClimateProfile[];
  driving_mixes: DrivingMixProfile[];
  presets: DemoPreset[];
  pro_csv_schema: {
    required_columns: ProCsvColumn[];
    max_file_bytes: number;
    min_rows: number;
    max_rows: number;
    max_columns: number;
  };
}

export interface HealthResponse {
  ok: boolean;
  model_loaded: boolean;
  version: string;
}

export interface EvidenceItemInput {
  evidence_type: "charging_session" | "dashboard_photo" | "unknown";
  kwh_added?: number | null;
  soc_start?: number | null;
  soc_end?: number | null;
  charger_type?: "AC" | "DC" | null;
  energy_measured_at?: "wall" | "charger" | "battery";
  odometer_km?: number | null;
  displayed_range_km?: number | null;
  soc_pct?: number | null;
  ambient_temp_c?: number | null;
  exif_contradiction_reason?: string | null;
}

export interface EvidenceExtractResponse extends EvidenceItemInput {
  extraction_method: "gemini+rapidocr" | "rapidocr_only" | "manual_fallback";
  field_confidence: Record<string, number>;
  ocr_line_count: number;
  exif_signals: Record<string, unknown>;
  warnings: string[];
}

export interface BuyerEvaluateRequest {
  ev_model_id: string;
  age_years: number;
  odometer_km: number;
  fast_charging_pct: number;
  city_climate: CityClimateId;
  driving_mix: DrivingMixId;
  seller_asking_price: number | null;
  simulated_fast_charging_pct: number | null;
  evidence_items: EvidenceItemInput[];
}

export interface ShapAttributionItem {
  feature: string;
  display_label: string;
  shap_value: number;
  direction: "positive" | "negative";
  explanation: string;
}

export interface RangeAnalysis {
  claimed_range_km: number;
  range_standard: string;
  summer_range_km: float;
  winter_range_km: number;
  city_range_km: number;
  highway_range_km: number;
  realistic_blended_km: number;
  worst_case_condition: "summer" | "winter" | "city" | "highway";
  worst_case_overstatement_pct: number;
  overstatement_pct_by_condition: Record<string, number>;
}

type float = number;

export interface ForecastPoint {
  month: number;
  date_label: string;
  soh_projected: number;
  soh_lower: number;
  soh_upper: number;
}

export interface WarrantyForecast {
  horizon_months: number;
  warranty_cliff_threshold: number;
  cliff_crossed: boolean;
  cliff_month: number | NoneOrNumber;
  cliff_date_label: string | null;
  points: ForecastPoint[];
}

type NoneOrNumber = number | null;

export interface ValuationResult {
  currency: CurrencyCode;
  currency_symbol: "₹" | "$";
  baseline_market_value: number;
  fair_resale_value: number;
  value_adjustment: number;
  seller_asking_price: number | null;
  asking_vs_fair_delta: number | null;
  valuation_summary: string;
}

export interface VehicleProfile {
  model_name: string;
  market: MarketCode;
  battery_capacity_kwh: number;
  chemistry: string;
  cell_format: string;
  cooling: string;
  thermal_sensitivity: number;
  nominal_voltage_v: number;
}

export interface BatteryPassport {
  assessment_id: string;
  generated_at_utc: string;
  vehicle_profile: VehicleProfile;
  health_grade: "A" | "B" | "C" | "D";
  warranty_status: string;
}

export interface ProTelemetrySeries {
  row_count: number;
  cycle_indices: number[];
  discharge_duration_min: number[];
  voltage_mean_v: number[];
  temp_peak_c: number[];
  voltage_slope: number[];
}

export interface RedFlagItem {
  code: string;
  severity: "moderate" | "high";
  title: string;
  detail: string;
}

export interface RedFlagSummary {
  red_flag_score: number;
  risk_level: "Low" | "Moderate" | "High";
  flags: RedFlagItem[];
  checks_run: number;
}

export interface BuyerVerdict {
  verdict: "BUY" | "NEGOTIATE" | "WALK_AWAY";
  headline: string;
  recommended_target_price: number;
  estimated_replacement_cost: number;
  replacement_pct_of_ask: number | null;
  action_bullets: string[];
}

export interface EvidenceFusionSummary {
  evidence_applied: boolean;
  evidence_soh_estimate: number | null;
  ml_half_width: number;
  merged_half_width: number;
  charging_sessions: Array<Record<string, unknown>>;
  dashboard_proxies: Array<Record<string, unknown>>;
}

export interface EvaluateResponse {
  mode: "buyer" | "pro";
  soh_estimate: number;
  soh_lower: number;
  soh_upper: number;
  interval_width: number;
  interval_label: string;
  confidence_level: number;
  uncertainty_posture: "Low" | "Moderate" | "High";
  shap_attributions: ShapAttributionItem[];
  range_analysis: RangeAnalysis;
  forecast: WarrantyForecast;
  simulated_forecast: WarrantyForecast | null;
  valuation: ValuationResult;
  passport: BatteryPassport;
  pro_telemetry: ProTelemetrySeries | null;
  evidence_fusion: EvidenceFusionSummary | null;
  red_flags: RedFlagSummary | null;
  buyer_verdict: BuyerVerdict | null;
}

export interface AttachedEvidence {
  id: string;
  label: string;
  source: "upload" | "manual";
  extraction_method?: string;
  warnings: string[];
  input: EvidenceItemInput;
}
