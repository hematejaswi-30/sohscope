import React, { useState } from "react";
import { Check, Copy, Printer, SlidersHorizontal } from "lucide-react";
import type { BuyerTabId, EvaluateResponse } from "../../types/api";
import {
  buildNegotiationBrief,
  formatMoney,
  formatMoneyNumberOnly,
  formatUnitLabel,
  formatVerdictLabel,
} from "../../utils/format";

interface OverviewTabProps {
  result: EvaluateResponse;
  ageYears: number;
  odometerKm: number;
  climateLabel: string;
  fastChargingPct: number;
  simulatedFastChargingPct: number | null;
  onSimulateFastCharging: (pct: number | null) => void;
  onOpenTab: (tab: BuyerTabId) => void;
}

export const OverviewTab: React.FC<OverviewTabProps> = ({
  result,
  ageYears,
  odometerKm,
  climateLabel,
  fastChargingPct,
  simulatedFastChargingPct,
  onSimulateFastCharging,
  onOpenTab,
}) => {
  const [copiedBrief, setCopiedBrief] = useState(false);
  const [showForecast, setShowForecast] = useState(false);

  const {
    soh_estimate,
    soh_lower,
    soh_upper,
    interval_width,
    uncertainty_posture,
    range_analysis,
    shap_attributions,
    valuation,
    passport,
    red_flags,
    buyer_verdict,
    evidence_fusion,
    forecast,
    simulated_forecast,
  } = result;

  const cur = valuation.currency;
  const evidenceApplied = Boolean(evidence_fusion?.evidence_applied);

  // Confidence band scale: 65% to 100%
  const minBand = 65;
  const maxBand = 100;
  const clampPct = (v: number) =>
    Math.max(0, Math.min(100, ((v - minBand) / (maxBand - minBand)) * 100));
  const leftPct = clampPct(soh_lower);
  const rightPct = clampPct(soh_upper);
  const pointPct = clampPct(soh_estimate);
  const warrantyPct = clampPct(70);

  // Lie detector bars
  const maxRange = Math.max(
    range_analysis.claimed_range_km,
    range_analysis.city_range_km,
    range_analysis.summer_range_km,
    range_analysis.highway_range_km,
    range_analysis.winter_range_km,
    1
  );

  const rangeBars = [
    {
      label: `Claimed ${range_analysis.range_standard}`,
      value: range_analysis.claimed_range_km,
      color: "bg-[#111827]",
      isClaim: true,
    },
    {
      label: "City regen",
      value: range_analysis.city_range_km,
      color: "bg-[#0F766E]",
    },
    {
      label: "Summer AC",
      value: range_analysis.summer_range_km,
      color: "bg-[#0F766E]",
    },
    {
      label: "Highway",
      value: range_analysis.highway_range_km,
      color: "bg-[#0F766E]",
    },
    {
      label: "Winter cold",
      value: range_analysis.winter_range_km,
      color: "bg-[#B91C1C]",
    },
  ];

  const handleCopyBrief = async () => {
    const text = buildNegotiationBrief(result);
    await navigator.clipboard.writeText(text);
    setCopiedBrief(true);
    setTimeout(() => setCopiedBrief(false), 2000);
  };

  const verdictLabel = formatVerdictLabel(buyer_verdict?.verdict);
  const verdictColor =
    buyer_verdict?.verdict === "BUY"
      ? "text-[#065F46]"
      : buyer_verdict?.verdict === "WALK_AWAY"
        ? "text-[#B91C1C]"
        : "text-[#92400E]";

  const askDelta = valuation.asking_vs_fair_delta;

  return (
    <div className="space-y-4">
      {/* Assessment Title Row */}
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <p className="text-[12px] font-medium text-[#6B7280]">Buyer assessment</p>
          <h1 className="text-[22px] font-bold tracking-tight text-[#111827]">
            {passport.vehicle_profile.model_name}
          </h1>
          <p className="text-[12.5px] text-[#6B7280] mt-0.5 tabular-nums">
            {passport.vehicle_profile.battery_capacity_kwh} kWh{" "}
            {passport.vehicle_profile.chemistry} · {ageYears} years ·{" "}
            {odometerKm.toLocaleString()} km · {climateLabel}
          </p>
        </div>

        <span
          className={`inline-flex items-center px-2.5 py-1 rounded-md text-[12px] font-medium ${
            evidenceApplied
              ? "bg-[#ECFDF5] text-[#065F46]"
              : "bg-[#FEF3C7] text-[#92400E]"
          }`}
        >
          {evidenceApplied
            ? `Evidence fused · ${uncertainty_posture.toLowerCase()} uncertainty`
            : `Self-reported only · ${uncertainty_posture.toLowerCase()} uncertainty`}
        </span>
      </div>

      {/* 4-column KPI Strip */}
      <div className="bg-white rounded-xl border border-[#E5E7EB] grid grid-cols-2 sm:grid-cols-4 divide-y sm:divide-y-0 sm:divide-x divide-[#E5E7EB] shadow-[0_1px_2px_rgba(0,0,0,0.03)]">
        <div className="p-4">
          <div className="text-[12px] text-[#6B7280]">State of health</div>
          <div className="mt-1 text-[26px] font-bold tabular-nums tracking-tight text-[#111827]">
            {soh_estimate.toFixed(1)}%
          </div>
          <span className="mt-1.5 inline-flex items-center px-2 py-0.5 rounded bg-[#ECFDF5] text-[#065F46] text-[11px] font-semibold">
            Grade {passport.health_grade}
          </span>
        </div>

        <div className="p-4">
          <div className="text-[12px] text-[#6B7280]">90% interval</div>
          <div className="mt-1 text-[22px] font-bold tabular-nums tracking-tight text-[#111827]">
            {soh_lower.toFixed(1)}–{soh_upper.toFixed(1)}
          </div>
          <div className="mt-1.5 text-[12px] text-[#6B7280] tabular-nums">
            Width {interval_width.toFixed(1)}%
          </div>
        </div>

        <div className="p-4">
          <div className="text-[12px] text-[#6B7280]">Fair value</div>
          <div className="mt-1 text-[24px] font-bold tabular-nums tracking-tight text-[#111827]">
            {formatMoney(valuation.fair_resale_value, cur)}
          </div>
          <div className="mt-1.5 text-[12px] text-[#6B7280] tabular-nums">
            {valuation.seller_asking_price != null
              ? `Asking ${formatMoney(valuation.seller_asking_price, cur)}`
              : "No ask entered"}
          </div>
        </div>

        <div className="p-4">
          <div className="text-[12px] text-[#6B7280]">Verdict</div>
          <div className={`mt-1 text-[24px] font-bold tracking-tight ${verdictColor}`}>
            {verdictLabel}
          </div>
          <div className="mt-1.5 text-[12px] text-[#6B7280] tabular-nums">
            {askDelta != null
              ? askDelta > 0
                ? `Overpriced by ${formatMoney(askDelta, cur)}`
                : askDelta < 0
                  ? `${formatMoney(Math.abs(askDelta), cur)} below fair`
                  : "Aligned with fair value"
              : passport.warranty_status}
          </div>
        </div>
      </div>

      {/* Confidence Band */}
      <div className="bg-white rounded-xl border border-[#E5E7EB] p-4 shadow-[0_1px_2px_rgba(0,0,0,0.03)]">
        <div className="flex items-center justify-between mb-3">
          <h2 className="text-[14px] font-semibold text-[#111827]">
            Confidence band
          </h2>
          <span className="text-[12px] text-[#6B7280]">
            {evidenceApplied
              ? "Evidence applied to narrow interval"
              : "Add evidence to narrow it"}
          </span>
        </div>

        <div className="relative pt-2 pb-5">
          {/* Track */}
          <div className="h-2.5 w-full rounded-full bg-[#F3F4F6] relative">
            {/* Conformal interval fill */}
            <div
              className="absolute top-0 bottom-0 rounded-full bg-[#5EEAD4]/60 border border-[#0F766E]/30"
              style={{
                left: `${leftPct}%`,
                width: `${Math.max(2, rightPct - leftPct)}%`,
              }}
            />
            {/* Point estimate marker */}
            <div
              className="absolute -top-1.5 -bottom-1.5 w-[3px] bg-[#111827] rounded-full"
              style={{ left: `calc(${pointPct}% - 1.5px)` }}
              title={`Point estimate: ${soh_estimate.toFixed(1)}%`}
            />
          </div>

          {/* 70% warranty dashed line */}
          <div
            className="absolute top-0 bottom-4 border-l border-dashed border-[#B45309]"
            style={{ left: `${warrantyPct}%` }}
          />

          {/* Labels */}
          <div className="mt-2 flex items-center justify-between text-[11.5px] text-[#6B7280] tabular-nums">
            <span>65%</span>
            <span
              className="text-[#92400E] font-medium -translate-x-1/2 absolute bottom-0"
              style={{ left: `${warrantyPct}%` }}
            >
              70% warranty line
            </span>
            <span>100%</span>
          </div>
        </div>
      </div>

      {/* Dashboard Lie Detector */}
      <div className="bg-white rounded-xl border border-[#E5E7EB] p-4 shadow-[0_1px_2px_rgba(0,0,0,0.03)]">
        <div className="flex flex-wrap items-start justify-between gap-2 mb-3">
          <div>
            <h2 className="text-[14px] font-semibold text-[#111827]">
              Dashboard lie detector
            </h2>
            <p className="text-[12px] text-[#6B7280]">
              Claimed range against physics-adjusted real-world range
            </p>
          </div>
          <span className="inline-flex items-center px-2.5 py-1 rounded-md bg-[#ECFDF5] text-[#065F46] text-[12px] font-semibold tabular-nums">
            Blended {Math.round(range_analysis.realistic_blended_km)} km
          </span>
        </div>

        <div className="rounded-lg bg-[#FEF2F2] border border-[#FECACA] px-3.5 py-2.5 text-[12.5px] text-[#991B1B] mb-4">
          The dashboard overstates real-world {range_analysis.worst_case_condition} range
          by{" "}
          <span className="font-semibold tabular-nums">
            {range_analysis.worst_case_overstatement_pct.toFixed(1)}%
          </span>
          : {Math.round(range_analysis.winter_range_km)} km against{" "}
          {Math.round(range_analysis.claimed_range_km)} km claimed.
        </div>

        <div className="space-y-2.5">
          {rangeBars.map((bar) => {
            const widthPct = Math.max(4, (bar.value / maxRange) * 100);
            return (
              <div key={bar.label} className="grid grid-cols-[105px_1fr_52px] items-center gap-3">
                <span className="text-[12.5px] text-[#4B5563]">{bar.label}</span>
                <div className="h-3.5 w-full rounded bg-[#F3F4F6] overflow-hidden">
                  <div
                    className={`h-full rounded ${bar.color}`}
                    style={{ width: `${widthPct}%` }}
                  />
                </div>
                <span className="text-right font-mono text-[12.5px] font-medium tabular-nums text-[#111827]">
                  {bar.isClaim ? Math.round(bar.value) : bar.value.toFixed(1)}
                </span>
              </div>
            );
          })}
          <div className="text-right text-[11px] text-[#9CA3AF]">km</div>
        </div>
      </div>

      {/* 2-Column Row: TreeSHAP Drivers + Fair Resale Valuation */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        {/* Why X%? */}
        <div className="bg-white rounded-xl border border-[#E5E7EB] p-4 shadow-[0_1px_2px_rgba(0,0,0,0.03)]">
          <h2 className="text-[14px] font-semibold text-[#111827]">
            Why {soh_estimate.toFixed(1)}%?
          </h2>
          <p className="text-[12px] text-[#6B7280] mb-3">
            TreeSHAP drivers in plain English
          </p>

          <div className="divide-y divide-[#F3F4F6]">
            {shap_attributions.slice(0, 5).map((item) => {
              const pos = item.shap_value >= 0;
              return (
                <div key={item.feature} className="py-2.5 flex items-start gap-3">
                  <span
                    className={`font-mono text-[12.5px] font-semibold tabular-nums w-14 shrink-0 pt-0.5 ${
                      pos ? "text-[#0F766E]" : "text-[#B91C1C]"
                    }`}
                  >
                    {pos ? "+" : ""}
                    {item.shap_value.toFixed(2)}
                  </span>
                  <div>
                    <div className="text-[13px] font-semibold text-[#111827]">
                      {item.display_label}
                    </div>
                    <div className="text-[12px] text-[#6B7280] leading-snug">
                      {item.explanation}
                    </div>
                  </div>
                </div>
              );
            })}
          </div>
        </div>

        {/* Fair resale valuation */}
        <div className="bg-white rounded-xl border border-[#E5E7EB] p-4 shadow-[0_1px_2px_rgba(0,0,0,0.03)] flex flex-col justify-between">
          <div>
            <h2 className="text-[14px] font-semibold text-[#111827]">
              Fair resale valuation
            </h2>
            <p className="text-[12px] text-[#6B7280] mb-3">
              Battery-adjusted, {formatUnitLabel(cur)}
            </p>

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
                  {formatMoneyNumberOnly(valuation.fair_resale_value, cur)}
                </dd>
              </div>
              {valuation.seller_asking_price != null && (
                <div className="py-2.5 flex justify-between">
                  <dt className="text-[#4B5563]">Seller asking</dt>
                  <dd className="font-mono tabular-nums text-[#111827]">
                    {formatMoneyNumberOnly(valuation.seller_asking_price, cur)}
                  </dd>
                </div>
              )}
            </dl>
          </div>

          <button
            type="button"
            onClick={handleCopyBrief}
            className="mt-4 inline-flex items-center justify-center gap-1.5 px-3.5 py-2 rounded-lg bg-[#0F766E] hover:bg-[#115E59] text-white text-[12.5px] font-medium transition-colors cursor-pointer w-fit"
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
      </div>

      {/* Seller claim red flags */}
      <div className="bg-white rounded-xl border border-[#E5E7EB] p-4 shadow-[0_1px_2px_rgba(0,0,0,0.03)]">
        <div className="flex flex-wrap items-center justify-between gap-2 mb-3">
          <div>
            <h2 className="text-[14px] font-semibold text-[#111827]">
              Seller claim red flags
            </h2>
            <p className="text-[12px] text-[#6B7280]">
              Missing photo metadata counts as neutral
            </p>
          </div>
          {red_flags && (
            <span
              className={`inline-flex items-center px-2.5 py-1 rounded-md text-[12px] font-medium ${
                red_flags.risk_level === "High"
                  ? "bg-[#FEF2F2] text-[#991B1B]"
                  : red_flags.risk_level === "Moderate"
                    ? "bg-[#FEF3C7] text-[#92400E]"
                    : "bg-[#ECFDF5] text-[#065F46]"
              }`}
            >
              {red_flags.risk_level === "Moderate" ? "Medium" : red_flags.risk_level} risk ·{" "}
              {red_flags.flags.length} {red_flags.flags.length === 1 ? "flag" : "flags"}
            </span>
          )}
        </div>

        <div className="divide-y divide-[#F3F4F6]">
          {red_flags?.flags.map((flag) => {
            const isHigh = flag.severity === "high";
            return (
              <div key={flag.code} className="py-2.5 flex items-start gap-3">
                <span
                  className={`px-2 py-0.5 rounded text-[11px] font-semibold shrink-0 mt-0.5 ${
                    isHigh
                      ? "bg-[#FEF2F2] text-[#991B1B]"
                      : "bg-[#FEF3C7] text-[#92400E]"
                  }`}
                >
                  {isHigh ? "Flag" : "Check"}
                </span>
                <div>
                  <div className="text-[13px] font-semibold text-[#111827]">
                    {flag.title}
                  </div>
                  <div className="text-[12px] text-[#6B7280]">{flag.detail}</div>
                </div>
              </div>
            );
          })}

          {(!red_flags || !red_flags.flags.some((f) => f.code === "AGE_ODOMETER_MISMATCH")) && (
            <div className="py-2.5 flex items-start gap-3">
              <span className="px-2 py-0.5 rounded text-[11px] font-semibold shrink-0 mt-0.5 bg-[#ECFDF5] text-[#065F46]">
                Clear
              </span>
              <div>
                <div className="text-[13px] font-semibold text-[#111827]">
                  Age and odometer fit the wear pattern
                </div>
                <div className="text-[12px] text-[#6B7280]">
                  {ageYears} years and {odometerKm.toLocaleString()} km are consistent
                  with {soh_estimate.toFixed(1)}% health.
                </div>
              </div>
            </div>
          )}
        </div>

        <p className="mt-2 pt-2 border-t border-[#F3F4F6] text-[11.5px] text-[#6B7280]">
          Flags mark inconsistencies, not proof of fraud. Estimates are approximate and
          not professional advice.
        </p>
      </div>

      {/* 36-Month Warranty Cliff & Habit Simulator (expandable so Overview stays clean) */}
      <div className="bg-white rounded-xl border border-[#E5E7EB] p-4 shadow-[0_1px_2px_rgba(0,0,0,0.03)]">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h2 className="text-[14px] font-semibold text-[#111827]">
              36-month warranty cliff &amp; habit simulator
            </h2>
            <p className="text-[12px] text-[#6B7280] tabular-nums">
              {forecast.cliff_crossed && forecast.cliff_month != null
                ? `Projected to cross 70% warranty floor in month ${forecast.cliff_month} (${forecast.cliff_date_label})`
                : `Stays above 70% warranty floor through ${forecast.horizon_months} months`}
            </p>
          </div>
          <button
            type="button"
            onClick={() => setShowForecast((v) => !v)}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-[#D1D5DB] bg-white hover:bg-[#F9FAFB] text-[12px] font-medium text-[#111827] cursor-pointer"
          >
            <SlidersHorizontal className="w-3.5 h-3.5" />
            {showForecast ? "Hide trajectory" : "Simulate habits"}
          </button>
        </div>

        {showForecast && (
          <div className="mt-4 pt-4 border-t border-[#F3F4F6] space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <label className="text-[12.5px] font-medium text-[#374151]">
                What-If DC fast-charging share:{" "}
                <span className="font-semibold text-[#0F766E] tabular-nums">
                  {Math.round(simulatedFastChargingPct ?? fastChargingPct)}%
                </span>
              </label>
              <div className="flex items-center gap-2 flex-1 max-w-xs">
                <input
                  type="range"
                  min={0}
                  max={100}
                  step={5}
                  value={simulatedFastChargingPct ?? fastChargingPct}
                  onChange={(e) => onSimulateFastCharging(parseFloat(e.target.value))}
                  className="w-full soh-slider"
                />
                {simulatedFastChargingPct != null && (
                  <button
                    type="button"
                    onClick={() => onSimulateFastCharging(null)}
                    className="text-[11.5px] text-[#6B7280] hover:text-[#111827] underline cursor-pointer"
                  >
                    Reset
                  </button>
                )}
              </div>
            </div>

            {/* Clean inline SVG 36-month trajectory */}
            <ForecastSvgChart
              baseline={forecast.points}
              simulated={simulated_forecast?.points ?? null}
            />
          </div>
        )}
      </div>

      {/* Battery Passport Footer Card */}
      <div className="bg-white rounded-xl border border-[#E5E7EB] p-4 flex flex-wrap items-center justify-between gap-3 shadow-[0_1px_2px_rgba(0,0,0,0.03)]">
        <div>
          <h2 className="text-[14px] font-semibold text-[#111827]">
            Battery Passport
          </h2>
          <p className="text-[12px] text-[#6B7280] font-mono">
            EU-style one-page certificate · ID {passport.assessment_id}
          </p>
        </div>
        <button
          type="button"
          onClick={() => {
            onOpenTab("passport");
            setTimeout(() => window.print(), 120);
          }}
          className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg border border-[#D1D5DB] bg-white hover:bg-[#F9FAFB] text-[12.5px] font-medium text-[#111827] transition-colors cursor-pointer"
        >
          <Printer className="w-3.5 h-3.5" />
          Print / export PDF
        </button>
      </div>
    </div>
  );
};

interface ForecastSvgChartProps {
  baseline: EvaluateResponse["forecast"]["points"];
  simulated: EvaluateResponse["forecast"]["points"] | null;
}

const ForecastSvgChart: React.FC<ForecastSvgChartProps> = ({ baseline, simulated }) => {
  const w = 640;
  const h = 180;
  const padL = 36;
  const padR = 14;
  const padT = 12;
  const padB = 24;
  const minY = 60;
  const maxY = 100;
  const maxM = baseline[baseline.length - 1]?.month ?? 36;

  const x = (m: number) => padL + (m / Math.max(1, maxM)) * (w - padL - padR);
  const y = (v: number) =>
    padT + ((maxY - Math.max(minY, Math.min(maxY, v))) / (maxY - minY)) * (h - padT - padB);

  const linePath = (pts: EvaluateResponse["forecast"]["points"]) =>
    pts.map((p, i) => `${i === 0 ? "M" : "L"}${x(p.month).toFixed(1)},${y(p.soh_projected).toFixed(1)}`).join(" ");

  const areaPath =
    baseline.map((p, i) => `${i === 0 ? "M" : "L"}${x(p.month).toFixed(1)},${y(p.soh_upper).toFixed(1)}`).join(" ") +
    " " +
    [...baseline]
      .reverse()
      .map((p) => `L${x(p.month).toFixed(1)},${y(p.soh_lower).toFixed(1)}`)
      .join(" ") +
    " Z";

  return (
    <svg viewBox={`0 0 ${w} ${h}`} className="w-full h-44 overflow-visible">
      {[60, 70, 80, 90, 100].map((tick) => (
        <g key={tick}>
          <line
            x1={padL}
            x2={w - padR}
            y1={y(tick)}
            y2={y(tick)}
            stroke={tick === 70 ? "#D97706" : "#F3F4F6"}
            strokeDasharray={tick === 70 ? "4 4" : undefined}
            strokeWidth={1}
          />
          <text
            x={padL - 6}
            y={y(tick) + 3}
            textAnchor="end"
            className="fill-[#6B7280] text-[10px] font-mono"
          >
            {tick}%
          </text>
        </g>
      ))}
      <path d={areaPath} fill="#0F766E" fillOpacity={0.12} />
      <path d={linePath(baseline)} fill="none" stroke="#0F766E" strokeWidth={2} />
      {simulated && (
        <path
          d={linePath(simulated)}
          fill="none"
          stroke="#0284C7"
          strokeWidth={2}
          strokeDasharray="5 4"
        />
      )}
      {[0, 12, 24, 36].map((m) => (
        <text
          key={m}
          x={x(m)}
          y={h - 6}
          textAnchor="middle"
          className="fill-[#6B7280] text-[10px] font-mono"
        >
          M{m}
        </text>
      ))}
    </svg>
  );
};
