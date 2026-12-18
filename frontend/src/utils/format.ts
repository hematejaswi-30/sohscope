import type { CurrencyCode, EvaluateResponse } from "../types/api";

export function formatMoney(amount: number, currency: CurrencyCode, compact = true): string {
  if (currency === "INR") {
    if (compact) {
      const lakhs = amount / 100_000;
      return `₹${lakhs.toFixed(2)} L`;
    }
    return `₹${Math.round(amount).toLocaleString("en-IN")}`;
  }
  return `$${Math.round(amount).toLocaleString("en-US")}`;
}

export function formatMoneyNumberOnly(amount: number, currency: CurrencyCode): string {
  if (currency === "INR") {
    return (amount / 100_000).toFixed(2);
  }
  return Math.round(amount).toLocaleString("en-US");
}

export function formatSignedMoney(amount: number, currency: CurrencyCode): string {
  const sign = amount > 0 ? "+" : amount < 0 ? "-" : "";
  return `${sign}${formatMoney(Math.abs(amount), currency)}`;
}

export function formatUnitLabel(currency: CurrencyCode): string {
  return currency === "INR" ? "in ₹ lakh" : "in USD";
}

export function getFairPriceBand(
  data: EvaluateResponse
): { low: number; high: number; fair: number } {
  const fair = data.valuation.fair_resale_value;
  // Proportional to the SoH conformal interval around the point estimate
  const halfSoh = Math.max(1.5, data.interval_width / 2);
  const spreadRatio = Math.min(0.18, halfSoh * 0.014);
  return {
    low: Math.round(fair * (1 - spreadRatio)),
    high: Math.round(fair * (1 + spreadRatio * 0.85)),
    fair,
  };
}

export function buildNegotiationBrief(data: EvaluateResponse): string {
  const { valuation, soh_estimate, soh_lower, soh_upper, passport, range_analysis } = data;
  const cur = valuation.currency;
  const fairStr = formatMoney(valuation.fair_resale_value, cur);
  const askStr =
    valuation.seller_asking_price != null
      ? formatMoney(valuation.seller_asking_price, cur)
      : null;
  const deltaStr =
    valuation.asking_vs_fair_delta != null && valuation.asking_vs_fair_delta > 0
      ? ` Your asking price of ${askStr} is ${formatMoney(valuation.asking_vs_fair_delta, cur)} above it. I can offer ${fairStr}.`
      : askStr
        ? ` Your asking price of ${askStr} aligns with this valuation.`
        : "";

  return (
    `The ${passport.vehicle_profile.model_name} battery measures ${soh_estimate.toFixed(1)}% health ` +
    `(90% interval ${soh_lower.toFixed(1)}–${soh_upper.toFixed(1)}%, Grade ${passport.health_grade}), ` +
    `with realistic blended range around ${Math.round(range_analysis.realistic_blended_km)} km. ` +
    `Adjusting similar listings for battery health gives a fair value near ${fairStr}.${deltaStr}`
  );
}

export function formatVerdictLabel(verdict?: "BUY" | "NEGOTIATE" | "WALK_AWAY"): string {
  if (verdict === "BUY") return "Buy";
  if (verdict === "WALK_AWAY") return "Walk away";
  return "Negotiate";
}
