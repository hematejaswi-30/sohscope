"""SoHScope domain engine: EV catalog, Vehicle-to-Cell mapper, Pro CSV validator, range/cliff physics, and valuation."""

from sohscope.domain.catalog import (
    CLIMATES,
    DEMO_PRESETS,
    DRIVING_MIXES,
    EV_CATALOG,
    PRO_CSV_SCHEMA,
    ClimateProfile,
    DemoPreset,
    DrivingMixProfile,
    EVModel,
    get_climate,
    get_driving_mix,
    get_ev_model,
)
from sohscope.domain.mapper import compute_proxy_margin_pct, map_buyer_to_features
from sohscope.domain.physics import compute_range_analysis, compute_warranty_forecast
from sohscope.domain.pro_csv import ProCSVValidationError, parse_and_validate_pro_csv
from sohscope.domain.valuation import compute_battery_passport, compute_valuation

__all__ = [
    "CLIMATES",
    "DEMO_PRESETS",
    "DRIVING_MIXES",
    "EV_CATALOG",
    "PRO_CSV_SCHEMA",
    "ClimateProfile",
    "DemoPreset",
    "DrivingMixProfile",
    "EVModel",
    "ProCSVValidationError",
    "compute_battery_passport",
    "compute_proxy_margin_pct",
    "compute_range_analysis",
    "compute_valuation",
    "compute_warranty_forecast",
    "get_climate",
    "get_driving_mix",
    "get_ev_model",
    "map_buyer_to_features",
    "parse_and_validate_pro_csv",
]
