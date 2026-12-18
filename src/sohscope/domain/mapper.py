"""Buyer Mode Vehicle-to-Cell Mapper converting EV context to the 8 canonical ML features."""

from __future__ import annotations

import numpy as np

from sohscope.domain.catalog import ClimateProfile, DrivingMixProfile, EVModel
from sohscope.ml.features import FEATURE_COLUMNS


def map_buyer_to_features(
    ev: EVModel,
    age_years: float,
    odometer_km: float,
    fast_charging_pct: float,
    climate: ClimateProfile,
    driving: DrivingMixProfile,
) -> dict[str, float]:
    """Deterministically map Buyer Mode vehicle/usage inputs into canonical 8 ML features."""
    fc_frac = fast_charging_pct / 100.0

    stress_mult = (
        (0.65 + 0.35 * ev.thermal_sensitivity * climate.thermal_factor)
        * (1.0 + 0.35 * fc_frac * ev.fast_charge_sensitivity)
        * (1.0 + 0.08 * driving.hwy_bias)
    )

    eff_cycle = min(
        1.15,
        (0.35 * (age_years / 10.0) + 0.65 * (odometer_km / ev.chem_cycle_life_km)) * stress_mult,
    )

    cycle_progress = round(float(eff_cycle), 4)
    discharge_duration_min = round(float(np.clip(59.5 - 21.0 * eff_cycle, 37.0, 61.0)), 3)
    voltage_mean_v = round(
        float(np.clip(3.745 - 0.14 * eff_cycle - 0.03 * fc_frac, 3.42, 3.76)),
        4,
    )
    voltage_std_v = round(float(np.clip(0.242 - 0.020 * eff_cycle, 0.215, 0.255)), 4)
    temp_mean_c = round(
        float(
            np.clip(
                0.65 * 39.5 + 0.35 * climate.ambient_temp_c + 2.5 * fc_frac * ev.fast_charge_sensitivity,
                29.0,
                43.0,
            )
        ),
        2,
    )
    delta_temp_c = round(
        float(np.clip(1.6 + 6.5 * eff_cycle + 2.2 * fc_frac * ev.thermal_sensitivity, 1.0, 17.0)),
        2,
    )
    temp_peak_c = round(float(np.clip(temp_mean_c + 0.55 * delta_temp_c, 33.0, 45.0)), 2)
    voltage_slope = round(
        float(np.clip(-0.30 - 0.38 * eff_cycle - 0.05 * fc_frac, -0.75, -0.14)),
        4,
    )

    mapped = {
        "cycle_progress": cycle_progress,
        "discharge_duration_min": discharge_duration_min,
        "voltage_mean_v": voltage_mean_v,
        "voltage_std_v": voltage_std_v,
        "temp_mean_c": temp_mean_c,
        "temp_peak_c": temp_peak_c,
        "delta_temp_c": delta_temp_c,
        "voltage_slope": voltage_slope,
    }
    return {col: mapped[col] for col in FEATURE_COLUMNS}


def compute_proxy_margin_pct(
    ev: EVModel,
    age_years: float,
    odometer_km: float,
) -> float:
    """Compute Buyer Mode epistemic proxy margin added symmetrically to conformal bounds."""
    margin = 1.6
    if age_years >= 5.0 or odometer_km >= 100000.0:
        margin += 0.4
    if "Air-Cooled" in ev.cooling:
        margin += 0.8
    return round(margin, 2)
