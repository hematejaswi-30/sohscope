import React, { useState } from "react";
import { Check, Copy, Printer } from "lucide-react";
import type { EvaluateResponse } from "../../types/api";
import { formatMoney } from "../../utils/format";

interface PassportTabProps {
  result: EvaluateResponse;
}

export const PassportTab: React.FC<PassportTabProps> = ({ result }) => {
  const [copiedId, setCopiedId] = useState(false);

  const {
    passport,
    soh_estimate,
    soh_lower,
    soh_upper,
    uncertainty_posture,
    range_analysis,
    valuation,
    shap_attributions,
    evidence_fusion,
  } = result;

  const vp = passport.vehicle_profile;
  const cur = valuation.currency;
  const evidenceApplied = Boolean(evidence_fusion?.evidence_applied);

  const handleCopyId = async () => {
    await navigator.clipboard.writeText(passport.assessment_id);
    setCopiedId(true);
    setTimeout(() => setCopiedId(false), 2000);
  };

  return (
    <div className="space-y-4">
      {/* Header (hidden when printing) */}
      <div className="no-print flex flex-wrap items-start justify-between gap-3">
        <div>
          <p className="text-[12px] text-[#6B7280]">
            {vp.model_name} · assessment record
          </p>
          <h1 className="text-[22px] font-bold tracking-tight text-[#111827]">
            Battery Passport
          </h1>
          <p className="text-[13px] text-[#6B7280] mt-0.5 max-w-xl">
            A one-page certificate that packs the whole assessment into something a buyer
            can print, share or show to a seller or lender.
          </p>
        </div>

        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={handleCopyId}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-[#D1D5DB] bg-white hover:bg-[#F9FAFB] text-[12.5px] font-medium text-[#111827] transition-colors cursor-pointer"
          >
            {copiedId ? (
              <>
                <Check className="w-3.5 h-3.5 text-[#0F766E]" />
                Copied ID
              </>
            ) : (
              <>
                <Copy className="w-3.5 h-3.5" />
                Copy ID
              </>
            )}
          </button>

          <button
            type="button"
            onClick={() => window.print()}
            className="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-lg bg-[#0F766E] hover:bg-[#115E59] text-white text-[12.5px] font-medium transition-colors cursor-pointer"
          >
            <Printer className="w-3.5 h-3.5" />
            Print / export PDF
          </button>
        </div>
      </div>

      {/* Printable Certificate */}
      <article className="print-only-full bg-white rounded-xl border border-[#D1D5DB] p-6 shadow-[0_1px_2px_rgba(0,0,0,0.03)] space-y-6">
        {/* Certificate Top */}
        <div className="flex flex-wrap items-start justify-between gap-4 pb-4 border-b border-[#E5E7EB]">
          <div>
            <p className="text-[11px] font-semibold tracking-wider uppercase text-[#6B7280]">
              SOFTWARE-ONLY ESTIMATION · EU BATTERY REGULATION 2023/1542 STYLE
            </p>
            <h2 className="mt-1 text-[20px] font-bold text-[#111827]">
              SoHScope Battery Passport
            </h2>
          </div>

          <div className="text-right">
            <div className="text-[11px] text-[#6B7280]">Assessment ID</div>
            <div className="font-mono text-[12.5px] font-semibold text-[#111827]">
              {passport.assessment_id}
            </div>
            <div className="text-[11px] text-[#6B7280] mt-0.5">
              Generated {passport.generated_at_utc}
            </div>
          </div>
        </div>

        {/* Sections 1 & 2 */}
        <div className="grid grid-cols-1 md:grid-cols-2 gap-8">
          <div>
            <h3 className="text-[11px] font-bold tracking-wider uppercase text-[#0F766E] mb-2">
              1 · VEHICLE AND CELL PROFILE
            </h3>
            <dl className="divide-y divide-[#F3F4F6] text-[12.5px]">
              <div className="py-2 flex justify-between">
                <dt className="text-[#6B7280]">Model</dt>
                <dd className="font-mono font-medium text-[#111827]">{vp.model_name}</dd>
              </div>
              <div className="py-2 flex justify-between">
                <dt className="text-[#6B7280]">Market</dt>
                <dd className="font-mono font-medium text-[#111827]">{vp.market}</dd>
              </div>
              <div className="py-2 flex justify-between">
                <dt className="text-[#6B7280]">Capacity</dt>
                <dd className="font-mono font-medium text-[#111827]">
                  {vp.battery_capacity_kwh} kWh
                </dd>
              </div>
              <div className="py-2 flex justify-between">
                <dt className="text-[#6B7280]">Chemistry</dt>
                <dd className="font-mono font-medium text-[#111827]">
                  {vp.chemistry}, {vp.cell_format.toLowerCase()}
                </dd>
              </div>
              <div className="py-2 flex justify-between">
                <dt className="text-[#6B7280]">Cooling</dt>
                <dd className="font-mono font-medium text-[#111827]">
                  {vp.cooling}, {vp.nominal_voltage_v} V
                </dd>
              </div>
            </dl>
          </div>

          <div>
            <h3 className="text-[11px] font-bold tracking-wider uppercase text-[#0F766E] mb-2">
              2 · CERTIFIED HEALTH
            </h3>
            <dl className="divide-y divide-[#F3F4F6] text-[12.5px]">
              <div className="py-2 flex justify-between">
                <dt className="text-[#6B7280]">Mode</dt>
                <dd className="font-mono font-medium text-[#111827]">
                  {result.mode === "pro" ? "Pro telemetry lab" : "Buyer usage proxy"}
                </dd>
              </div>
              <div className="py-2 flex justify-between">
                <dt className="text-[#6B7280]">State of health</dt>
                <dd className="font-mono font-semibold text-[#111827]">
                  {soh_estimate.toFixed(1)}%
                </dd>
              </div>
              <div className="py-2 flex justify-between">
                <dt className="text-[#6B7280]">90% interval</dt>
                <dd className="font-mono font-medium text-[#111827]">
                  {soh_lower.toFixed(1)}–{soh_upper.toFixed(1)}%
                </dd>
              </div>
              <div className="py-2 flex justify-between">
                <dt className="text-[#6B7280]">Uncertainty</dt>
                <dd className="font-mono font-medium text-[#111827]">
                  {uncertainty_posture}
                </dd>
              </div>
              <div className="py-2 flex justify-between">
                <dt className="text-[#6B7280]">Grade</dt>
                <dd className="font-mono font-semibold text-[#111827]">
                  {passport.health_grade}
                </dd>
              </div>
            </dl>
          </div>
        </div>

        {/* Sections 3 & 4 */}
        <div className="grid grid-cols-1 md:grid-cols-2 gap-8">
          <div>
            <h3 className="text-[11px] font-bold tracking-wider uppercase text-[#0F766E] mb-2">
              3 · REAL-WORLD RANGE
            </h3>
            <dl className="divide-y divide-[#F3F4F6] text-[12.5px]">
              <div className="py-2 flex justify-between">
                <dt className="text-[#6B7280]">
                  Claimed ({range_analysis.range_standard})
                </dt>
                <dd className="font-mono font-medium text-[#111827]">
                  {Math.round(range_analysis.claimed_range_km)} km
                </dd>
              </div>
              <div className="py-2 flex justify-between">
                <dt className="text-[#6B7280]">Blended</dt>
                <dd className="font-mono font-medium text-[#111827]">
                  {Math.round(range_analysis.realistic_blended_km)} km
                </dd>
              </div>
              <div className="py-2 flex justify-between">
                <dt className="text-[#6B7280]">Summer / winter</dt>
                <dd className="font-mono font-medium text-[#111827]">
                  {Math.round(range_analysis.summer_range_km)} /{" "}
                  {Math.round(range_analysis.winter_range_km)} km
                </dd>
              </div>
              <div className="py-2 flex justify-between">
                <dt className="text-[#6B7280]">City / highway</dt>
                <dd className="font-mono font-medium text-[#111827]">
                  {Math.round(range_analysis.city_range_km)} /{" "}
                  {Math.round(range_analysis.highway_range_km)} km
                </dd>
              </div>
              <div className="py-2 flex justify-between">
                <dt className="text-[#6B7280]">Worst case vs claim</dt>
                <dd className="font-mono font-medium text-[#B91C1C]">
                  -{range_analysis.worst_case_overstatement_pct.toFixed(1)}%
                </dd>
              </div>
            </dl>
          </div>

          <div>
            <h3 className="text-[11px] font-bold tracking-wider uppercase text-[#0F766E] mb-2">
              4 · WARRANTY AND RESALE
            </h3>
            <dl className="divide-y divide-[#F3F4F6] text-[12.5px]">
              <div className="py-2 flex justify-between">
                <dt className="text-[#6B7280]">70% threshold</dt>
                <dd className="font-mono font-medium text-[#111827]">
                  {passport.warranty_status}
                </dd>
              </div>
              <div className="py-2 flex justify-between">
                <dt className="text-[#6B7280]">Peer baseline</dt>
                <dd className="font-mono font-medium text-[#111827]">
                  {formatMoney(valuation.baseline_market_value, cur)}
                </dd>
              </div>
              <div className="py-2 flex justify-between">
                <dt className="text-[#6B7280]">Fair resale</dt>
                <dd className="font-mono font-semibold text-[#111827]">
                  {formatMoney(valuation.fair_resale_value, cur)}
                </dd>
              </div>
              <div className="py-2 flex justify-between">
                <dt className="text-[#6B7280]">Seller asking</dt>
                <dd className="font-mono font-medium text-[#111827]">
                  {valuation.asking_vs_fair_delta != null
                    ? valuation.asking_vs_fair_delta > 0
                      ? `+${formatMoney(valuation.asking_vs_fair_delta, cur)} above`
                      : `${formatMoney(Math.abs(valuation.asking_vs_fair_delta), cur)} below`
                    : "Not provided"}
                </dd>
              </div>
            </dl>
          </div>
        </div>

        {/* Section 5 */}
        <div>
          <h3 className="text-[11px] font-bold tracking-wider uppercase text-[#0F766E] mb-2">
            5 · TOP DEGRADATION DRIVERS
          </h3>
          <dl className="divide-y divide-[#F3F4F6] text-[12.5px]">
            {shap_attributions.slice(0, 3).map((d) => (
              <div key={d.feature} className="py-2 flex justify-between">
                <dt className="text-[#111827]">{d.display_label}</dt>
                <dd
                  className={`font-mono font-semibold tabular-nums ${
                    d.shap_value >= 0 ? "text-[#0F766E]" : "text-[#B91C1C]"
                  }`}
                >
                  {d.shap_value >= 0 ? "+" : ""}
                  {d.shap_value.toFixed(2)}%
                </dd>
              </div>
            ))}
          </dl>
        </div>

        {/* Footer */}
        <div className="pt-3 border-t border-[#E5E7EB] flex flex-wrap items-center justify-between gap-3">
          <span
            className={`px-2.5 py-1 rounded text-[11.5px] font-medium ${
              evidenceApplied
                ? "bg-[#ECFDF5] text-[#065F46]"
                : "bg-[#FEF3C7] text-[#92400E]"
            }`}
          >
            {evidenceApplied
              ? "Evidence: charging/dashboard attached"
              : "Evidence: self-reported only"}
          </span>
          <p className="text-[11px] text-[#6B7280] max-w-md">
            An estimate from stated inputs and a model, not a physical test. Flags mark
            inconsistencies, not fraud. Not professional advice.
          </p>
        </div>
      </article>
    </div>
  );
};
