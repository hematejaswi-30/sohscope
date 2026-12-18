import React, { useState } from "react";
import { Check, Copy } from "lucide-react";
import type { EvaluateResponse } from "../../types/api";
import {
  buildNegotiationBrief,
  formatMoney,
  formatMoneyNumberOnly,
  formatUnitLabel,
  getFairPriceBand,
} from "../../utils/format";

interface ValuationTabProps {
  result: EvaluateResponse;
  ageYears: number;
  odometerKm: number;
}

export const ValuationTab: React.FC<ValuationTabProps> = ({
  result,
  ageYears,
  odometerKm,
}) => {
  const { valuation, soh_estimate, passport, buyer_verdict } = result;
  const cur = valuation.currency;
  const packKwh = passport.vehicle_profile.battery_capacity_kwh;

  // Default rate derived from backend buyer_verdict replacement cost if available
  const defaultRate = buyer_verdict
    ? Math.round(buyer_verdict.estimated_replacement_cost / Math.max(1, packKwh))
    : cur === "INR"
      ? 14500
      : 165;

  const [packRate, setPackRate] = useState<string>(String(defaultRate));
  const [copiedBrief, setCopiedBrief] = useState(false);

  const band = getFairPriceBand(result);
  const ask = valuation.seller_asking_price;
  const delta = valuation.asking_vs_fair_delta;

  // Price scale bounds
  const values = [
    band.low,
    band.high,
    valuation.baseline_market_value,
    ...(ask != null ? [ask] : []),
  ];
  const minScale = Math.min(...values) * 0.9;
  const maxScale = Math.max(...values) * 1.06;
  const span = Math.max(1, maxScale - minScale);
  const posPct = (v: number) => Math.max(2, Math.min(98, ((v - minScale) / span) * 100));

  const parsedRate = parseFloat(packRate);
  const replacementTotal =
    !Number.isNaN(parsedRate) && parsedRate > 0 ? parsedRate * packKwh : null;

  const briefText = buildNegotiationBrief(result);

  const handleCopyBrief = async () => {
    await navigator.clipboard.writeText(briefText);
    setCopiedBrief(true);
    setTimeout(() => setCopiedBrief(false), 2000);
  };

  const activeVerdict = buyer_verdict?.verdict ?? "NEGOTIATE";

  return (
    <div className="space-y-4">
      {/* Header */}
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <p className="text-[12px] text-[#6B7280]">
            {passport.vehicle_profile.model_name} · {ageYears} years ·{" "}
            {odometerKm.toLocaleString()} km
          </p>
          <h1 className="text-[22px] font-bold tracking-tight text-[#111827]">
            Valuation
          </h1>
          <p className="text-[13px] text-[#6B7280] mt-0.5 max-w-xl">
            What should you actually pay? We start from the market price for similar cars,
            then adjust for the measured battery health.
          </p>
        </div>

        <button
          type="button"
          onClick={handleCopyBrief}
          className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg bg-[#0F766E] hover:bg-[#115E59] text-white text-[12.5px] font-medium transition-colors cursor-pointer"
        >
          {copiedBrief ? (
            <>
              <Check className="w-3.5 h-3.5" />
              Copied brief
            </>
          ) : (
            <>
              <Copy className="w-3.5 h-3.5" />
              Copy negotiation brief
            </>
          )}
        </button>
      </div>

      {/* 4-Col KPI Strip */}
      <div className="bg-white rounded-xl border border-[#E5E7EB] grid grid-cols-2 sm:grid-cols-4 divide-y sm:divide-y-0 sm:divide-x divide-[#E5E7EB] shadow-[0_1px_2px_rgba(0,0,0,0.03)]">
        <div className="p-4">
          <div className="text-[12px] text-[#6B7280]">Fair value</div>
          <div className="mt-1 text-[24px] font-bold tabular-nums text-[#0F766E]">
            {formatMoney(band.fair, cur)}
          </div>
          <div className="mt-1 text-[11.5px] text-[#6B7280]">SoH-adjusted</div>
        </div>

        <div className="p-4">
          <div className="text-[12px] text-[#6B7280]">Fair range</div>
          <div className="mt-1 text-[20px] font-bold tabular-nums text-[#111827]">
            {formatMoneyNumberOnly(band.low, cur)}–{formatMoneyNumberOnly(band.high, cur)}
          </div>
          <div className="mt-1 text-[11.5px] text-[#6B7280]">
            {cur === "INR" ? "₹ lakh, from SoH interval" : "USD, from SoH interval"}
          </div>
        </div>

        <div className="p-4">
          <div className="text-[12px] text-[#6B7280]">Seller asking</div>
          <div className="mt-1 text-[24px] font-bold tabular-nums text-[#111827]">
            {ask != null ? formatMoney(ask, cur) : "—"}
          </div>
        </div>

        <div className="p-4">
          <div className="text-[12px] text-[#6B7280]">Gap to fair value</div>
          <div
            className={`mt-1 text-[24px] font-bold tabular-nums ${
              delta != null && delta > 0
                ? "text-[#B91C1C]"
                : delta != null && delta < 0
                  ? "text-[#0F766E]"
                  : "text-[#111827]"
            }`}
          >
            {delta != null
              ? `${delta > 0 ? "+" : delta < 0 ? "-" : ""}${formatMoney(Math.abs(delta), cur)}`
              : "—"}
          </div>
          <div className="mt-1 text-[11.5px] text-[#6B7280]">
            {ask != null && ask > band.high
              ? "Above the whole range"
              : ask != null && ask <= band.high && ask >= band.low
                ? "Within fair range"
                : ask != null
                  ? "Below fair range"
                  : "Enter asking price"}
          </div>
        </div>
      </div>

      {/* Where the asking price sits */}
      <div className="bg-white rounded-xl border border-[#E5E7EB] p-4 shadow-[0_1px_2px_rgba(0,0,0,0.03)]">
        <h2 className="text-[14px] font-semibold text-[#111827]">
          Where the asking price sits
        </h2>
        <p className="text-[12px] text-[#6B7280] mb-4">
          Price scale {formatUnitLabel(cur)}
        </p>

        <div className="relative pt-2 pb-6">
          <div className="h-2.5 w-full rounded-full bg-[#F3F4F6] relative">
            <div
              className="absolute top-0 bottom-0 rounded-full bg-[#5EEAD4]/60 border border-[#0F766E]/30"
              style={{
                left: `${posPct(band.low)}%`,
                width: `${Math.max(4, posPct(band.high) - posPct(band.low))}%`,
              }}
            />
            {/* Fair tick */}
            <div
              className="absolute -top-1.5 -bottom-1.5 w-[2.5px] bg-[#111827]"
              style={{ left: `${posPct(band.fair)}%` }}
            />
            {/* Peer baseline dashed tick */}
            <div
              className="absolute -top-1.5 -bottom-1.5 border-l-2 border-dashed border-[#9CA3AF]"
              style={{ left: `${posPct(valuation.baseline_market_value)}%` }}
            />
            {/* Asking tick */}
            {ask != null && (
              <div
                className="absolute -top-1.5 -bottom-1.5 w-[2.5px] bg-[#B91C1C]"
                style={{ left: `${posPct(ask)}%` }}
              />
            )}
          </div>

          <div className="mt-2 relative h-4 text-[11px] font-mono tabular-nums">
            <span
              className="absolute -translate-x-1/2 font-semibold text-[#111827]"
              style={{ left: `${posPct(band.fair)}%` }}
            >
              Fair {formatMoneyNumberOnly(band.fair, cur)}
            </span>
            <span
              className="absolute -translate-x-1/2 text-[#6B7280]"
              style={{ left: `${posPct(valuation.baseline_market_value)}%` }}
            >
              Peer {formatMoneyNumberOnly(valuation.baseline_market_value, cur)}
            </span>
            {ask != null && (
              <span
                className="absolute -translate-x-1/2 font-semibold text-[#B91C1C]"
                style={{ left: `${posPct(ask)}%` }}
              >
                Asking {formatMoneyNumberOnly(ask, cur)}
              </span>
            )}
          </div>
        </div>

        <p className="text-[12px] text-[#6B7280]">
          Green band is the fair range.{" "}
          {ask != null && ask > band.high
            ? "The asking price is above even the top of the range."
            : ask != null
              ? "Compare the asking mark against the green fair range."
              : "Add a seller asking price to plot it against the fair range."}
        </p>
      </div>

      {/* 2-Column: How the price is built + Decision rule */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        <div className="bg-white rounded-xl border border-[#E5E7EB] p-4 shadow-[0_1px_2px_rgba(0,0,0,0.03)]">
          <h2 className="text-[14px] font-semibold text-[#111827]">
            How the price is built
          </h2>
          <p className="text-[12px] text-[#6B7280] mb-3">{formatUnitLabel(cur)}</p>

          <dl className="divide-y divide-[#F3F4F6] text-[13px]">
            <div className="py-2.5 flex justify-between">
              <dt className="text-[#4B5563]">Age and mileage peer baseline</dt>
              <dd className="font-mono tabular-nums text-[#111827]">
                {formatMoneyNumberOnly(valuation.baseline_market_value, cur)}
              </dd>
            </div>
            <div className="py-2.5 flex justify-between">
              <dt className="text-[#4B5563]">Battery health adjustment</dt>
              <dd
                className={`font-mono tabular-nums ${
                  valuation.value_adjustment < 0 ? "text-[#B91C1C]" : "text-[#0F766E]"
                }`}
              >
                {valuation.value_adjustment > 0 ? "+" : valuation.value_adjustment < 0 ? "-" : ""}
                {formatMoneyNumberOnly(Math.abs(valuation.value_adjustment), cur)}
              </dd>
            </div>
            <div className="py-2.5 flex justify-between font-semibold">
              <dt className="text-[#111827]">SoH-adjusted fair value</dt>
              <dd className="font-mono tabular-nums text-[#0F766E]">
                {formatMoneyNumberOnly(band.fair, cur)}
              </dd>
            </div>
            {ask != null && (
              <div className="py-2.5 flex justify-between">
                <dt className="text-[#4B5563]">Seller asking</dt>
                <dd className="font-mono tabular-nums text-[#111827]">
                  {formatMoneyNumberOnly(ask, cur)}
                </dd>
              </div>
            )}
          </dl>

          <p className="mt-3 text-[12px] text-[#6B7280] leading-relaxed">
            {valuation.valuation_summary}
          </p>
        </div>

        <div className="bg-white rounded-xl border border-[#E5E7EB] p-4 shadow-[0_1px_2px_rgba(0,0,0,0.03)]">
          <h2 className="text-[14px] font-semibold text-[#111827]">Decision rule</h2>
          <p className="text-[12px] text-[#6B7280] mb-3">
            Based on the price range and red flags
          </p>

          <div className="space-y-2.5">
            <div
              className={`p-3 rounded-lg border flex items-start gap-3 ${
                activeVerdict === "BUY"
                  ? "bg-[#ECFDF5] border-[#A7F3D0]"
                  : "bg-white border-transparent"
              }`}
            >
              <span className="px-2.5 py-0.5 rounded bg-[#ECFDF5] text-[#065F46] text-[11.5px] font-semibold shrink-0">
                Buy
              </span>
              <span className="text-[12.5px] text-[#374151]">
                {activeVerdict === "BUY" && <strong>This car. </strong>}
                Asking is within the fair range and red flags are low.
              </span>
            </div>

            <div
              className={`p-3 rounded-lg border flex items-start gap-3 ${
                activeVerdict === "NEGOTIATE"
                  ? "bg-[#FEFCE8] border-[#FDE68A]"
                  : "bg-white border-transparent"
              }`}
            >
              <span className="px-2.5 py-0.5 rounded bg-[#FEF3C7] text-[#92400E] text-[11.5px] font-semibold shrink-0">
                Negotiate
              </span>
              <span className="text-[12.5px] text-[#374151]">
                {activeVerdict === "NEGOTIATE" && <strong>This car. </strong>}
                Asking is above the fair range or needs a health discount.
              </span>
            </div>

            <div
              className={`p-3 rounded-lg border flex items-start gap-3 ${
                activeVerdict === "WALK_AWAY"
                  ? "bg-[#FEF2F2] border-[#FECACA]"
                  : "bg-white border-transparent"
              }`}
            >
              <span className="px-2.5 py-0.5 rounded bg-[#FEF2F2] text-[#991B1B] text-[11.5px] font-semibold shrink-0">
                Walk away
              </span>
              <span className="text-[12.5px] text-[#374151]">
                {activeVerdict === "WALK_AWAY" && <strong>This car. </strong>}
                Red flags are high, or battery health ({soh_estimate.toFixed(1)}%) is
                below threshold.
              </span>
            </div>
          </div>
        </div>
      </div>

      {/* 2-Column: Battery replacement cost + Negotiation brief */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        <div className="bg-white rounded-xl border border-[#E5E7EB] p-4 shadow-[0_1px_2px_rgba(0,0,0,0.03)]">
          <h2 className="text-[14px] font-semibold text-[#111827]">
            Battery replacement cost
          </h2>
          <p className="text-[12px] text-[#6B7280] mb-3">
            Context for the negotiation. Edit the assumption.
          </p>

          <label
            htmlFor="pack-rate-input"
            className="block text-[12px] font-medium text-[#4B5563] mb-1"
          >
            Pack replacement rate ({valuation.currency_symbol} per kWh)
          </label>
          <input
            id="pack-rate-input"
            type="number"
            min={1}
            value={packRate}
            onChange={(e) => setPackRate(e.target.value)}
            className="w-full h-9 px-3 text-[13px] font-mono tabular-nums bg-white border border-[#D1D5DB] rounded-lg text-[#111827] focus:outline-none focus:border-[#0F766E] mb-3"
          />

          <dl className="divide-y divide-[#F3F4F6] text-[12.5px]">
            <div className="py-2 flex justify-between">
              <dt className="text-[#4B5563]">Pack size</dt>
              <dd className="font-mono font-semibold tabular-nums text-[#111827]">
                {packKwh} kWh
              </dd>
            </div>
            <div className="py-2 flex justify-between">
              <dt className="text-[#4B5563]">Estimated replacement cost</dt>
              <dd className="font-mono font-semibold tabular-nums text-[#111827]">
                {replacementTotal != null
                  ? formatMoney(replacementTotal, cur, cur === "INR")
                  : "—"}
              </dd>
            </div>
          </dl>
        </div>

        <div className="bg-white rounded-xl border border-[#E5E7EB] p-4 shadow-[0_1px_2px_rgba(0,0,0,0.03)] flex flex-col justify-between">
          <div>
            <h2 className="text-[14px] font-semibold text-[#111827]">
              Negotiation brief
            </h2>
            <p className="text-[12px] text-[#6B7280] mb-3">Ready to copy and send</p>

            <div className="rounded-lg bg-[#F9FAFB] border border-[#E5E7EB] p-3 text-[12.5px] text-[#374151] leading-relaxed">
              {briefText}
            </div>
          </div>

          <button
            type="button"
            onClick={handleCopyBrief}
            className="mt-3 inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-[#D1D5DB] bg-white hover:bg-[#F9FAFB] text-[12.5px] font-medium text-[#111827] transition-colors cursor-pointer w-fit"
          >
            {copiedBrief ? (
              <>
                <Check className="w-3.5 h-3.5 text-[#0F766E]" />
                Copied
              </>
            ) : (
              <>
                <Copy className="w-3.5 h-3.5" />
                Copy brief
              </>
            )}
          </button>
        </div>
      </div>
    </div>
  );
};
