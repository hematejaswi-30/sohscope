"""Canonical 8-feature contract and dual-mode plain-English SHAP metadata."""

from __future__ import annotations

from typing import Final

FEATURE_COLUMNS: Final[list[str]] = [
    "cycle_progress",
    "discharge_duration_min",
    "voltage_mean_v",
    "voltage_std_v",
    "temp_mean_c",
    "temp_peak_c",
    "delta_temp_c",
    "voltage_slope",
]

FEATURE_BOUNDS: Final[dict[str, tuple[float, float]]] = {
    "cycle_progress": (0.0, 1.5),
    "discharge_duration_min": (15.0, 90.0),
    "voltage_mean_v": (2.8, 4.25),
    "voltage_std_v": (0.02, 0.60),
    "temp_mean_c": (5.0, 65.0),
    "temp_peak_c": (5.0, 75.0),
    "delta_temp_c": (0.0, 35.0),
    "voltage_slope": (-2.5, 0.05),
}

FEATURE_METADATA: Final[dict[str, dict[str, str]]] = {
    "cycle_progress": {
        "pro_label": "Normalized Equivalent Cycle Life",
        "pro_explanation_pos": (
            "Low cumulative equivalent cycle count indicates limited SEI growth and minimal active-lithium inventory loss."
        ),
        "pro_explanation_neg": (
            "High cumulative cycle progress reflects sustained electrochemical wear and progressive capacity fade."
        ),
        "buyer_label": "Cumulative Mileage & Age Wear",
        "buyer_explanation_pos": (
            "Modest age and odometer accumulation leave substantial remaining battery cycle life."
        ),
        "buyer_explanation_neg": (
            "High combined vehicle age and mileage have consumed a meaningful share of rated pack cycles."
        ),
    },
    "discharge_duration_min": {
        "pro_label": "1C-Equivalent Discharge Duration (min)",
        "pro_explanation_pos": (
            "Extended 1C discharge runtime directly reflects high retained usable amp-hour capacity before cutoff."
        ),
        "pro_explanation_neg": (
            "Shortened 1C discharge duration indicates reduced usable energy storage and earlier cutoff."
        ),
        "buyer_label": "Full-Charge Usable Energy Window",
        "buyer_explanation_pos": (
            "Sustained discharge duration shows the pack still holds energy close to factory capacity."
        ),
        "buyer_explanation_neg": (
            "Shorter estimated discharge window points to noticeable usable capacity shrinkage."
        ),
    },
    "voltage_mean_v": {
        "pro_label": "Mean Discharge Voltage (V)",
        "pro_explanation_pos": (
            "Higher average discharge voltage plateau confirms low ohmic resistance and healthy electrode kinetics."
        ),
        "pro_explanation_neg": (
            "Depressed average discharge voltage signals elevated internal polarization under load."
        ),
        "buyer_label": "Under-Load Voltage Stability",
        "buyer_explanation_pos": (
            "Strong operating voltage stability suggests low internal resistance and brisk power delivery."
        ),
        "buyer_explanation_neg": (
            "Lower average operating voltage suggests rising internal resistance under driving load."
        ),
    },
    "voltage_std_v": {
        "pro_label": "Discharge Voltage Spread (V)",
        "pro_explanation_pos": (
            "Consistent discharge voltage curve profile aligns with balanced, low-polarization cell behavior."
        ),
        "pro_explanation_neg": (
            "Shifted discharge voltage spread indicates steeper end-of-discharge knee or impedance polarization."
        ),
        "buyer_label": "Discharge Curve Smoothness",
        "buyer_explanation_pos": (
            "Smooth voltage delivery profile indicates predictable energy release across the drive cycle."
        ),
        "buyer_explanation_neg": (
            "Uneven discharge curve profile reflects heightened sensitivity as state-of-charge drops."
        ),
    },
    "temp_mean_c": {
        "pro_label": "Mean Cell Temperature (°C)",
        "pro_explanation_pos": (
            "Moderate mean cell temperature limits Arrhenius side-reaction rates and supports healthy ion transport."
        ),
        "pro_explanation_neg": (
            "Elevated mean operating temperature accelerates electrolyte decomposition and SEI thickening."
        ),
        "buyer_label": "Climate & Thermal Operating Baseline",
        "buyer_explanation_pos": (
            "Favorable ambient climate and thermal management keep cell aging stress in check."
        ),
        "buyer_explanation_neg": (
            "Warm ambient climate or frequent fast-charge heat raises cumulative thermal aging stress."
        ),
    },
    "temp_peak_c": {
        "pro_label": "Peak Cell Temperature (°C)",
        "pro_explanation_pos": (
            "Controlled peak discharge temperature shows minimal resistive Joule heating at the cell level."
        ),
        "pro_explanation_neg": (
            "High peak cell temperature points to elevated internal resistance heating during discharge."
        ),
        "buyer_label": "Peak Heat Stress Exposure",
        "buyer_explanation_pos": (
            "Low peak thermal excursions reduce risk of accelerated heat-driven capacity fade."
        ),
        "buyer_explanation_neg": (
            "Higher peak thermal stress from climate or rapid charging weighs on long-term pack health."
        ),
    },
    "delta_temp_c": {
        "pro_label": "Cycle Thermal Rise ΔT (°C)",
        "pro_explanation_pos": (
            "Small self-heating ΔT across discharge indicates low internal impedance (I²R) losses."
        ),
        "pro_explanation_neg": (
            "Large self-heating ΔT across discharge indicates rising internal resistance and wasted heat."
        ),
        "buyer_label": "Driving Heat Buildup",
        "buyer_explanation_pos": (
            "Low heat buildup under load points to an efficient, low-resistance battery pack."
        ),
        "buyer_explanation_neg": (
            "Elevated heat buildup under load reflects higher internal resistance and fast-charge wear."
        ),
    },
    "voltage_slope": {
        "pro_label": "Initial Voltage Sag Slope (V/min)",
        "pro_explanation_pos": (
            "Gentle initial voltage sag slope confirms low DC internal resistance at discharge onset."
        ),
        "pro_explanation_neg": (
            "Steeper initial voltage sag slope reflects increased ohmic/charge-transfer impedance."
        ),
        "buyer_label": "Initial Acceleration Sag",
        "buyer_explanation_pos": (
            "Minimal initial voltage dip under load signals crisp, healthy pack response."
        ),
        "buyer_explanation_neg": (
            "Sharper initial voltage dip points to higher internal resistance from aging or fast charging."
        ),
    },
}
