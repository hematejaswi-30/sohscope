import React from "react";
import { Check, Copy } from "lucide-react";
import type { AttachedEvidence, EvaluateResponse } from "../../types/api";
import { formatMoney, getFairPriceBand } from "../../utils/format";

interface RedFlagsTabProps {
  result: EvaluateResponse;
  ageYears: number;
  odometerKm: number;
  evidenceList: AttachedEvidence[];
  onCopySellerQuestions: () => void;
  copiedQuestions: boolean;
}

export const RedFlagsTab: React.FC<RedFlagsTabProps> = ({
  result,
  ageYears,
  odometerKm,
  evidenceList,
  onCopySellerQuestions,
  copiedQuestions,
}) => {
  const { red_flags, valuation, range_analysis, soh_estimate, passport } = result;
  const cur = valuation.currency;
  const band = getFairPriceBand(result);

  const flagsList = red_flags?.flags ?? [];
  const highFlagsCount = flagsList.filter((f) => f.severity === "high").length;
  const checkFlagsCount = flagsList.filter((f) => f.severity === "moderate").length;

  const hasDashboardPhoto = evidenceList.some(
    (e) => e.input.displayed_range_km != null || e.input.odometer_km != null
  );
  const hasChargingSession = evidenceList.some((e) => e.input.kwh_added != null);
  const needEvidenceCount =
    (hasDashboardPhoto ? 0 : 1) + (hasChargingSession ? 0 : 1);

  const riskLabel =
    red_flags?.risk_level === "High"
      ? "High"
      : red_flags?.risk_level === "Moderate"
        ? "Medium"
        : "Low";
  const riskColor =
    riskLabel === "High"
      ? "text-[#B91C1C]"
      : riskLabel === "Medium"
        ? "text-[#92400E]"
        : "text-[#065F46]";
  const markerLeftPct = riskLabel === "High" ? 83 : riskLabel === "Medium" ? 50 : 17;

  return (
    <div className="space-y-4">
      {/* Header */}
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <p className="text-[12px] text-[#6B7280]">
            {passport.vehicle_profile.model_name} · seller claim check
          </p>
          <h1 className="text-[22px] font-bold tracking-tight text-[#111827]">
            Red flags
          </h1>
          <p className="text-[13px] text-[#6B7280] mt-0.5 max-w-xl">
            Does the seller's story match the evidence? Each check compares a claim with
            measured data and shows the gap.
          </p>
        </div>

        <button
          type="button"
          onClick={onCopySellerQuestions}
          className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-[#D1D5DB] bg-white hover:bg-[#F9FAFB] text-[12.5px] font-medium text-[#111827] transition-colors cursor-pointer"
        >
          {copiedQuestions ? (
            <>
              <Check className="w-3.5 h-3.5 text-[#0F766E]" />
              Copied questions
            </>
          ) : (
            <>
              <Copy className="w-3.5 h-3.5" />
              Copy seller questions
            </>
          )}
        </button>
      </div>

      {/* 4-Col KPI Strip */}
      <div className="bg-white rounded-xl border border-[#E5E7EB] grid grid-cols-2 sm:grid-cols-4 divide-y sm:divide-y-0 sm:divide-x divide-[#E5E7EB] shadow-[0_1px_2px_rgba(0,0,0,0.03)]">
        <div className="p-4">
          <div className="text-[12px] text-[#6B7280]">Overall risk</div>
          <div className={`mt-1 text-[24px] font-bold ${riskColor}`}>{riskLabel}</div>
        </div>
        <div className="p-4">
          <div className="text-[12px] text-[#6B7280]">Flags</div>
          <div className="mt-1 text-[24px] font-bold tabular-nums text-[#B91C1C]">
            {highFlagsCount}
          </div>
        </div>
        <div className="p-4">
          <div className="text-[12px] text-[#6B7280]">To check</div>
          <div className="mt-1 text-[24px] font-bold tabular-nums text-[#92400E]">
            {checkFlagsCount}
          </div>
        </div>
        <div className="p-4">
          <div className="text-[12px] text-[#6B7280]">Need evidence</div>
          <div className="mt-1 text-[24px] font-bold tabular-nums text-[#111827]">
            {needEvidenceCount}
          </div>
          <div className="mt-1 text-[11.5px] text-[#6B7280]">
            {needEvidenceCount > 0 ? "Upload to resolve" : "All primary checks covered"}
          </div>
        </div>
      </div>

      {/* Risk Level Bar */}
      <div className="bg-white rounded-xl border border-[#E5E7EB] p-4 shadow-[0_1px_2px_rgba(0,0,0,0.03)]">
        <h2 className="text-[14px] font-semibold text-[#111827]">Risk level</h2>
        <p className="text-[12px] text-[#6B7280] mb-3">
          Based on the checks below. More evidence can lower or raise it.
        </p>

        <div className="relative pt-1 pb-5">
          <div className="h-2.5 w-full rounded-full overflow-hidden grid grid-cols-3 gap-0.5">
            <div className="bg-[#86EFAC]" />
            <div className="bg-[#FCD34D]" />
            <div className="bg-[#FCA5A5]" />
          </div>
          <div
            className="absolute top-0 h-4 w-[3px] bg-[#111827] rounded-full"
            style={{ left: `calc(${markerLeftPct}% - 1.5px)` }}
          />
          <div className="mt-2 flex justify-between text-[11.5px] text-[#6B7280]">
            <span>Low</span>
            <span className="font-semibold text-[#111827]">Medium</span>
            <span>High</span>
          </div>
        </div>
      </div>

      {/* Claim by claim */}
      <div className="bg-white rounded-xl border border-[#E5E7EB] p-4 shadow-[0_1px_2px_rgba(0,0,0,0.03)]">
        <div className="flex flex-wrap items-center justify-between gap-2 mb-2">
          <h2 className="text-[14px] font-semibold text-[#111827]">Claim by claim</h2>
          <span className="text-[11.5px] text-[#6B7280]">
            Flags mark inconsistencies, not proof of fraud
          </span>
        </div>

        <div className="divide-y divide-[#F3F4F6]">
          {/* Active backend flags */}
          {flagsList.map((flag) => {
            const isHigh = flag.severity === "high";
            let sellerClaim = "Stated in listing";
            let evidenceVal = `${soh_estimate.toFixed(1)}% SoH`;
            let gapVal = flag.severity === "high" ? "Mismatch" : "Verify";

            if (flag.code.includes("PRICE") && valuation.seller_asking_price != null) {
              sellerClaim = formatMoney(valuation.seller_asking_price, cur);
              evidenceVal = `${formatMoney(band.fair, cur)} fair`;
              const d = valuation.asking_vs_fair_delta ?? 0;
              gapVal = `${d > 0 ? "+" : ""}${formatMoney(d, cur)}`;
            } else if (flag.code.includes("RANGE")) {
              sellerClaim = `${Math.round(range_analysis.claimed_range_km)} km (${range_analysis.range_standard})`;
              evidenceVal = `≈ ${Math.round(range_analysis.winter_range_km)} km winter`;
              gapVal = `-${Math.round(range_analysis.claimed_range_km - range_analysis.winter_range_km)} km`;
            }

            return (
              <div key={flag.code} className="py-3.5 space-y-2">
                <div className="flex items-center gap-2.5">
                  <span
                    className={`px-2 py-0.5 rounded text-[11px] font-semibold ${
                      isHigh
                        ? "bg-[#FEF2F2] text-[#991B1B]"
                        : "bg-[#FEF3C7] text-[#92400E]"
                    }`}
                  >
                    {isHigh ? "Flag" : "Check"}
                  </span>
                  <span className="text-[13.5px] font-semibold text-[#111827]">
                    {flag.title}
                  </span>
                </div>

                <div className="grid grid-cols-3 gap-3 text-[12.5px] pl-1">
                  <div>
                    <div className="text-[11px] text-[#6B7280]">Seller claim</div>
                    <div className="font-mono font-medium text-[#111827] tabular-nums">
                      {sellerClaim}
                    </div>
                  </div>
                  <div>
                    <div className="text-[11px] text-[#6B7280]">Evidence</div>
                    <div className="font-mono font-medium text-[#111827] tabular-nums">
                      {evidenceVal}
                    </div>
                  </div>
                  <div>
                    <div className="text-[11px] text-[#6B7280]">Gap</div>
                    <div
                      className={`font-mono font-semibold tabular-nums ${
                        isHigh ? "text-[#B91C1C]" : "text-[#92400E]"
                      }`}
                    >
                      {gapVal}
                    </div>
                  </div>
                </div>

                <p className="text-[12px] text-[#6B7280] pl-1">{flag.detail}</p>
              </div>
            );
          })}

          {/* Clear wear check if not flagged */}
          {!flagsList.some((f) => f.code === "AGE_ODOMETER_MISMATCH") && (
            <div className="py-3.5 space-y-2">
              <div className="flex items-center gap-2.5">
                <span className="px-2 py-0.5 rounded text-[11px] font-semibold bg-[#ECFDF5] text-[#065F46]">
                  Clear
                </span>
                <span className="text-[13.5px] font-semibold text-[#111827]">
                  Age and odometer fit the wear pattern
                </span>
              </div>
              <div className="grid grid-cols-3 gap-3 text-[12.5px] pl-1">
                <div>
                  <div className="text-[11px] text-[#6B7280]">Seller claim</div>
                  <div className="font-mono font-medium text-[#111827] tabular-nums">
                    {ageYears} y · {odometerKm.toLocaleString()} km
                  </div>
                </div>
                <div>
                  <div className="text-[11px] text-[#6B7280]">Evidence</div>
                  <div className="font-mono font-medium text-[#111827] tabular-nums">
                    SoH {soh_estimate.toFixed(1)}%
                  </div>
                </div>
                <div>
                  <div className="text-[11px] text-[#6B7280]">Gap</div>
                  <div className="font-mono font-semibold text-[#065F46]">Consistent</div>
                </div>
              </div>
              <p className="text-[12px] text-[#6B7280] pl-1">
                Battery health is in line with age and distance. No sign of a mismatch.
              </p>
            </div>
          )}

          {/* Evidence-dependent checks */}
          {!hasDashboardPhoto && (
            <div className="py-3.5 space-y-2">
              <div className="flex items-center gap-2.5">
                <span className="px-2 py-0.5 rounded text-[11px] font-semibold bg-[#ECFDF5] text-[#065F46]">
                  Needs evidence
                </span>
                <span className="text-[13.5px] font-semibold text-[#111827]">
                  Odometer against the dashboard photo
                </span>
              </div>
              <div className="grid grid-cols-3 gap-3 text-[12.5px] pl-1">
                <div>
                  <div className="text-[11px] text-[#6B7280]">Seller claim</div>
                  <div className="font-mono font-medium text-[#111827] tabular-nums">
                    {odometerKm.toLocaleString()} km
                  </div>
                </div>
                <div>
                  <div className="text-[11px] text-[#6B7280]">Evidence</div>
                  <div className="font-mono font-medium text-[#6B7280]">No photo yet</div>
                </div>
                <div>
                  <div className="text-[11px] text-[#6B7280]">Gap</div>
                  <div className="font-mono text-[#6B7280]">Not checked</div>
                </div>
              </div>
              <p className="text-[12px] text-[#6B7280] pl-1">
                Upload a dashboard photo to compare the odometer reading with the listing.
              </p>
            </div>
          )}

          {!hasChargingSession && (
            <div className="py-3.5 space-y-2">
              <div className="flex items-center gap-2.5">
                <span className="px-2 py-0.5 rounded text-[11px] font-semibold bg-[#ECFDF5] text-[#065F46]">
                  Needs evidence
                </span>
                <span className="text-[13.5px] font-semibold text-[#111827]">
                  Charging claims against physics
                </span>
              </div>
              <div className="grid grid-cols-3 gap-3 text-[12.5px] pl-1">
                <div>
                  <div className="text-[11px] text-[#6B7280]">Seller claim</div>
                  <div className="font-mono font-medium text-[#6B7280]">
                    Pending session
                  </div>
                </div>
                <div>
                  <div className="text-[11px] text-[#6B7280]">Evidence</div>
                  <div className="font-mono font-medium text-[#6B7280]">No session yet</div>
                </div>
                <div>
                  <div className="text-[11px] text-[#6B7280]">Gap</div>
                  <div className="font-mono text-[#6B7280]">Not checked</div>
                </div>
              </div>
              <p className="text-[12px] text-[#6B7280] pl-1">
                A charging screenshot lets us test whether the kWh and charge % can
                physically match.
              </p>
            </div>
          )}

          {/* Neutral metadata note */}
          <div className="py-3.5 space-y-2">
            <div className="flex items-center gap-2.5">
              <span className="px-2 py-0.5 rounded text-[11px] font-semibold bg-[#F3F4F6] text-[#4B5563]">
                Neutral
              </span>
              <span className="text-[13.5px] font-semibold text-[#111827]">
                Photo metadata
              </span>
            </div>
            <p className="text-[12px] text-[#6B7280] pl-1">
              Screenshots and messaging apps strip metadata, so missing data is never
              treated as a flag. Only a clear contradiction, such as a date far from the
              claim, is raised.
            </p>
          </div>
        </div>
      </div>

      <p className="text-[11.5px] text-[#6B7280]">
        Estimates are approximate and not professional advice. Confirm with a physical
        inspection before paying.
      </p>
    </div>
  );
};
