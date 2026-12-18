import React, { useState } from "react";
import { Check, Copy } from "lucide-react";
import type { BuyerTabId, EvaluateResponse } from "../../types/api";

interface RangeAuditTabProps {
  result: EvaluateResponse;
  climateLabel: string;
  drivingLabel: string;
  onOpenTab: (tab: BuyerTabId) => void;
}

export const RangeAuditTab: React.FC<RangeAuditTabProps> = ({
  result,
  climateLabel,
  drivingLabel,
  onOpenTab,
}) => {
  const [dailyCommuteKm, setDailyCommuteKm] = useState<number>(90);
  const [copiedSummary, setCopiedSummary] = useState(false);

  const { range_analysis, passport, soh_estimate } = result;
  const claimed = range_analysis.claimed_range_km;
  const bestCase = Math.max(
    range_analysis.city_range_km,
    range_analysis.summer_range_km,
    range_analysis.highway_range_km,
    range_analysis.winter_range_km
  );
  const worstCase = Math.min(
    range_analysis.city_range_km,
    range_analysis.summer_range_km,
    range_analysis.highway_range_km,
    range_analysis.winter_range_km
  );
  const worstDiffKm = Math.round(claimed - worstCase);
  const worstOverPct = range_analysis.worst_case_overstatement_pct;

  const scenarios = [
    {
      label: "City regen",
      km: range_analysis.city_range_km,
      pct: range_analysis.overstatement_pct_by_condition.city ??
        ((claimed - range_analysis.city_range_km) / claimed) * 100,
      isWorst: false,
    },
    {
      label: "Summer AC",
      km: range_analysis.summer_range_km,
      pct: range_analysis.overstatement_pct_by_condition.summer ??
        ((claimed - range_analysis.summer_range_km) / claimed) * 100,
      isWorst: false,
    },
    {
      label: "Highway",
      km: range_analysis.highway_range_km,
      pct: range_analysis.overstatement_pct_by_condition.highway ??
        ((claimed - range_analysis.highway_range_km) / claimed) * 100,
      isWorst: false,
    },
    {
      label: "Winter cold",
      km: range_analysis.winter_range_km,
      pct: range_analysis.overstatement_pct_by_condition.winter ??
        ((claimed - range_analysis.winter_range_km) / claimed) * 100,
      isWorst: true,
    },
  ];

  // Commute check math
  const safeCommute = Math.max(1, dailyCommuteKm || 1);
  const winterSharePct = Math.round((safeCommute / Math.max(1, range_analysis.winter_range_km)) * 100);
  const winterDaysPerCharge = (range_analysis.winter_range_km / safeCommute).toFixed(1);
  const summerDaysPerCharge = (range_analysis.summer_range_km / safeCommute).toFixed(1);
  const commuteFits = winterSharePct <= 80;

  const handleCopyRangeSummary = async () => {
    const text =
      `${passport.vehicle_profile.model_name} Range Audit (${soh_estimate.toFixed(1)}% SoH): ` +
      `Claimed ${Math.round(claimed)} km (${range_analysis.range_standard}) vs. ` +
      `Blended ${Math.round(range_analysis.realistic_blended_km)} km, ` +
      `City ${range_analysis.city_range_km.toFixed(1)} km, ` +
      `Summer AC ${range_analysis.summer_range_km.toFixed(1)} km, ` +
      `Highway ${range_analysis.highway_range_km.toFixed(1)} km, ` +
      `Winter ${range_analysis.winter_range_km.toFixed(1)} km (-${worstOverPct.toFixed(1)}%).`;
    await navigator.clipboard.writeText(text);
    setCopiedSummary(true);
    setTimeout(() => setCopiedSummary(false), 2000);
  };

  return (
    <div className="space-y-4">
      {/* Page Title */}
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <p className="text-[12px] text-[#6B7280]">
            {passport.vehicle_profile.model_name} · {climateLabel} · {drivingLabel}
          </p>
          <h1 className="text-[22px] font-bold tracking-tight text-[#111827]">
            Range audit
          </h1>
          <p className="text-[13px] text-[#6B7280] mt-0.5 max-w-xl">
            Will this car really go as far as the dashboard says? We compare the claimed
            range with physics-adjusted real-world range.
          </p>
        </div>

        <button
          type="button"
          onClick={handleCopyRangeSummary}
          className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-[#D1D5DB] bg-white hover:bg-[#F9FAFB] text-[12.5px] font-medium text-[#111827] transition-colors cursor-pointer"
        >
          {copiedSummary ? (
            <>
              <Check className="w-3.5 h-3.5 text-[#0F766E]" />
              Copied summary
            </>
          ) : (
            <>
              <Copy className="w-3.5 h-3.5" />
              Copy range summary
            </>
          )}
        </button>
      </div>

      {/* Hero Overstatement Banner */}
      <div className="rounded-xl bg-[#FEF2F2] border border-[#FECACA] px-5 py-4 flex flex-wrap items-center gap-5">
        <div className="font-mono text-[28px] font-bold tabular-nums text-[#B91C1C]">
          -{worstOverPct.toFixed(1)}%
        </div>
        <div>
          <div className="text-[14px] font-semibold text-[#991B1B]">
            The dashboard overstates {range_analysis.worst_case_condition} range
          </div>
          <div className="text-[12.5px] text-[#991B1B]/90">
            The car claims {Math.round(claimed)} km on the {range_analysis.range_standard}{" "}
            cycle. In cold weather expect about {Math.round(worstCase)} km, which is{" "}
            {worstDiffKm} km less.
          </div>
        </div>
      </div>

      {/* 4-Column Metric Strip */}
      <div className="bg-white rounded-xl border border-[#E5E7EB] grid grid-cols-2 sm:grid-cols-4 divide-y sm:divide-y-0 sm:divide-x divide-[#E5E7EB] shadow-[0_1px_2px_rgba(0,0,0,0.03)]">
        <div className="p-4">
          <div className="text-[12px] text-[#6B7280]">
            Claimed ({range_analysis.range_standard})
          </div>
          <div className="mt-1 text-[24px] font-bold tabular-nums text-[#111827]">
            {Math.round(claimed)} km
          </div>
        </div>
        <div className="p-4">
          <div className="text-[12px] text-[#6B7280]">Blended real-world</div>
          <div className="mt-1 text-[24px] font-bold tabular-nums text-[#111827]">
            {Math.round(range_analysis.realistic_blended_km)} km
          </div>
          <div className="mt-1 text-[11.5px] text-[#6B7280]">Typical mixed use</div>
        </div>
        <div className="p-4">
          <div className="text-[12px] text-[#6B7280]">Best case</div>
          <div className="mt-1 text-[24px] font-bold tabular-nums text-[#111827]">
            {bestCase.toFixed(1)} km
          </div>
          <div className="mt-1 text-[11.5px] text-[#6B7280]">City with regen</div>
        </div>
        <div className="p-4">
          <div className="text-[12px] text-[#6B7280]">Worst case</div>
          <div className="mt-1 text-[24px] font-bold tabular-nums text-[#B91C1C]">
            {worstCase.toFixed(1)} km
          </div>
          <div className="mt-1 text-[11.5px] text-[#6B7280]">Winter cold</div>
        </div>
      </div>

      {/* Claimed vs Real-World by Scenario */}
      <div className="bg-white rounded-xl border border-[#E5E7EB] p-4 shadow-[0_1px_2px_rgba(0,0,0,0.03)]">
        <h2 className="text-[14px] font-semibold text-[#111827]">
          Claimed vs real-world, by scenario
        </h2>
        <p className="text-[12px] text-[#6B7280] mb-4">
          Each bar is a share of the {Math.round(claimed)} km claim. Dashed line marks the
          claim.
        </p>

        <div className="relative space-y-3">
          {scenarios.map((s) => {
            const sharePct = Math.max(4, Math.min(100, (s.km / Math.max(1, claimed)) * 100));
            return (
              <div
                key={s.label}
                className="grid grid-cols-[96px_1fr_112px] items-center gap-3"
              >
                <span className="text-[12.5px] text-[#4B5563]">{s.label}</span>
                <div className="relative h-4 w-full rounded bg-[#F3F4F6]">
                  <div
                    className={`h-full rounded ${
                      s.isWorst ? "bg-[#B91C1C]" : "bg-[#0F766E]"
                    }`}
                    style={{ width: `${sharePct}%` }}
                  />
                  {/* Dashed 100% claim line at right edge */}
                  <div className="absolute right-0 -top-1 -bottom-1 border-r border-dashed border-[#9CA3AF]" />
                </div>
                <div className="flex items-center justify-end gap-2">
                  <span className="font-mono text-[12.5px] font-medium tabular-nums text-[#111827]">
                    {s.km.toFixed(1)}
                  </span>
                  <span
                    className={`px-1.5 py-0.5 rounded text-[11px] font-mono font-semibold tabular-nums ${
                      s.isWorst || s.pct >= 45
                        ? "bg-[#FEF2F2] text-[#991B1B]"
                        : "bg-[#FEF3C7] text-[#92400E]"
                    }`}
                  >
                    -{s.pct.toFixed(1)}%
                  </span>
                </div>
              </div>
            );
          })}
        </div>

        <p className="mt-3 text-[11.5px] text-[#6B7280]">
          Range in km. Claimed {range_analysis.range_standard}: {Math.round(claimed)}.
        </p>
      </div>

      {/* 2-Column: How each bar is built + Commute check */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        <div className="bg-white rounded-xl border border-[#E5E7EB] p-4 shadow-[0_1px_2px_rgba(0,0,0,0.03)]">
          <h2 className="text-[14px] font-semibold text-[#111827]">
            How each bar is built
          </h2>
          <p className="text-[12px] text-[#6B7280] mb-3">
            So every number can be checked
          </p>

          <ol className="divide-y divide-[#F3F4F6] text-[12.5px]">
            <li className="py-2.5 flex items-start gap-2.5">
              <span className="w-5 h-5 rounded bg-[#ECFDF5] text-[#0F766E] font-semibold text-[11px] flex items-center justify-center shrink-0 mt-0.5">
                1
              </span>
              <div>
                <div className="font-semibold text-[#111827]">Start from the claim</div>
                <div className="text-[#6B7280]">
                  Official {Math.round(claimed)} km {range_analysis.range_standard} rating
                  for this model.
                </div>
              </div>
            </li>
            <li className="py-2.5 flex items-start gap-2.5">
              <span className="w-5 h-5 rounded bg-[#ECFDF5] text-[#0F766E] font-semibold text-[11px] flex items-center justify-center shrink-0 mt-0.5">
                2
              </span>
              <div>
                <div className="font-semibold text-[#111827]">Scale for battery health</div>
                <div className="text-[#6B7280]">
                  Uses the certified SoH of {soh_estimate.toFixed(1)}%.
                </div>
              </div>
            </li>
            <li className="py-2.5 flex items-start gap-2.5">
              <span className="w-5 h-5 rounded bg-[#ECFDF5] text-[#0F766E] font-semibold text-[11px] flex items-center justify-center shrink-0 mt-0.5">
                3
              </span>
              <div>
                <div className="font-semibold text-[#111827]">
                  Adjust for temperature and AC
                </div>
                <div className="text-[#6B7280]">
                  Applies ambient climate and HVAC cabin thermal load per scenario.
                </div>
              </div>
            </li>
            <li className="py-2.5 flex items-start gap-2.5">
              <span className="w-5 h-5 rounded bg-[#ECFDF5] text-[#0F766E] font-semibold text-[11px] flex items-center justify-center shrink-0 mt-0.5">
                4
              </span>
              <div>
                <div className="font-semibold text-[#111827]">
                  Adjust for speed and regen
                </div>
                <div className="text-[#6B7280]">
                  Models aerodynamic drag on highways vs regenerative braking in city traffic.
                </div>
              </div>
            </li>
          </ol>
        </div>

        <div className="bg-white rounded-xl border border-[#E5E7EB] p-4 shadow-[0_1px_2px_rgba(0,0,0,0.03)]">
          <h2 className="text-[14px] font-semibold text-[#111827]">Commute check</h2>
          <p className="text-[12px] text-[#6B7280] mb-3">
            Can this car do your daily distance?
          </p>

          <label
            htmlFor="daily-commute-input"
            className="block text-[12px] font-medium text-[#4B5563] mb-1"
          >
            Daily round trip (km)
          </label>
          <input
            id="daily-commute-input"
            type="number"
            min={1}
            max={600}
            value={dailyCommuteKm}
            onChange={(e) => setDailyCommuteKm(Math.max(1, parseFloat(e.target.value) || 1))}
            className="w-full h-9 px-3 text-[13px] tabular-nums bg-white border border-[#D1D5DB] rounded-lg text-[#111827] focus:outline-none focus:border-[#0F766E] mb-3"
          />

          <dl className="divide-y divide-[#F3F4F6] text-[12.5px]">
            <div className="py-2 flex justify-between">
              <dt className="text-[#4B5563]">Winter: share of a full charge used</dt>
              <dd className="font-mono font-semibold tabular-nums text-[#111827]">
                {winterSharePct}%
              </dd>
            </div>
            <div className="py-2 flex justify-between">
              <dt className="text-[#4B5563]">Winter: days per charge</dt>
              <dd className="font-mono font-semibold tabular-nums text-[#111827]">
                {winterDaysPerCharge}
              </dd>
            </div>
            <div className="py-2 flex justify-between">
              <dt className="text-[#4B5563]">Summer AC: days per charge</dt>
              <dd className="font-mono font-semibold tabular-nums text-[#111827]">
                {summerDaysPerCharge}
              </dd>
            </div>
          </dl>

          <div className="mt-3">
            <span
              className={`inline-flex items-center px-2.5 py-1 rounded-md text-[12px] font-medium ${
                commuteFits
                  ? "bg-[#ECFDF5] text-[#065F46]"
                  : "bg-[#FEF3C7] text-[#92400E]"
              }`}
            >
              {commuteFits
                ? "Comfortably covers this commute"
                : "Tight margin in winter — plan daily charging"}
            </span>
          </div>
        </div>
      </div>

      {/* Bottom Red Flags Link Card */}
      <div className="bg-white rounded-xl border border-[#E5E7EB] p-4 flex flex-wrap items-center justify-between gap-3 shadow-[0_1px_2px_rgba(0,0,0,0.03)]">
        <div>
          <h3 className="text-[14px] font-semibold text-[#111827]">
            Seller quoted the claimed range?
          </h3>
          <p className="text-[12px] text-[#6B7280]">
            If the listing says {Math.round(claimed)} km, the Red flags page marks it as
            inconsistent with the real-world range above.
          </p>
        </div>
        <button
          type="button"
          onClick={() => onOpenTab("red_flags")}
          className="px-3.5 py-2 rounded-lg border border-[#D1D5DB] bg-white hover:bg-[#F9FAFB] text-[12.5px] font-medium text-[#111827] transition-colors cursor-pointer"
        >
          Go to Red flags
        </button>
      </div>
    </div>
  );
};
