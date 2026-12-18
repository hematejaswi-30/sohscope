import React, { useRef, useState } from "react";
import { Download, FileSpreadsheet, Upload } from "lucide-react";
import { evaluatePro } from "../api/client";
import type { CatalogResponse, EvaluateResponse } from "../types/api";
import { formatMoney } from "../utils/format";

interface ProLabViewProps {
  catalog: CatalogResponse;
}

export const ProLabView: React.FC<ProLabViewProps> = ({ catalog }) => {
  const fileInputRef = useRef<HTMLInputElement | null>(null);
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [evModelId, setEvModelId] = useState("mg_zs_ev");
  const [climateId, setClimateId] = useState("moderate");
  const [drivingId, setDrivingId] = useState("mixed");
  const [ageYears, setAgeYears] = useState("3.0");
  const [odometerKm, setOdometerKm] = useState("45000");
  const [fastChargePct, setFastChargePct] = useState("30");
  const [askingPrice, setAskingPrice] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [proResult, setProResult] = useState<EvaluateResponse | null>(null);

  const handleRunPro = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedFile) {
      setError("Select a UTF-8 discharge telemetry CSV file first.");
      return;
    }
    setError(null);
    setLoading(true);
    try {
      const form = new FormData();
      form.append("file", selectedFile);
      form.append("ev_model_id", evModelId);
      form.append("city_climate", climateId);
      form.append("driving_mix", drivingId);
      form.append("age_years", ageYears);
      form.append("odometer_km", odometerKm);
      form.append("fast_charging_pct", fastChargePct);
      if (askingPrice.trim() !== "") {
        form.append("seller_asking_price", askingPrice.trim());
      }
      const res = await evaluatePro(form);
      setProResult(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to evaluate Pro CSV");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="max-w-[1280px] mx-auto px-4 sm:px-6 py-6">
      <div className="flex flex-col lg:flex-row gap-6 items-start">
        {/* Main Pro Lab Output */}
        <div className="flex-1 min-w-0 space-y-4 w-full">
          <div className="flex flex-wrap items-start justify-between gap-3">
            <div>
              <p className="text-[12px] text-[#6B7280]">
                Direct cycler telemetry ingestion · zero proxy inflation
              </p>
              <h1 className="text-[22px] font-bold tracking-tight text-[#111827]">
                Pro Mode Telemetry Lab
              </h1>
              <p className="text-[13px] text-[#6B7280] mt-0.5 max-w-2xl">
                Upload a strict UTF-8 discharge cycle CSV to compute 90% MAPIE conformal
                bounds and TreeSHAP attributions directly from measured cell telemetry.
              </p>
            </div>

            <a
              id="btn-download-sample-csv"
              href="/api/v1/pro/sample-csv"
              download="sample_pro_telemetry.csv"
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-[#D1D5DB] bg-white hover:bg-[#F9FAFB] text-[12.5px] font-medium text-[#111827] transition-colors"
            >
              <Download className="w-3.5 h-3.5" />
              Download sample CSV
            </a>
          </div>

          {proResult ? (
            <div className="space-y-4">
              {/* 4-Col KPI Strip */}
              <div className="bg-white rounded-xl border border-[#E5E7EB] grid grid-cols-2 sm:grid-cols-4 divide-y sm:divide-y-0 sm:divide-x divide-[#E5E7EB] shadow-[0_1px_2px_rgba(0,0,0,0.03)]">
                <div className="p-4">
                  <div className="text-[12px] text-[#6B7280]">Measured SoH</div>
                  <div className="mt-1 text-[26px] font-bold tabular-nums text-[#111827]">
                    {proResult.soh_estimate.toFixed(1)}%
                  </div>
                  <span className="mt-1 inline-flex px-2 py-0.5 rounded bg-[#ECFDF5] text-[#065F46] text-[11px] font-semibold">
                    Grade {proResult.passport.health_grade}
                  </span>
                </div>
                <div className="p-4">
                  <div className="text-[12px] text-[#6B7280]">90% MAPIE interval</div>
                  <div className="mt-1 text-[22px] font-bold tabular-nums text-[#111827]">
                    {proResult.soh_lower.toFixed(1)}–{proResult.soh_upper.toFixed(1)}%
                  </div>
                  <div className="mt-1 text-[12px] text-[#6B7280] tabular-nums">
                    Width {proResult.interval_width.toFixed(1)}%
                  </div>
                </div>
                <div className="p-4">
                  <div className="text-[12px] text-[#6B7280]">Cycles ingested</div>
                  <div className="mt-1 text-[24px] font-bold tabular-nums text-[#111827]">
                    {proResult.pro_telemetry?.row_count ?? "—"}
                  </div>
                  <div className="mt-1 text-[12px] text-[#6B7280]">
                    {proResult.uncertainty_posture} uncertainty
                  </div>
                </div>
                <div className="p-4">
                  <div className="text-[12px] text-[#6B7280]">Fair resale value</div>
                  <div className="mt-1 text-[24px] font-bold tabular-nums text-[#0F766E]">
                    {formatMoney(
                      proResult.valuation.fair_resale_value,
                      proResult.valuation.currency
                    )}
                  </div>
                  <div className="mt-1 text-[12px] text-[#6B7280] font-mono">
                    {proResult.passport.assessment_id}
                  </div>
                </div>
              </div>

              {/* Telemetry Sparklines */}
              {proResult.pro_telemetry && (
                <div className="bg-white rounded-xl border border-[#E5E7EB] p-4 shadow-[0_1px_2px_rgba(0,0,0,0.03)]">
                  <h2 className="text-[14px] font-semibold text-[#111827]">
                    Cycle telemetry trace
                  </h2>
                  <p className="text-[12px] text-[#6B7280] mb-3">
                    Discharge duration (min) and peak cell temperature (°C) across{" "}
                    {proResult.pro_telemetry.row_count} cycles
                  </p>
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                    <MiniLineChart
                      title="Discharge duration (min)"
                      values={proResult.pro_telemetry.discharge_duration_min}
                      color="#0F766E"
                    />
                    <MiniLineChart
                      title="Peak temperature (°C)"
                      values={proResult.pro_telemetry.temp_peak_c}
                      color="#B91C1C"
                    />
                  </div>
                </div>
              )}

              {/* TreeSHAP */}
              <div className="bg-white rounded-xl border border-[#E5E7EB] p-4 shadow-[0_1px_2px_rgba(0,0,0,0.03)]">
                <h2 className="text-[14px] font-semibold text-[#111827]">
                  Why {proResult.soh_estimate.toFixed(1)}%? (TreeSHAP cell attribution)
                </h2>
                <div className="mt-3 divide-y divide-[#F3F4F6]">
                  {proResult.shap_attributions.slice(0, 5).map((item) => {
                    const pos = item.shap_value >= 0;
                    return (
                      <div key={item.feature} className="py-2.5 flex items-start gap-3">
                        <span
                          className={`font-mono text-[12.5px] font-semibold tabular-nums w-14 shrink-0 ${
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
                          <div className="text-[12px] text-[#6B7280]">
                            {item.explanation}
                          </div>
                        </div>
                      </div>
                    );
                  })}
                </div>
              </div>
            </div>
          ) : (
            /* 8-Column Schema Reference */
            <div
              id="pro-schema-guide"
              className="bg-white rounded-xl border border-[#E5E7EB] p-4 shadow-[0_1px_2px_rgba(0,0,0,0.03)]"
            >
              <h2 className="text-[14px] font-semibold text-[#111827]">
                Required 8-column CSV schema
              </h2>
              <p className="text-[12px] text-[#6B7280] mb-3">
                Strict UTF-8, {catalog.pro_csv_schema.min_rows}–
                {catalog.pro_csv_schema.max_rows.toLocaleString()} rows, max 2 MB, with
                CSV formula-injection protection.
              </p>

              <div className="overflow-x-auto">
                <table className="w-full text-left border-collapse text-[12px]">
                  <thead>
                    <tr className="border-b border-[#E5E7EB] text-[#6B7280]">
                      <th className="py-2 pr-3 font-medium">Column</th>
                      <th className="py-2 pr-3 font-medium">Unit</th>
                      <th className="py-2 pr-3 font-medium">Bounds</th>
                      <th className="py-2 font-medium">Description</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[#F3F4F6]">
                    {catalog.pro_csv_schema.required_columns.map((col) => (
                      <tr key={col.name}>
                        <td className="py-2 pr-3 font-mono font-semibold text-[#0F766E]">
                          {col.name}
                        </td>
                        <td className="py-2 pr-3 text-[#6B7280]">{col.unit}</td>
                        <td className="py-2 pr-3 font-mono tabular-nums text-[#111827]">
                          {col.bounds}
                        </td>
                        <td className="py-2 text-[#4B5563]">{col.description}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}
        </div>

        {/* Right Sidebar: Upload & Vehicle Context */}
        <aside className="w-full lg:w-[320px] shrink-0">
          <form
            onSubmit={handleRunPro}
            className="bg-white rounded-xl border border-[#E5E7EB] p-4 space-y-3.5 shadow-[0_1px_2px_rgba(0,0,0,0.03)]"
          >
            <h2 className="text-[14px] font-semibold text-[#111827]">
              1 · Telemetry CSV
            </h2>

            <input
              ref={fileInputRef}
              type="file"
              accept=".csv,text/csv"
              className="hidden"
              onChange={(e) => {
                const f = e.target.files?.[0] ?? null;
                setSelectedFile(f);
                setError(null);
              }}
            />

            <div className="border border-dashed border-[#D1D5DB] rounded-lg p-4 text-center bg-[#FAFAFA]">
              <FileSpreadsheet className="w-5 h-5 text-[#6B7280] mx-auto mb-2" />
              <p className="text-[12px] text-[#4B5563] mb-2.5 truncate">
                {selectedFile ? selectedFile.name : "Choose a .csv telemetry file"}
              </p>
              <button
                type="button"
                onClick={() => fileInputRef.current?.click()}
                className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-[#D1D5DB] bg-white hover:bg-[#F9FAFB] text-[12.5px] font-medium text-[#111827] cursor-pointer"
              >
                <Upload className="w-3.5 h-3.5" />
                Select CSV
              </button>
            </div>

            {error && (
              <div
                id="pro-upload-error"
                className="text-[12px] text-[#991B1B] bg-[#FEF2F2] border border-[#FECACA] rounded-lg p-2.5"
              >
                {error}
              </div>
            )}

            <h2 className="text-[14px] font-semibold text-[#111827] pt-1">
              2 · Pack context
            </h2>

            <div>
              <label className="block text-[12px] font-medium text-[#4B5563] mb-1">
                EV model
              </label>
              <select
                value={evModelId}
                onChange={(e) => setEvModelId(e.target.value)}
                className="w-full h-9 px-2.5 text-[13px] border border-[#D1D5DB] rounded-lg"
              >
                {catalog.models.map((m) => (
                  <option key={m.id} value={m.id}>
                    {m.model_name} ({m.market})
                  </option>
                ))}
              </select>
            </div>

            <div className="grid grid-cols-2 gap-2.5">
              <div>
                <label className="block text-[12px] font-medium text-[#4B5563] mb-1">
                  Climate
                </label>
                <select
                  value={climateId}
                  onChange={(e) => setClimateId(e.target.value)}
                  className="w-full h-9 px-2 text-[12.5px] border border-[#D1D5DB] rounded-lg"
                >
                  {catalog.climates.map((c) => (
                    <option key={c.id} value={c.id}>
                      {c.label}
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <label className="block text-[12px] font-medium text-[#4B5563] mb-1">
                  Driving mix
                </label>
                <select
                  value={drivingId}
                  onChange={(e) => setDrivingId(e.target.value)}
                  className="w-full h-9 px-2 text-[12.5px] border border-[#D1D5DB] rounded-lg"
                >
                  {catalog.driving_mixes.map((d) => (
                    <option key={d.id} value={d.id}>
                      {d.label}
                    </option>
                  ))}
                </select>
              </div>
            </div>

            <div className="grid grid-cols-3 gap-2">
              <div>
                <label className="block text-[11px] font-medium text-[#4B5563] mb-1">
                  Age (y)
                </label>
                <input
                  type="number"
                  step="0.1"
                  value={ageYears}
                  onChange={(e) => setAgeYears(e.target.value)}
                  className="w-full h-9 px-2 text-[12.5px] border border-[#D1D5DB] rounded-lg"
                />
              </div>
              <div>
                <label className="block text-[11px] font-medium text-[#4B5563] mb-1">
                  Odo (km)
                </label>
                <input
                  type="number"
                  value={odometerKm}
                  onChange={(e) => setOdometerKm(e.target.value)}
                  className="w-full h-9 px-2 text-[12.5px] border border-[#D1D5DB] rounded-lg"
                />
              </div>
              <div>
                <label className="block text-[11px] font-medium text-[#4B5563] mb-1">
                  DC %
                </label>
                <input
                  type="number"
                  min="0"
                  max="100"
                  value={fastChargePct}
                  onChange={(e) => setFastChargePct(e.target.value)}
                  className="w-full h-9 px-2 text-[12.5px] border border-[#D1D5DB] rounded-lg"
                />
              </div>
            </div>

            <div>
              <label className="block text-[12px] font-medium text-[#4B5563] mb-1">
                Asking price (optional)
              </label>
              <input
                type="number"
                placeholder="Optional"
                value={askingPrice}
                onChange={(e) => setAskingPrice(e.target.value)}
                className="w-full h-9 px-2.5 text-[13px] border border-[#D1D5DB] rounded-lg"
              />
            </div>

            <button
              type="submit"
              disabled={loading}
              className="w-full py-2.5 px-4 rounded-xl bg-[#0F766E] hover:bg-[#115E59] text-white text-[13.5px] font-semibold cursor-pointer disabled:opacity-60"
            >
              {loading ? "Analyzing CSV..." : "Run Pro Lab diagnostic"}
            </button>
          </form>
        </aside>
      </div>
    </div>
  );
};

const MiniLineChart: React.FC<{ title: string; values: number[]; color: string }> = ({
  title,
  values,
  color,
}) => {
  if (values.length === 0) return null;
  const min = Math.min(...values);
  const max = Math.max(...values);
  const span = Math.max(0.01, max - min);
  const w = 320;
  const h = 90;
  const path = values
    .map((v, i) => {
      const x = (i / Math.max(1, values.length - 1)) * (w - 16) + 8;
      const y = h - 10 - ((v - min) / span) * (h - 20);
      return `${i === 0 ? "M" : "L"}${x.toFixed(1)},${y.toFixed(1)}`;
    })
    .join(" ");

  return (
    <div className="rounded-lg border border-[#F3F4F6] bg-[#FAFAFA] p-3">
      <div className="flex items-center justify-between text-[12px] mb-1">
        <span className="font-medium text-[#374151]">{title}</span>
        <span className="font-mono text-[#6B7280] tabular-nums">
          {min.toFixed(1)}–{max.toFixed(1)}
        </span>
      </div>
      <svg viewBox={`0 0 ${w} ${h}`} className="w-full h-20">
        <path d={path} fill="none" stroke={color} strokeWidth={2} />
      </svg>
    </div>
  );
};
