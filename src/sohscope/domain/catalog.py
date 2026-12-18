"""EV catalog (15 Indian INR & Global USD models), climate/driving enums, demo presets, and Pro CSV schema metadata."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any, Final, Literal


@dataclass(frozen=True)
class EVModel:
    id: str
    model_name: str
    market: Literal["IN", "GLOBAL"]
    currency: Literal["INR", "USD"]
    currency_symbol: Literal["₹", "$"]
    battery_capacity_kwh: float
    chemistry: str
    cell_format: str
    nominal_voltage_v: float
    cooling: str
    claimed_range_km: float
    range_standard: Literal["ARAI", "MIDC", "EPA", "WLTP"]
    baseline_used_price: float
    thermal_sensitivity: float
    fast_charge_sensitivity: float
    chem_cycle_life_km: float
    base_annual_fade_pct: float
    heat_pump: bool = False

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class ClimateProfile:
    id: Literal["temperate", "moderate", "hot_humid", "extreme_seasonal", "cold_winter"]
    label: str
    ambient_temp_c: float
    thermal_factor: float

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class DrivingMixProfile:
    id: Literal["city_heavy", "mixed", "highway_heavy"]
    label: str
    hwy_bias: float

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class DemoPreset:
    id: str
    label: str
    market: Literal["IN", "GLOBAL"]
    description: str
    ev_model_id: str
    age_years: float
    odometer_km: float
    fast_charging_pct: float
    city_climate: Literal["temperate", "moderate", "hot_humid", "extreme_seasonal", "cold_winter"]
    driving_mix: Literal["city_heavy", "mixed", "highway_heavy"]
    seller_asking_price: float

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


EV_MODELS_LIST: Final[list[EVModel]] = [
    # --- 8 Indian EVs (INR) ---
    EVModel(
        id="tata_tiago_ev_lr",
        model_name="Tata Tiago EV LR",
        market="IN",
        currency="INR",
        currency_symbol="₹",
        battery_capacity_kwh=24.0,
        chemistry="LFP",
        cell_format="Prismatic",
        nominal_voltage_v=320.0,
        cooling="Liquid",
        claimed_range_km=285.0,
        range_standard="MIDC",
        baseline_used_price=680000.0,
        thermal_sensitivity=0.85,
        fast_charge_sensitivity=0.90,
        chem_cycle_life_km=230000.0,
        base_annual_fade_pct=1.45,
        heat_pump=False,
    ),
    EVModel(
        id="tata_nexon_ev_mr",
        model_name="Tata Nexon EV MR",
        market="IN",
        currency="INR",
        currency_symbol="₹",
        battery_capacity_kwh=30.0,
        chemistry="LFP",
        cell_format="Prismatic",
        nominal_voltage_v=320.0,
        cooling="Liquid",
        claimed_range_km=312.0,
        range_standard="ARAI",
        baseline_used_price=850000.0,
        thermal_sensitivity=0.85,
        fast_charge_sensitivity=0.85,
        chem_cycle_life_km=240000.0,
        base_annual_fade_pct=1.40,
        heat_pump=False,
    ),
    EVModel(
        id="tata_nexon_ev_lr",
        model_name="Tata Nexon EV LR",
        market="IN",
        currency="INR",
        currency_symbol="₹",
        battery_capacity_kwh=40.2,
        chemistry="LFP",
        cell_format="Prismatic",
        nominal_voltage_v=320.0,
        cooling="Liquid",
        claimed_range_km=465.0,
        range_standard="MIDC",
        baseline_used_price=1250000.0,
        thermal_sensitivity=0.85,
        fast_charge_sensitivity=0.85,
        chem_cycle_life_km=250000.0,
        base_annual_fade_pct=1.40,
        heat_pump=False,
    ),
    EVModel(
        id="mahindra_xuv400",
        model_name="Mahindra XUV400 EL Pro",
        market="IN",
        currency="INR",
        currency_symbol="₹",
        battery_capacity_kwh=39.4,
        chemistry="NMC",
        cell_format="Prismatic",
        nominal_voltage_v=350.0,
        cooling="Liquid",
        claimed_range_km=456.0,
        range_standard="MIDC",
        baseline_used_price=1320000.0,
        thermal_sensitivity=1.05,
        fast_charge_sensitivity=1.05,
        chem_cycle_life_km=180000.0,
        base_annual_fade_pct=1.95,
        heat_pump=False,
    ),
    EVModel(
        id="mg_zs_ev",
        model_name="MG ZS EV",
        market="IN",
        currency="INR",
        currency_symbol="₹",
        battery_capacity_kwh=50.3,
        chemistry="NMC",
        cell_format="Prismatic",
        nominal_voltage_v=350.0,
        cooling="Liquid",
        claimed_range_km=461.0,
        range_standard="ARAI",
        baseline_used_price=1500000.0,
        thermal_sensitivity=1.00,
        fast_charge_sensitivity=1.00,
        chem_cycle_life_km=190000.0,
        base_annual_fade_pct=1.85,
        heat_pump=False,
    ),
    EVModel(
        id="byd_atto_3",
        model_name="BYD Atto 3",
        market="IN",
        currency="INR",
        currency_symbol="₹",
        battery_capacity_kwh=60.48,
        chemistry="LFP (Blade)",
        cell_format="Blade Prismatic",
        nominal_voltage_v=403.0,
        cooling="Liquid",
        claimed_range_km=521.0,
        range_standard="ARAI",
        baseline_used_price=2100000.0,
        thermal_sensitivity=0.80,
        fast_charge_sensitivity=0.80,
        chem_cycle_life_km=270000.0,
        base_annual_fade_pct=1.30,
        heat_pump=False,
    ),
    EVModel(
        id="hyundai_kona_in",
        model_name="Hyundai Kona Electric India",
        market="IN",
        currency="INR",
        currency_symbol="₹",
        battery_capacity_kwh=39.2,
        chemistry="NMC",
        cell_format="Pouch",
        nominal_voltage_v=327.0,
        cooling="Liquid",
        claimed_range_km=452.0,
        range_standard="ARAI",
        baseline_used_price=1250000.0,
        thermal_sensitivity=1.08,
        fast_charge_sensitivity=1.10,
        chem_cycle_life_km=175000.0,
        base_annual_fade_pct=2.00,
        heat_pump=False,
    ),
    EVModel(
        id="hyundai_ioniq5_in",
        model_name="Hyundai Ioniq 5 India",
        market="IN",
        currency="INR",
        currency_symbol="₹",
        battery_capacity_kwh=72.6,
        chemistry="NMC",
        cell_format="Pouch",
        nominal_voltage_v=653.0,
        cooling="Liquid",
        claimed_range_km=631.0,
        range_standard="ARAI",
        baseline_used_price=3600000.0,
        thermal_sensitivity=1.00,
        fast_charge_sensitivity=1.08,
        chem_cycle_life_km=200000.0,
        base_annual_fade_pct=1.80,
        heat_pump=False,
    ),
    # --- 7 Global EVs (USD) ---
    EVModel(
        id="tesla_model3_rwd",
        model_name="Tesla Model 3 RWD",
        market="GLOBAL",
        currency="USD",
        currency_symbol="$",
        battery_capacity_kwh=60.0,
        chemistry="LFP",
        cell_format="Prismatic",
        nominal_voltage_v=345.0,
        cooling="Liquid + Heat Pump",
        claimed_range_km=438.0,
        range_standard="EPA",
        baseline_used_price=25500.0,
        thermal_sensitivity=0.85,
        fast_charge_sensitivity=0.85,
        chem_cycle_life_km=260000.0,
        base_annual_fade_pct=1.35,
        heat_pump=True,
    ),
    EVModel(
        id="tesla_model3_lr",
        model_name="Tesla Model 3 Long Range",
        market="GLOBAL",
        currency="USD",
        currency_symbol="$",
        battery_capacity_kwh=78.0,
        chemistry="NCA/NMC",
        cell_format="Cylindrical 2170",
        nominal_voltage_v=355.0,
        cooling="Liquid + Heat Pump",
        claimed_range_km=550.0,
        range_standard="EPA",
        baseline_used_price=29000.0,
        thermal_sensitivity=1.00,
        fast_charge_sensitivity=1.05,
        chem_cycle_life_km=210000.0,
        base_annual_fade_pct=1.80,
        heat_pump=True,
    ),
    EVModel(
        id="tesla_model_y_lr",
        model_name="Tesla Model Y Long Range",
        market="GLOBAL",
        currency="USD",
        currency_symbol="$",
        battery_capacity_kwh=78.0,
        chemistry="NCA/NMC",
        cell_format="Cylindrical 2170",
        nominal_voltage_v=355.0,
        cooling="Liquid + Heat Pump",
        claimed_range_km=515.0,
        range_standard="EPA",
        baseline_used_price=31500.0,
        thermal_sensitivity=1.00,
        fast_charge_sensitivity=1.05,
        chem_cycle_life_km=210000.0,
        base_annual_fade_pct=1.85,
        heat_pump=True,
    ),
    EVModel(
        id="nissan_leaf_40",
        model_name="Nissan Leaf 40 kWh",
        market="GLOBAL",
        currency="USD",
        currency_symbol="$",
        battery_capacity_kwh=40.0,
        chemistry="LMO/NMC",
        cell_format="Pouch",
        nominal_voltage_v=350.0,
        cooling="Air-Cooled (Passive)",
        claimed_range_km=240.0,
        range_standard="EPA",
        baseline_used_price=14000.0,
        thermal_sensitivity=1.65,
        fast_charge_sensitivity=1.45,
        chem_cycle_life_km=150000.0,
        base_annual_fade_pct=3.20,
        heat_pump=False,
    ),
    EVModel(
        id="hyundai_ioniq5_global",
        model_name="Hyundai Ioniq 5 Global LR",
        market="GLOBAL",
        currency="USD",
        currency_symbol="$",
        battery_capacity_kwh=77.4,
        chemistry="NMC",
        cell_format="Pouch",
        nominal_voltage_v=697.0,
        cooling="Liquid + Heat Pump",
        claimed_range_km=488.0,
        range_standard="EPA",
        baseline_used_price=30500.0,
        thermal_sensitivity=1.00,
        fast_charge_sensitivity=1.08,
        chem_cycle_life_km=205000.0,
        base_annual_fade_pct=1.80,
        heat_pump=True,
    ),
    EVModel(
        id="vw_id4_pro",
        model_name="Volkswagen ID.4 Pro",
        market="GLOBAL",
        currency="USD",
        currency_symbol="$",
        battery_capacity_kwh=82.0,
        chemistry="NMC",
        cell_format="Pouch",
        nominal_voltage_v=352.0,
        cooling="Liquid",
        claimed_range_km=468.0,
        range_standard="EPA",
        baseline_used_price=24500.0,
        thermal_sensitivity=1.02,
        fast_charge_sensitivity=1.02,
        chem_cycle_life_km=195000.0,
        base_annual_fade_pct=1.90,
        heat_pump=False,
    ),
    EVModel(
        id="chevy_bolt_ev",
        model_name="Chevrolet Bolt EV",
        market="GLOBAL",
        currency="USD",
        currency_symbol="$",
        battery_capacity_kwh=65.0,
        chemistry="NMC",
        cell_format="Pouch",
        nominal_voltage_v=350.0,
        cooling="Liquid",
        claimed_range_km=417.0,
        range_standard="EPA",
        baseline_used_price=17500.0,
        thermal_sensitivity=1.02,
        fast_charge_sensitivity=0.95,
        chem_cycle_life_km=195000.0,
        base_annual_fade_pct=1.85,
        heat_pump=False,
    ),
]

EV_CATALOG: Final[dict[str, EVModel]] = {ev.id: ev for ev in EV_MODELS_LIST}

CLIMATES_LIST: Final[list[ClimateProfile]] = [
    ClimateProfile(id="temperate", label="Temperate (20 °C)", ambient_temp_c=20.0, thermal_factor=0.90),
    ClimateProfile(id="moderate", label="Moderate (26 °C)", ambient_temp_c=26.0, thermal_factor=1.00),
    ClimateProfile(id="hot_humid", label="Hot & Humid (32 °C)", ambient_temp_c=32.0, thermal_factor=1.20),
    ClimateProfile(
        id="extreme_seasonal",
        label="Extreme Seasonal (33 °C Peak / Cold Winter)",
        ambient_temp_c=33.0,
        thermal_factor=1.25,
    ),
    ClimateProfile(id="cold_winter", label="Cold Winter (8 °C)", ambient_temp_c=8.0, thermal_factor=1.10),
]

CLIMATES: Final[dict[str, ClimateProfile]] = {c.id: c for c in CLIMATES_LIST}

DRIVING_MIXES_LIST: Final[list[DrivingMixProfile]] = [
    DrivingMixProfile(id="city_heavy", label="City-Heavy (Regen Rich)", hwy_bias=0.20),
    DrivingMixProfile(id="mixed", label="Mixed Commute", hwy_bias=0.50),
    DrivingMixProfile(id="highway_heavy", label="Highway-Heavy (Sustained Speed)", hwy_bias=0.80),
]

DRIVING_MIXES: Final[dict[str, DrivingMixProfile]] = {d.id: d for d in DRIVING_MIXES_LIST}

DEMO_PRESETS: Final[list[DemoPreset]] = [
    DemoPreset(
        id="mumbai_fast_charger",
        label="Mumbai Heavy Fast-Charger (INR)",
        market="IN",
        description="Tata Nexon EV LR with 65% DC fast charging in hot/humid coastal traffic and highway runs.",
        ev_model_id="tata_nexon_ev_lr",
        age_years=3.5,
        odometer_km=58000.0,
        fast_charging_pct=65.0,
        city_climate="hot_humid",
        driving_mix="highway_heavy",
        seller_asking_price=1220000.0,
    ),
    DemoPreset(
        id="delhi_extreme_commuter",
        label="Delhi Extreme-Season Commuter (INR)",
        market="IN",
        description="MG ZS EV facing intense summer heat & chilly winter mornings in NCR stop-and-go commute.",
        ev_model_id="mg_zs_ev",
        age_years=4.0,
        odometer_km=45000.0,
        fast_charging_pct=30.0,
        city_climate="extreme_seasonal",
        driving_mix="city_heavy",
        seller_asking_price=1520000.0,
    ),
    DemoPreset(
        id="california_lfp_mileage",
        label="California High-Mileage LFP (USD)",
        market="GLOBAL",
        description="Tesla Model 3 RWD (LFP) with 95,000 km demonstrating LFP durability in moderate climate.",
        ev_model_id="tesla_model3_rwd",
        age_years=3.0,
        odometer_km=95000.0,
        fast_charging_pct=40.0,
        city_climate="moderate",
        driving_mix="mixed",
        seller_asking_price=24500.0,
    ),
    DemoPreset(
        id="phoenix_air_cooled_leaf",
        label="Phoenix Heat-Stressed Leaf (USD)",
        market="GLOBAL",
        description="Passive air-cooled Nissan Leaf 40 kWh in hot climate showing thermal fade & 70% cliff risk.",
        ev_model_id="nissan_leaf_40",
        age_years=5.5,
        odometer_km=88000.0,
        fast_charging_pct=55.0,
        city_climate="hot_humid",
        driving_mix="mixed",
        seller_asking_price=13500.0,
    ),
]

PRO_CSV_SCHEMA: Final[dict[str, Any]] = {
    "max_file_bytes": 2_097_152,
    "min_rows": 3,
    "max_rows": 5000,
    "max_columns": 32,
    "encoding": "utf-8",
    "required_columns": [
        {
            "name": "cycle_index",
            "type": "int",
            "unit": "cycles",
            "min": 1,
            "max": 10000,
            "meaning": "Monotonically non-decreasing discharge cycle index",
        },
        {
            "name": "discharge_duration_min",
            "type": "float",
            "unit": "min",
            "min": 15.0,
            "max": 90.0,
            "meaning": "1C-equivalent discharge duration",
        },
        {
            "name": "voltage_mean_v",
            "type": "float",
            "unit": "V",
            "min": 2.80,
            "max": 4.25,
            "meaning": "Mean cell discharge voltage",
        },
        {
            "name": "voltage_std_v",
            "type": "float",
            "unit": "V",
            "min": 0.02,
            "max": 0.60,
            "meaning": "Discharge voltage standard deviation",
        },
        {
            "name": "temp_mean_c",
            "type": "float",
            "unit": "°C",
            "min": 5.0,
            "max": 65.0,
            "meaning": "Mean cell temperature during discharge",
        },
        {
            "name": "temp_peak_c",
            "type": "float",
            "unit": "°C",
            "min": 5.0,
            "max": 75.0,
            "meaning": "Peak cell temperature (>= temp_mean_c)",
        },
        {
            "name": "delta_temp_c",
            "type": "float",
            "unit": "°C",
            "min": 0.0,
            "max": 35.0,
            "meaning": "Temperature rise during discharge",
        },
        {
            "name": "voltage_slope",
            "type": "float",
            "unit": "V/min",
            "min": -2.50,
            "max": 0.05,
            "meaning": "Initial discharge voltage sag slope",
        },
    ],
    "optional_columns": [
        "measured_capacity_pct",
        "internal_resistance_mohm",
    ],
}


def get_ev_model(ev_model_id: str) -> EVModel:
    if ev_model_id not in EV_CATALOG:
        raise ValueError(f"Unknown ev_model_id: {ev_model_id!r}")
    return EV_CATALOG[ev_model_id]


def get_climate(climate_id: str) -> ClimateProfile:
    if climate_id not in CLIMATES:
        raise ValueError(f"Unknown city_climate: {climate_id!r}")
    return CLIMATES[climate_id]


def get_driving_mix(driving_mix_id: str) -> DrivingMixProfile:
    if driving_mix_id not in DRIVING_MIXES:
        raise ValueError(f"Unknown driving_mix: {driving_mix_id!r}")
    return DRIVING_MIXES[driving_mix_id]
