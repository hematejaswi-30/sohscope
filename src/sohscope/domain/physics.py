"""Real-world range physics ('Dashboard Lie Detector') and 36-month degradation cliff forecasting."""

from __future__ import annotations

from datetime import date, datetime, timezone
from typing import Any, Final

from sohscope.domain.catalog import ClimateProfile, DrivingMixProfile, EVModel

STANDARD_BASELINE_FACTORS: Final[dict[str, float]] = {
    "ARAI": 0.78,
    "MIDC": 0.78,
    "WLTP": 0.85,
    "EPA": 0.95,
}

WARRANTY_CLIFF_THRESHOLD: Final[float] = 70.0
FORECAST_HORIZON_MONTHS: Final[int] = 36


def _month_date_label(start_utc: datetime, month_offset: int) -> str:
    total_months = start_utc.year * 12 + (start_utc.month - 1) + month_offset
    year, month_zero = divmod(total_months, 12)
    return date(year, month_zero + 1, 1).strftime("%b %Y")


def compute_range_analysis(
    ev: EVModel,
    soh_estimate: float,
    climate: ClimateProfile,
) -> dict[str, Any]:
    """Compute Dashboard Lie Detector real-world range and overstatement percentages."""
    std_factor = STANDARD_BASELINE_FACTORS.get(ev.range_standard, 0.85)
    soh_frac = max(0.0, min(1.0, soh_estimate / 100.0))
    base_real_km = ev.claimed_range_km * std_factor * soh_frac

    summer_mult = 0.85 if climate.id in ("hot_humid", "extreme_seasonal") else 0.94
    if climate.id in ("extreme_seasonal", "cold_winter"):
        winter_mult = 0.76 if ev.heat_pump else 0.65
    else:
        winter_mult = 0.84 if ev.heat_pump else 0.76
    city_mult = 1.08
    highway_mult = 0.76

    summer_range_km = max(1.0, round(base_real_km * summer_mult, 1))
    winter_range_km = max(1.0, round(base_real_km * winter_mult, 1))
    city_range_km = max(1.0, round(base_real_km * city_mult, 1))
    highway_range_km = max(1.0, round(base_real_km * highway_mult, 1))

    realistic_blended_km = max(
        1.0,
        round(
            0.45 * city_range_km
            + 0.30 * highway_range_km
            + 0.15 * summer_range_km
            + 0.10 * winter_range_km,
            1,
        ),
    )

    condition_ranges = {
        "summer": summer_range_km,
        "winter": winter_range_km,
        "city": city_range_km,
        "highway": highway_range_km,
    }
    overstatement_pct_by_condition = {
        cond: round((1.0 - km / ev.claimed_range_km) * 100.0, 1)
        for cond, km in condition_ranges.items()
    }

    worst_case_condition = min(
        ("winter", "highway", "summer", "city"),
        key=lambda cond: condition_ranges[cond],
    )
    worst_case_overstatement_pct = overstatement_pct_by_condition[worst_case_condition]

    return {
        "claimed_range_km": round(ev.claimed_range_km, 1),
        "range_standard": ev.range_standard,
        "summer_range_km": summer_range_km,
        "winter_range_km": winter_range_km,
        "city_range_km": city_range_km,
        "highway_range_km": highway_range_km,
        "realistic_blended_km": realistic_blended_km,
        "worst_case_condition": worst_case_condition,
        "worst_case_overstatement_pct": worst_case_overstatement_pct,
        "overstatement_pct_by_condition": overstatement_pct_by_condition,
    }


def compute_warranty_forecast(
    ev: EVModel,
    soh_estimate: float,
    soh_lower: float,
    soh_upper: float,
    fast_charging_pct: float,
    climate: ClimateProfile,
    driving: DrivingMixProfile,
    start_dt_utc: datetime | None = None,
) -> dict[str, Any]:
    """Project 0..36 month SoH trajectory with expanding conformal interval and 70% cliff detection."""
    anchor_dt = start_dt_utc or datetime.now(timezone.utc)
    fc_frac = max(0.0, min(1.0, fast_charging_pct / 100.0))

    annual_fade = (
        ev.base_annual_fade_pct
        * (0.75 + 0.25 * climate.thermal_factor)
        * (0.80 + 0.65 * fc_frac * ev.fast_charge_sensitivity)
        * (1.0 + 0.10 * driving.hwy_bias)
    )
    monthly_fade_pct = annual_fade / 12.0
    base_half_width = max(0.0, (soh_upper - soh_lower) / 2.0)

    points: list[dict[str, Any]] = []
    cliff_crossed = False
    cliff_month: int | None = None
    cliff_date_label: str | None = None

    for month in range(FORECAST_HORIZON_MONTHS + 1):
        date_label = _month_date_label(anchor_dt, month)
        if month == 0:
            soh_proj = round(float(soh_estimate), 2)
            lo_m = round(float(soh_lower), 2)
            hi_m = round(float(soh_upper), 2)
        else:
            soh_proj = round(max(0.0, float(soh_estimate) - month * monthly_fade_pct), 2)
            hw_m = base_half_width * (1.0 + 0.015 * month)
            lo_m = round(max(0.0, min(soh_proj, soh_proj - hw_m)), 2)
            hi_m = round(min(100.0, max(soh_proj, soh_proj + hw_m)), 2)

        points.append(
            {
                "month": month,
                "date_label": date_label,
                "soh_projected": soh_proj,
                "soh_lower": lo_m,
                "soh_upper": hi_m,
            }
        )

        if not cliff_crossed and soh_proj < WARRANTY_CLIFF_THRESHOLD:
            cliff_crossed = True
            cliff_month = month
            cliff_date_label = date_label

    return {
        "horizon_months": FORECAST_HORIZON_MONTHS,
        "warranty_cliff_threshold": WARRANTY_CLIFF_THRESHOLD,
        "cliff_crossed": cliff_crossed,
        "cliff_month": cliff_month,
        "cliff_date_label": cliff_date_label,
        "points": points,
    }
