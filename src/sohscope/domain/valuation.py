"""Dual-market (INR & USD) Fair Resale valuation and EU-style Battery Passport generator."""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from typing import Any, Literal

from sohscope.domain.catalog import EVModel


def format_market_price(amount: float, currency: Literal["INR", "USD"]) -> str:
    if currency == "INR":
        lakhs = amount / 100_000.0
        return f"₹{lakhs:.2f} Lakhs"
    return f"${amount:,.0f}"


def compute_health_grade(soh_estimate: float) -> Literal["A", "B", "C", "D"]:
    if soh_estimate >= 90.0:
        return "A"
    if soh_estimate >= 80.0:
        return "B"
    if soh_estimate >= 70.0:
        return "C"
    return "D"


def compute_valuation(
    ev: EVModel,
    age_years: float,
    odometer_km: float,
    soh_estimate: float,
    soh_lower: float,
    soh_upper: float,
    cliff_crossed: bool,
    cliff_month: int | None,
    seller_asking_price: float | None = None,
) -> dict[str, Any]:
    """Compute SoH-, uncertainty-, and cliff-adjusted fair resale valuation in INR or USD."""
    peer_factor = max(
        0.45,
        1.0
        - 0.06 * max(0.0, age_years - 2.5)
        - 0.0012 * max(0.0, (odometer_km - 40_000.0) / 1000.0),
    )
    baseline_market_value = round(ev.baseline_used_price * peer_factor, 2)

    expected_soh = max(72.0, 100.0 - age_years * ev.base_annual_fade_pct * 1.1)
    health_factor = 1.0 + 0.011 * (soh_estimate - expected_soh)

    if soh_estimate < 70.0:
        cliff_penalty = 0.90
    elif cliff_crossed and cliff_month is not None and cliff_month <= 18:
        cliff_penalty = 0.95
    else:
        cliff_penalty = 1.0

    uncertainty_width = max(0.0, soh_upper - soh_lower)
    uncertainty_discount = max(0.96, 1.0 - 0.004 * max(0.0, uncertainty_width - 4.0))

    raw_fair = baseline_market_value * health_factor * cliff_penalty * uncertainty_discount
    fair_resale_value = round(max(0.30 * ev.baseline_used_price, raw_fair), 2)
    value_adjustment = round(fair_resale_value - baseline_market_value, 2)

    asking_vs_fair_delta: float | None = None
    if seller_asking_price is not None:
        asking_vs_fair_delta = round(seller_asking_price - fair_resale_value, 2)

    fair_fmt = format_market_price(fair_resale_value, ev.currency)
    base_fmt = format_market_price(baseline_market_value, ev.currency)
    delta_soh = round(soh_estimate - expected_soh, 1)

    if delta_soh >= 1.0:
        soh_clause = f"Estimated SoH ({soh_estimate:.1f}%) tracks +{delta_soh:.1f}% above age-peer norm ({expected_soh:.1f}%)."
    elif delta_soh <= -1.0:
        soh_clause = f"Estimated SoH ({soh_estimate:.1f}%) trails age-peer norm ({expected_soh:.1f}%) by {abs(delta_soh):.1f}%."
    else:
        soh_clause = f"Estimated SoH ({soh_estimate:.1f}%) aligns closely with age-peer norm ({expected_soh:.1f}%)."

    cliff_clause = ""
    if cliff_penalty < 1.0:
        cliff_clause = " Near-term 70% warranty cliff risk applies an additional valuation discount."

    asking_clause = ""
    if asking_vs_fair_delta is not None:
        if asking_vs_fair_delta > 0:
            asking_clause = f" Seller ask exceeds fair value by {format_market_price(asking_vs_fair_delta, ev.currency)}."
        elif asking_vs_fair_delta < 0:
            asking_clause = f" Seller ask sits {format_market_price(abs(asking_vs_fair_delta), ev.currency)} below fair value."
        else:
            asking_clause = " Seller ask matches fair value."

    valuation_summary = (
        f"Fair value {fair_fmt} vs. age/mileage peer baseline {base_fmt}. "
        f"{soh_clause}{cliff_clause}{asking_clause}"
    )

    return {
        "currency": ev.currency,
        "currency_symbol": ev.currency_symbol,
        "baseline_market_value": baseline_market_value,
        "fair_resale_value": fair_resale_value,
        "value_adjustment": value_adjustment,
        "seller_asking_price": round(seller_asking_price, 2) if seller_asking_price is not None else None,
        "asking_vs_fair_delta": asking_vs_fair_delta,
        "valuation_summary": valuation_summary,
    }


def compute_battery_passport(
    mode: Literal["buyer", "pro"],
    ev: EVModel,
    age_years: float,
    odometer_km: float,
    fast_charging_pct: float,
    city_climate: str,
    driving_mix: str,
    soh_estimate: float,
    cliff_crossed: bool,
    cliff_month: int | None,
    seller_asking_price: float | None = None,
    telemetry_digest: str | None = None,
    generated_at: datetime | None = None,
) -> dict[str, Any]:
    """Generate deterministic Battery Passport metadata and EU-style vehicle-to-cell profile."""
    now_utc = generated_at or datetime.now(timezone.utc)
    canonical_payload = {
        "mode": mode,
        "ev_model_id": ev.id,
        "age_years": round(float(age_years), 4),
        "odometer_km": round(float(odometer_km), 2),
        "fast_charging_pct": round(float(fast_charging_pct), 2),
        "city_climate": city_climate,
        "driving_mix": driving_mix,
        "seller_asking_price": round(float(seller_asking_price), 2) if seller_asking_price is not None else None,
        "telemetry_digest": telemetry_digest or "",
    }
    canonical_json = json.dumps(canonical_payload, sort_keys=True, separators=(",", ":"))
    short_hash = hashlib.sha256(canonical_json.encode("utf-8")).hexdigest()[:6].upper()
    assessment_id = f"SOHSCOPE-{now_utc.strftime('%Y%m%d')}-{short_hash}"

    health_grade = compute_health_grade(soh_estimate)
    if soh_estimate < 70.0 or cliff_month == 0:
        warranty_status = "Below 70% Warranty Threshold"
    elif cliff_crossed and cliff_month is not None:
        warranty_status = f"Approaching 70% Cliff (Month {cliff_month})"
    else:
        warranty_status = "Within 70% Threshold (Safe through 36-mo horizon)"

    return {
        "assessment_id": assessment_id,
        "generated_at_utc": now_utc.isoformat().replace("+00:00", "Z"),
        "vehicle_profile": {
            "model_name": ev.model_name,
            "market": ev.market,
            "battery_capacity_kwh": ev.battery_capacity_kwh,
            "chemistry": ev.chemistry,
            "cell_format": ev.cell_format,
            "cooling": ev.cooling,
            "thermal_sensitivity": ev.thermal_sensitivity,
            "nominal_voltage_v": ev.nominal_voltage_v,
        },
        "health_grade": health_grade,
        "warranty_status": warranty_status,
    }
