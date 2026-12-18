"""Strict Pydantic v2 request and response schemas for SoHScope FastAPI endpoints."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from sohscope.domain.catalog import EV_CATALOG

CityClimateLiteral = Literal[
    "temperate",
    "moderate",
    "hot_humid",
    "extreme_seasonal",
    "cold_winter",
]

DrivingMixLiteral = Literal[
    "city_heavy",
    "mixed",
    "highway_heavy",
]


class _StrictBaseModel(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False, extra="forbid")


class EvidenceItemInput(_StrictBaseModel):
    evidence_type: Literal["charging_session", "dashboard_photo", "unknown"] = "unknown"
    kwh_added: float | None = Field(default=None, ge=0.5, le=200.0)
    soc_start: float | None = Field(default=None, ge=0.0, le=99.0)
    soc_end: float | None = Field(default=None, ge=1.0, le=100.0)
    charger_type: Literal["AC", "DC"] | None = None
    energy_measured_at: Literal["wall", "charger", "battery"] = "wall"
    odometer_km: float | None = Field(default=None, ge=0.0, le=500000.0)
    displayed_range_km: float | None = Field(default=None, ge=1.0, le=1200.0)
    soc_pct: float | None = Field(default=None, ge=1.0, le=100.0)
    ambient_temp_c: float | None = Field(default=None, ge=-20.0, le=60.0)
    exif_contradiction_reason: str | None = Field(default=None, max_length=200)


class BuyerEvaluateRequest(_StrictBaseModel):
    ev_model_id: str = Field(..., min_length=1, max_length=64)
    age_years: float = Field(..., ge=0.1, le=15.0)
    odometer_km: float = Field(..., ge=100.0, le=500000.0)
    fast_charging_pct: float = Field(..., ge=0.0, le=100.0)
    city_climate: CityClimateLiteral
    driving_mix: DrivingMixLiteral
    seller_asking_price: float | None = Field(default=None, gt=0.0)
    simulated_fast_charging_pct: float | None = Field(default=None, ge=0.0, le=100.0)
    evidence_items: list[EvidenceItemInput] = Field(default_factory=list, max_length=5)

    @field_validator("ev_model_id")
    @classmethod
    def validate_ev_model_id(cls, value: str) -> str:
        if value not in EV_CATALOG:
            raise ValueError(f"Unknown ev_model_id '{value}'. Must match a model in /api/v1/catalog.")
        return value


class ProFormParams(_StrictBaseModel):
    ev_model_id: str = Field(default="mg_zs_ev", min_length=1, max_length=64)
    city_climate: CityClimateLiteral = "moderate"
    driving_mix: DrivingMixLiteral = "mixed"
    fast_charging_pct: float = Field(default=30.0, ge=0.0, le=100.0)
    age_years: float = Field(default=3.0, ge=0.1, le=15.0)
    odometer_km: float = Field(default=45000.0, ge=100.0, le=500000.0)
    seller_asking_price: float | None = Field(default=None, gt=0.0)
    simulated_fast_charging_pct: float | None = Field(default=None, ge=0.0, le=100.0)

    @field_validator("ev_model_id")
    @classmethod
    def validate_ev_model_id(cls, value: str) -> str:
        if value not in EV_CATALOG:
            raise ValueError(f"Unknown ev_model_id '{value}'. Must match a model in /api/v1/catalog.")
        return value


class HealthResponse(BaseModel):
    ok: bool
    model_loaded: bool
    version: str


class CatalogResponse(BaseModel):
    models: list[dict[str, Any]]
    climates: list[dict[str, Any]]
    driving_mixes: list[dict[str, Any]]
    presets: list[dict[str, Any]]
    pro_csv_schema: dict[str, Any]


class ShapAttributionItem(BaseModel):
    feature: str
    display_label: str
    shap_value: float
    direction: Literal["positive", "negative"]
    explanation: str


class RangeAnalysis(BaseModel):
    claimed_range_km: float
    range_standard: str
    summer_range_km: float
    winter_range_km: float
    city_range_km: float
    highway_range_km: float
    realistic_blended_km: float
    worst_case_condition: Literal["summer", "winter", "city", "highway"]
    worst_case_overstatement_pct: float
    overstatement_pct_by_condition: dict[str, float]


class ForecastPoint(BaseModel):
    month: int
    date_label: str
    soh_projected: float
    soh_lower: float
    soh_upper: float


class WarrantyForecast(BaseModel):
    horizon_months: int
    warranty_cliff_threshold: float
    cliff_crossed: bool
    cliff_month: int | None
    cliff_date_label: str | None
    points: list[ForecastPoint]


class ValuationResult(BaseModel):
    currency: Literal["INR", "USD"]
    currency_symbol: Literal["₹", "$"]
    baseline_market_value: float
    fair_resale_value: float
    value_adjustment: float
    seller_asking_price: float | None
    asking_vs_fair_delta: float | None
    valuation_summary: str


class VehicleProfile(BaseModel):
    model_name: str
    market: Literal["IN", "GLOBAL"]
    battery_capacity_kwh: float
    chemistry: str
    cell_format: str
    cooling: str
    thermal_sensitivity: float
    nominal_voltage_v: float


class BatteryPassport(BaseModel):
    assessment_id: str
    generated_at_utc: str
    vehicle_profile: VehicleProfile
    health_grade: Literal["A", "B", "C", "D"]
    warranty_status: str


class ProTelemetrySeries(BaseModel):
    row_count: int
    cycle_indices: list[int]
    discharge_duration_min: list[float]
    voltage_mean_v: list[float]
    temp_peak_c: list[float]
    voltage_slope: list[float]


class EvidenceExtractResponse(BaseModel):
    evidence_type: Literal["charging_session", "dashboard_photo", "unknown"]
    kwh_added: float | None = None
    soc_start: float | None = None
    soc_end: float | None = None
    charger_type: Literal["AC", "DC"] | None = None
    energy_measured_at: Literal["wall", "charger", "battery"] = "wall"
    odometer_km: float | None = None
    displayed_range_km: float | None = None
    soc_pct: float | None = None
    ambient_temp_c: float | None = None
    extraction_method: Literal["gemini+rapidocr", "rapidocr_only", "manual_fallback"]
    field_confidence: dict[str, float]
    ocr_line_count: int
    exif_signals: dict[str, Any]
    warnings: list[str]


class RedFlagItem(BaseModel):
    code: str
    severity: Literal["moderate", "high"]
    title: str
    detail: str


class RedFlagSummary(BaseModel):
    red_flag_score: int
    risk_level: Literal["Low", "Moderate", "High"]
    flags: list[RedFlagItem]
    checks_run: int


class BuyerVerdict(BaseModel):
    verdict: Literal["BUY", "NEGOTIATE", "WALK_AWAY"]
    headline: str
    recommended_target_price: float
    estimated_replacement_cost: float
    replacement_pct_of_ask: float | None = None
    action_bullets: list[str]


class EvidenceFusionSummary(BaseModel):
    evidence_applied: bool
    evidence_soh_estimate: float | None = None
    ml_half_width: float
    merged_half_width: float
    charging_sessions: list[dict[str, Any]]
    dashboard_proxies: list[dict[str, Any]]


class EvaluateResponse(BaseModel):
    mode: Literal["buyer", "pro"]
    soh_estimate: float
    soh_lower: float
    soh_upper: float
    interval_width: float
    interval_label: str = "90% MAPIE Cross-Conformal Interval"
    confidence_level: float
    uncertainty_posture: Literal["Low", "Moderate", "High"]
    shap_attributions: list[ShapAttributionItem]
    range_analysis: RangeAnalysis
    forecast: WarrantyForecast
    simulated_forecast: WarrantyForecast | None = None
    valuation: ValuationResult
    passport: BatteryPassport
    pro_telemetry: ProTelemetrySeries | None = None
    evidence_fusion: EvidenceFusionSummary | None = None
    red_flags: RedFlagSummary | None = None
    buyer_verdict: BuyerVerdict | None = None
