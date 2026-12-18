"""Evidence-based SoH fusion, Seller Claim Red-Flag Checker, and Buy/Negotiate/Walk-Away Verdict."""

from __future__ import annotations

import math
from typing import Any, Literal

from sohscope.domain.catalog import ClimateProfile, EVModel
from sohscope.domain.physics import compute_range_analysis
from sohscope.domain.valuation import format_market_price

SIGMA_SYSTEMATIC_FLOOR = 2.0  # Shared BMS SoC / nominal-capacity floor (% SoH)
Z_90 = 1.645

ENERGY_MEASUREMENT_EFFICIENCY: dict[str, tuple[float, float]] = {
    "wall": (0.89, 0.04),
    "charger": (0.96, 0.02),
    "battery": (1.00, 0.01),
}


def compute_charging_session_soh(
    ev: EVModel,
    *,
    kwh_added: float,
    soc_start: float,
    soc_end: float,
    energy_measured_at: Literal["wall", "charger", "battery"] = "wall",
) -> dict[str, Any]:
    """Compute usable capacity SoH and smooth uncertainty from a charging session."""
    soc_span = max(1.0, soc_end - soc_start)
    eff, sigma_eff = ENERGY_MEASUREMENT_EFFICIENCY.get(energy_measured_at, (0.89, 0.04))

    usable_kwh = (kwh_added * eff) / (soc_span / 100.0)
    raw_soh = (usable_kwh / ev.battery_capacity_kwh) * 100.0
    clamped_soh = max(35.0, min(105.0, raw_soh))

    # Smooth error propagation: ~1.4 / soc_span relative SoC endpoint error + efficiency variance
    rel_soc_err = 1.4 / max(5.0, soc_span)
    rel_eff_err = sigma_eff / eff
    rel_total = math.sqrt(rel_soc_err**2 + rel_eff_err**2)
    sigma_session = max(SIGMA_SYSTEMATIC_FLOOR, clamped_soh * rel_total)

    return {
        "usable_kwh": round(usable_kwh, 2),
        "raw_soh_pct": round(raw_soh, 2),
        "soh_pct": round(clamped_soh, 2),
        "sigma_pct": round(sigma_session, 2),
        "soc_span_pct": round(soc_span, 2),
        "efficiency_factor": eff,
        "energy_measured_at": energy_measured_at,
    }


def compute_dashboard_range_soh(
    ev: EVModel,
    climate: ClimateProfile,
    *,
    displayed_range_km: float,
    soc_pct: float,
) -> dict[str, Any]:
    """Estimate low-weight SoH proxy from dashboard displayed range and current SoC."""
    implied_full_range_km = displayed_range_km / max(0.05, soc_pct / 100.0)
    baseline_100 = compute_range_analysis(ev=ev, soh_estimate=100.0, climate=climate)["realistic_blended_km"]
    raw_soh = (implied_full_range_km / max(50.0, baseline_100)) * 100.0
    clamped_soh = max(40.0, min(105.0, raw_soh))

    return {
        "implied_full_range_km": round(implied_full_range_km, 1),
        "baseline_real_range_km": round(baseline_100, 1),
        "raw_soh_pct": round(raw_soh, 2),
        "soh_pct": round(clamped_soh, 2),
        "sigma_pct": 10.0,  # Guess-O-Meter reflects recent driving style -> low fusion weight
    }


def fuse_ml_and_evidence_soh(
    *,
    ev: EVModel,
    climate: ClimateProfile,
    ml_soh_estimate: float,
    ml_soh_lower: float,
    ml_soh_upper: float,
    evidence_items: list[dict[str, Any]] | None,
) -> dict[str, Any]:
    """Fuse MAPIE conformal prediction with uploaded charging/dashboard evidence."""
    items = evidence_items or []
    ml_half_width = max(1.0, (ml_soh_upper - ml_soh_lower) / 2.0)
    sigma_ml = max(1.5, ml_half_width / Z_90)

    charging_estimates: list[dict[str, Any]] = []
    dashboard_estimates: list[dict[str, Any]] = []

    for item in items:
        kwh = item.get("kwh_added")
        s_start = item.get("soc_start")
        s_end = item.get("soc_end")
        if kwh is not None and s_start is not None and s_end is not None and float(s_end) > float(s_start):
            charging_estimates.append(
                compute_charging_session_soh(
                    ev,
                    kwh_added=float(kwh),
                    soc_start=float(s_start),
                    soc_end=float(s_end),
                    energy_measured_at=item.get("energy_measured_at") or "wall",
                )
            )
            continue

        disp_range = item.get("displayed_range_km")
        soc_pct = item.get("soc_pct")
        if disp_range is not None and soc_pct is not None and float(soc_pct) > 0:
            dashboard_estimates.append(
                compute_dashboard_range_soh(
                    ev,
                    climate,
                    displayed_range_km=float(disp_range),
                    soc_pct=float(soc_pct),
                )
            )

    if not charging_estimates and not dashboard_estimates:
        return {
            "soh_estimate": round(ml_soh_estimate, 2),
            "soh_lower": round(ml_soh_lower, 2),
            "soh_upper": round(ml_soh_upper, 2),
            "interval_width": round(ml_soh_upper - ml_soh_lower, 2),
            "interval_label": "90% MAPIE Cross-Conformal Interval",
            "evidence_applied": False,
            "evidence_soh_estimate": None,
            "ml_half_width": round(ml_half_width, 2),
            "merged_half_width": round(ml_half_width, 2),
            "charging_sessions": [],
            "dashboard_proxies": [],
        }

    # Combine random-measurement variances across sessions, keeping shared systematic floor
    inv_var_ev = 0.0
    weighted_sum_ev = 0.0

    for cs in charging_estimates:
        var_rand = max(0.25, cs["sigma_pct"] ** 2 - SIGMA_SYSTEMATIC_FLOOR**2)
        w = 1.0 / var_rand
        inv_var_ev += w
        weighted_sum_ev += cs["soh_pct"] * w

    for ds in dashboard_estimates:
        var_rand = max(1.0, ds["sigma_pct"] ** 2 - SIGMA_SYSTEMATIC_FLOOR**2)
        w = 1.0 / var_rand
        inv_var_ev += w
        weighted_sum_ev += ds["soh_pct"] * w

    soh_evidence = weighted_sum_ev / inv_var_ev
    sigma_evidence = math.sqrt((1.0 / inv_var_ev) + SIGMA_SYSTEMATIC_FLOOR**2)

    # Inverse-variance merge between ML prior and evidence likelihood
    w_ml = 1.0 / (sigma_ml**2)
    w_ev = 1.0 / (sigma_evidence**2)
    soh_merged = (ml_soh_estimate * w_ml + soh_evidence * w_ev) / (w_ml + w_ev)
    soh_merged = max(30.0, min(100.0, soh_merged))

    sigma_merged = max(SIGMA_SYSTEMATIC_FLOOR, math.sqrt(1.0 / (w_ml + w_ev)))
    half_width_merged = Z_90 * sigma_merged

    soh_lower_merged = max(30.0, soh_merged - half_width_merged)
    soh_upper_merged = min(100.0, soh_merged + half_width_merged)

    return {
        "soh_estimate": round(soh_merged, 2),
        "soh_lower": round(soh_lower_merged, 2),
        "soh_upper": round(soh_upper_merged, 2),
        "interval_width": round(soh_upper_merged - soh_lower_merged, 2),
        "interval_label": "Approximate 90% Interval (Evidence-Merged)",
        "evidence_applied": True,
        "evidence_soh_estimate": round(soh_evidence, 2),
        "ml_half_width": round(ml_half_width, 2),
        "merged_half_width": round((soh_upper_merged - soh_lower_merged) / 2.0, 2),
        "charging_sessions": charging_estimates,
        "dashboard_proxies": dashboard_estimates,
    }


def compute_seller_red_flags(
    *,
    ev: EVModel,
    age_years: float,
    claimed_odometer_km: float,
    soh_estimate: float,
    seller_asking_price: float | None,
    fair_resale_value: float,
    evidence_items: list[dict[str, Any]] | None,
    charging_sessions: list[dict[str, Any]],
    dashboard_proxies: list[dict[str, Any]],
) -> dict[str, Any]:
    """Cross-check seller claims, physics bounds, and positive EXIF contradictions."""
    flags: list[dict[str, Any]] = []
    score = 0
    items = evidence_items or []

    # 1. Odometer photo vs. seller claim
    for idx, item in enumerate(items, start=1):
        photo_odo = item.get("odometer_km")
        if photo_odo is not None:
            odo_val = float(photo_odo)
            diff = odo_val - claimed_odometer_km
            tol = max(1500.0, 0.05 * claimed_odometer_km)
            if abs(diff) > tol:
                severity = "high" if diff > tol else "moderate"
                pts = 35 if diff > tol else 22
                score += pts
                flags.append(
                    {
                        "code": "ODOMETER_MISMATCH",
                        "severity": severity,
                        "title": "Odometer Claim Contradiction",
                        "detail": (
                            f"Evidence #{idx} shows {odo_val:,.0f} km vs. seller claim of "
                            f"{claimed_odometer_km:,.0f} km."
                        ),
                    }
                )

    # 2. Age vs. odometer vs. battery wear (rollback heuristic)
    km_per_year = claimed_odometer_km / max(0.5, age_years)
    expected_soh = max(72.0, 100.0 - age_years * ev.base_annual_fade_pct * 1.1)
    if age_years >= 2.5 and km_per_year < 2500.0 and soh_estimate < expected_soh - 3.0:
        score += 25
        flags.append(
            {
                "code": "POSSIBLE_ROLLBACK_WEAR",
                "severity": "moderate",
                "title": "Low Odometer for Observed Battery Wear",
                "detail": (
                    f"Claimed usage ({km_per_year:,.0f} km/yr) is unusually low for a {age_years:.1f}-yr EV "
                    f"with {soh_estimate:.1f}% SoH (peer norm {expected_soh:.1f}%)."
                ),
            }
        )

    # 3. Physically impossible charging session numbers
    for idx, cs in enumerate(charging_sessions, start=1):
        raw_soh = cs["raw_soh_pct"]
        if raw_soh > 108.0 or raw_soh < 45.0:
            score += 30
            flags.append(
                {
                    "code": "IMPOSSIBLE_CHARGE_RATIO",
                    "severity": "high",
                    "title": "Physically Implausible Charging Energy",
                    "detail": (
                        f"Charging session #{idx} implies {raw_soh:.1f}% SoH ({cs['usable_kwh']:.1f} kWh usable "
                        f"vs. {ev.battery_capacity_kwh:.1f} kWh pack). Check model selection or screenshot."
                    ),
                }
            )

    # 4. Physically impossible dashboard range
    for idx, ds in enumerate(dashboard_proxies, start=1):
        if ds["implied_full_range_km"] > ev.claimed_range_km * 1.15:
            score += 20
            flags.append(
                {
                    "code": "IMPOSSIBLE_DASHBOARD_RANGE",
                    "severity": "moderate",
                    "title": "Dashboard Range Exceeds OEM Rating",
                    "detail": (
                        f"Dashboard #{idx} projects {ds['implied_full_range_km']:.0f} km at 100%, above "
                        f"{ev.range_standard} rating ({ev.claimed_range_km:.0f} km)."
                    ),
                }
            )

    # 5. Price vs. battery health mismatch
    if seller_asking_price is not None and seller_asking_price > fair_resale_value * 1.15:
        if soh_estimate < expected_soh - 2.0:
            score += 20
            flags.append(
                {
                    "code": "OVERPRICED_DEGRADED_PACK",
                    "severity": "moderate",
                    "title": "Asking Price Ignores Battery Wear",
                    "detail": (
                        f"Seller ask exceeds fair value by >15% despite SoH ({soh_estimate:.1f}%) "
                        f"trailing peer norm ({expected_soh:.1f}%)."
                    ),
                }
            )

    # 6. Positive EXIF contradictions only (missing EXIF is strictly neutral)
    for idx, item in enumerate(items, start=1):
        reason = item.get("exif_contradiction_reason")
        if reason:
            score += 18
            flags.append(
                {
                    "code": "EXIF_CONTRADICTION",
                    "severity": "moderate",
                    "title": f"Evidence #{idx} Metadata Warning",
                    "detail": str(reason),
                }
            )

    score = min(100, score)
    if score >= 55:
        level: Literal["Low", "Moderate", "High"] = "High"
    elif score >= 25:
        level = "Moderate"
    else:
        level = "Low"

    return {
        "red_flag_score": score,
        "risk_level": level,
        "flags": flags,
        "checks_run": 6,
    }


def compute_buyer_verdict(
    *,
    ev: EVModel,
    soh_estimate: float,
    cliff_crossed: bool,
    cliff_month: int | None,
    fair_resale_value: float,
    seller_asking_price: float | None,
    red_flag_score: int,
    evidence_applied: bool,
) -> dict[str, Any]:
    """Compute actionable Buy / Negotiate / Walk-Away verdict with replacement-cost TCO."""
    cost_per_kwh = 15_500.0 if ev.currency == "INR" else 150.0
    estimated_replacement_cost = round(ev.battery_capacity_kwh * cost_per_kwh, 2)

    near_cliff = bool(cliff_crossed and cliff_month is not None and cliff_month <= 18)
    recommended_target_price = round(
        fair_resale_value * (0.92 if red_flag_score >= 25 else 0.96 if near_cliff else 1.0),
        2,
    )

    replacement_pct_of_ask: float | None = None
    if seller_asking_price is not None and seller_asking_price > 0:
        replacement_pct_of_ask = round((estimated_replacement_cost / seller_asking_price) * 100.0, 1)

    over_ask_ratio = (
        (seller_asking_price / fair_resale_value)
        if (seller_asking_price is not None and fair_resale_value > 0)
        else 1.0
    )

    if red_flag_score >= 55 or soh_estimate < 68.0 or (over_ask_ratio > 1.22 and soh_estimate < 78.0):
        verdict: Literal["BUY", "NEGOTIATE", "WALK_AWAY"] = "WALK_AWAY"
        headline = "Walk Away — High Risk or Severe Pack Wear"
    elif red_flag_score >= 25 or over_ask_ratio > 1.04 or near_cliff or soh_estimate < 78.0:
        verdict = "NEGOTIATE"
        headline = f"Negotiate Toward {format_market_price(recommended_target_price, ev.currency)}"
    else:
        verdict = "BUY"
        headline = "Buy — Healthy Pack & Fair Pricing"

    bullets: list[str] = []
    if seller_asking_price is not None:
        delta = seller_asking_price - recommended_target_price
        if delta > 0:
            bullets.append(
                f"Counter-offer at {format_market_price(recommended_target_price, ev.currency)} "
                f"({format_market_price(delta, ev.currency)} below seller ask)."
            )
        else:
            bullets.append(
                f"Seller ask sits at or below target price ({format_market_price(recommended_target_price, ev.currency)})."
            )
    else:
        bullets.append(
            f"Target purchase ceiling: {format_market_price(recommended_target_price, ev.currency)}."
        )

    bullets.append(
        f"Estimated out-of-warranty pack replacement: {format_market_price(estimated_replacement_cost, ev.currency)} "
        f"({ev.battery_capacity_kwh:.1f} kWh pack)."
    )

    if not evidence_applied:
        bullets.append(
            "Upload a charging session screenshot or dashboard photo to tighten uncertainty and verify seller claims."
        )

    return {
        "verdict": verdict,
        "headline": headline,
        "recommended_target_price": recommended_target_price,
        "estimated_replacement_cost": estimated_replacement_cost,
        "replacement_pct_of_ask": replacement_pct_of_ask,
        "action_bullets": bullets,
    }
