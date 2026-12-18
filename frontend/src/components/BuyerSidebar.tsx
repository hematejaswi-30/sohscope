import React, { useRef } from "react";
import { Upload, Plus, X, FileCheck2, Copy, Check } from "lucide-react";
import type {
  AttachedEvidence,
  BuyerTabId,
  CatalogResponse,
  CityClimateId,
  DrivingMixId,
  EvaluateResponse,
} from "../types/api";
import { formatMoney, getFairPriceBand } from "../utils/format";

export interface BuyerFormState {
  ev_model_id: string;
  city_climate: CityClimateId;
  driving_mix: DrivingMixId;
  age_years: number;
  odometer_km: number;
  fast_charging_pct: number;
  seller_asking_price: string;
}

interface BuyerSidebarProps {
  activeTab: BuyerTabId;
  catalog: CatalogResponse;
  form: BuyerFormState;
  onFormChange: (patch: Partial<BuyerFormState>) => void;
  evidenceList: AttachedEvidence[];
  localOcrOnly: boolean;
  onLocalOcrOnlyChange: (val: boolean) => void;
  onUploadEvidenceFile: (file: File) => void;
  onOpenManualModal: () => void;
  onRemoveEvidence: (id: string) => void;
  isUploadingEvidence: boolean;
  evidenceError: string | null;
  onRunDiagnostic: () => void;
  isRunning: boolean;
  result: EvaluateResponse | null;
  onJumpToTab: (tab: BuyerTabId) => void;
  sellerQuestions: string[];
  onCopySellerQuestions: () => void;
  copiedQuestions: boolean;
}

export const BuyerSidebar: React.FC<BuyerSidebarProps> = ({
  activeTab,
  catalog,
  form,
  onFormChange,
  evidenceList,
  localOcrOnly,
  onLocalOcrOnlyChange,
  onUploadEvidenceFile,
  onOpenManualModal,
  onRemoveEvidence,
  isUploadingEvidence,
  evidenceError,
  onRunDiagnostic,
  isRunning,
  result,
  onJumpToTab,
  sellerQuestions,
  onCopySellerQuestions,
  copiedQuestions,
}) => {
  const fileInputRef = useRef<HTMLInputElement | null>(null);
  const selectedModel = catalog.models.find((m) => m.id === form.ev_model_id);
  const selectedClimate = catalog.climates.find((c) => c.id === form.city_climate);

  const triggerFileUpload = () => {
    fileInputRef.current?.click();
  };

  const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (file) {
      onUploadEvidenceFile(file);
      e.target.value = "";
    }
  };

  return (
    <aside className="no-print w-full lg:w-[320px] shrink-0 space-y-4">
      {/* Hidden shared file input for evidence upload buttons across tabs */}
      <input
        ref={fileInputRef}
        type="file"
        accept="image/png,image/jpeg,image/webp"
        className="hidden"
        onChange={handleFileChange}
      />

      {activeTab === "overview" && (
        <>
          {/* 1. Vehicle details */}
          <div className="bg-white rounded-xl border border-[#E5E7EB] p-4 shadow-[0_1px_2px_rgba(0,0,0,0.03)]">
            <div className="flex items-center justify-between mb-3.5">
              <h2 className="text-[14px] font-semibold text-[#111827]">
                1 · Vehicle details
              </h2>
              {catalog.presets.length > 0 && (
                <select
                  aria-label="Load demo preset"
                  value=""
                  onChange={(e) => {
                    const preset = catalog.presets.find((p) => p.id === e.target.value);
                    if (preset) {
                      onFormChange({
                        ev_model_id: preset.ev_model_id,
                        city_climate: preset.city_climate,
                        driving_mix: preset.driving_mix,
                        age_years: preset.age_years,
                        odometer_km: preset.odometer_km,
                        fast_charging_pct: preset.fast_charging_pct,
                        seller_asking_price: String(preset.seller_asking_price),
                      });
                    }
                  }}
                  className="text-[11px] font-medium text-[#0F766E] bg-[#ECFDF5] border border-[#A7F3D0] rounded-md px-2 py-0.5 cursor-pointer outline-none"
                >
                  <option value="" disabled>
                    Presets
                  </option>
                  {catalog.presets.map((p) => (
                    <option key={p.id} value={p.id}>
                      {p.label}
                    </option>
                  ))}
                </select>
              )}
            </div>

            <div className="space-y-3">
              <div>
                <label
                  htmlFor="buyer-ev-model"
                  className="block text-[12px] font-medium text-[#4B5563] mb-1"
                >
                  EV model
                </label>
                <select
                  id="buyer-ev-model"
                  value={form.ev_model_id}
                  onChange={(e) => {
                    const nextModel = catalog.models.find((m) => m.id === e.target.value);
                    onFormChange({
                      ev_model_id: e.target.value,
                      seller_asking_price: nextModel
                        ? String(Math.round(nextModel.baseline_used_price))
                        : form.seller_asking_price,
                    });
                  }}
                  className="w-full h-9 px-2.5 text-[13px] bg-white border border-[#D1D5DB] rounded-lg text-[#111827] focus:outline-none focus:border-[#0F766E] focus:ring-2 focus:ring-[#0F766E]/15"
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
                  <label
                    htmlFor="buyer-climate"
                    className="block text-[12px] font-medium text-[#4B5563] mb-1"
                  >
                    Climate
                  </label>
                  <select
                    id="buyer-climate"
                    value={form.city_climate}
                    onChange={(e) =>
                      onFormChange({ city_climate: e.target.value as CityClimateId })
                    }
                    className="w-full h-9 px-2 text-[12.5px] bg-white border border-[#D1D5DB] rounded-lg text-[#111827] focus:outline-none focus:border-[#0F766E]"
                  >
                    {catalog.climates.map((c) => (
                      <option key={c.id} value={c.id}>
                        {c.label}
                      </option>
                    ))}
                  </select>
                </div>

                <div>
                  <label
                    htmlFor="buyer-driving-mix"
                    className="block text-[12px] font-medium text-[#4B5563] mb-1"
                  >
                    Driving mix
                  </label>
                  <select
                    id="buyer-driving-mix"
                    value={form.driving_mix}
                    onChange={(e) =>
                      onFormChange({ driving_mix: e.target.value as DrivingMixId })
                    }
                    className="w-full h-9 px-2 text-[12.5px] bg-white border border-[#D1D5DB] rounded-lg text-[#111827] focus:outline-none focus:border-[#0F766E]"
                  >
                    {catalog.driving_mixes.map((d) => (
                      <option key={d.id} value={d.id}>
                        {d.label}
                      </option>
                    ))}
                  </select>
                </div>
              </div>

              <div className="grid grid-cols-2 gap-2.5">
                <div>
                  <label
                    htmlFor="buyer-age-years"
                    className="block text-[12px] font-medium text-[#4B5563] mb-1"
                  >
                    Age (years)
                  </label>
                  <input
                    id="buyer-age-years"
                    type="number"
                    min={0.1}
                    max={15}
                    step={0.1}
                    value={form.age_years}
                    onChange={(e) =>
                      onFormChange({ age_years: parseFloat(e.target.value) || 0.1 })
                    }
                    className="w-full h-9 px-2.5 text-[13px] tabular-nums bg-white border border-[#D1D5DB] rounded-lg text-[#111827] focus:outline-none focus:border-[#0F766E]"
                  />
                </div>

                <div>
                  <label
                    htmlFor="buyer-odometer"
                    className="block text-[12px] font-medium text-[#4B5563] mb-1"
                  >
                    Odometer (km)
                  </label>
                  <input
                    id="buyer-odometer"
                    type="number"
                    min={100}
                    max={500000}
                    step={500}
                    value={form.odometer_km}
                    onChange={(e) =>
                      onFormChange({ odometer_km: parseFloat(e.target.value) || 100 })
                    }
                    className="w-full h-9 px-2.5 text-[13px] tabular-nums bg-white border border-[#D1D5DB] rounded-lg text-[#111827] focus:outline-none focus:border-[#0F766E]"
                  />
                </div>
              </div>

              <div>
                <div className="flex items-center justify-between mb-1">
                  <label
                    htmlFor="buyer-fast-charge"
                    className="text-[12px] font-medium text-[#4B5563]"
                  >
                    DC fast-charging share
                  </label>
                  <span className="text-[12px] font-semibold tabular-nums text-[#0F766E]">
                    {Math.round(form.fast_charging_pct)}%
                  </span>
                </div>
                <input
                  id="buyer-fast-charge"
                  type="range"
                  min={0}
                  max={100}
                  step={1}
                  value={form.fast_charging_pct}
                  onChange={(e) =>
                    onFormChange({ fast_charging_pct: parseFloat(e.target.value) })
                  }
                  className="w-full soh-slider"
                />
              </div>

              <div>
                <label
                  htmlFor="buyer-asking-price"
                  className="block text-[12px] font-medium text-[#4B5563] mb-1"
                >
                  Seller asking price ({selectedModel?.currency_symbol ?? "₹"})
                </label>
                <input
                  id="buyer-asking-price"
                  type="number"
                  min={1}
                  step={1000}
                  placeholder="Optional"
                  value={form.seller_asking_price}
                  onChange={(e) => onFormChange({ seller_asking_price: e.target.value })}
                  className="w-full h-9 px-2.5 text-[13px] tabular-nums bg-white border border-[#D1D5DB] rounded-lg text-[#111827] focus:outline-none focus:border-[#0F766E]"
                />
              </div>
            </div>
          </div>

          {/* 2. Evidence optional */}
          <div className="bg-white rounded-xl border border-[#E5E7EB] p-4 shadow-[0_1px_2px_rgba(0,0,0,0.03)]">
            <div className="flex items-baseline gap-1.5 mb-1">
              <h2 className="text-[14px] font-semibold text-[#111827]">
                2 · Evidence
              </h2>
              <span className="text-[12px] text-[#6B7280]">optional</span>
            </div>
            <p className="text-[12px] text-[#6B7280] leading-relaxed mb-3">
              A dashboard photo or charging screenshot narrows the band and checks the
              seller's claims. Kept in memory only.
            </p>

            <div className="border border-dashed border-[#D1D5DB] rounded-lg p-4 text-center bg-[#FAFAFA]">
              <Upload className="w-5 h-5 text-[#6B7280] mx-auto mb-2.5" strokeWidth={1.6} />
              <div className="flex items-center justify-center gap-2">
                <button
                  type="button"
                  onClick={triggerFileUpload}
                  disabled={isUploadingEvidence}
                  className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-[#0F766E] hover:bg-[#115E59] text-white text-[12.5px] font-medium transition-colors cursor-pointer disabled:opacity-60"
                >
                  {isUploadingEvidence ? "Extracting..." : "Upload image"}
                </button>
                <button
                  type="button"
                  onClick={onOpenManualModal}
                  className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg bg-white border border-[#D1D5DB] hover:bg-[#F9FAFB] text-[#111827] text-[12.5px] font-medium transition-colors cursor-pointer"
                >
                  <Plus className="w-3.5 h-3.5" />
                  Manual
                </button>
              </div>
            </div>

            <label className="mt-3 flex items-center gap-2 text-[12px] text-[#4B5563] cursor-pointer select-none">
              <input
                type="checkbox"
                checked={localOcrOnly}
                onChange={(e) => onLocalOcrOnlyChange(e.target.checked)}
                className="rounded border-[#D1D5DB] text-[#0F766E] focus:ring-[#0F766E]"
              />
              Local OCR only
            </label>

            {evidenceError && (
              <p className="mt-2 text-[11.5px] text-[#DC2626] bg-[#FEF2F2] border border-[#FECACA] rounded-md px-2.5 py-1.5">
                {evidenceError}
              </p>
            )}

            <div className="mt-3">
              {evidenceList.length === 0 ? (
                <span className="inline-flex items-center px-2.5 py-1 rounded-md bg-[#ECFDF5] text-[#065F46] text-[11.5px] font-medium">
                  No evidence attached
                </span>
              ) : (
                <div className="space-y-1.5">
                  {evidenceList.map((item) => (
                    <div
                      key={item.id}
                      className="flex items-center justify-between gap-2 px-2.5 py-1.5 rounded-lg bg-[#ECFDF5] border border-[#A7F3D0] text-[12px] text-[#065F46]"
                    >
                      <span className="inline-flex items-center gap-1.5 truncate font-medium">
                        <FileCheck2 className="w-3.5 h-3.5 shrink-0" />
                        <span className="truncate">{item.label}</span>
                      </span>
                      <button
                        type="button"
                        onClick={() => onRemoveEvidence(item.id)}
                        aria-label={`Remove ${item.label}`}
                        className="text-[#065F46] hover:text-[#991B1B] cursor-pointer"
                      >
                        <X className="w-3.5 h-3.5" />
                      </button>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>

          <button
            type="button"
            onClick={onRunDiagnostic}
            disabled={isRunning}
            className="w-full py-2.5 px-4 rounded-xl bg-[#0F766E] hover:bg-[#115E59] text-white text-[13.5px] font-semibold shadow-xs transition-colors cursor-pointer disabled:opacity-60"
          >
            {isRunning ? "Running diagnostic..." : "Run forensic diagnostic"}
          </button>
        </>
      )}

      {activeTab === "range" && result && (
        <>
          <div className="bg-white rounded-xl border border-[#E5E7EB] p-4 shadow-[0_1px_2px_rgba(0,0,0,0.03)]">
            <h3 className="text-[14px] font-semibold text-[#111827] mb-3">
              Vehicle used
            </h3>
            <dl className="divide-y divide-[#F3F4F6] text-[12.5px]">
              <div className="py-2 flex justify-between gap-2">
                <dt className="text-[#6B7280]">Model</dt>
                <dd className="font-medium text-[#111827]">
                  {result.passport.vehicle_profile.model_name}
                </dd>
              </div>
              <div className="py-2 flex justify-between gap-2">
                <dt className="text-[#6B7280]">Battery</dt>
                <dd className="font-medium tabular-nums text-[#111827]">
                  {result.passport.vehicle_profile.battery_capacity_kwh} kWh
                </dd>
              </div>
              <div className="py-2 flex justify-between gap-2">
                <dt className="text-[#6B7280]">Health</dt>
                <dd className="font-medium tabular-nums text-[#111827]">
                  {result.soh_estimate.toFixed(1)}%
                </dd>
              </div>
              <div className="py-2 flex justify-between gap-2">
                <dt className="text-[#6B7280]">Age / odometer</dt>
                <dd className="font-medium tabular-nums text-[#111827]">
                  {form.age_years} y · {form.odometer_km.toLocaleString()} km
                </dd>
              </div>
              <div className="py-2 flex justify-between gap-2">
                <dt className="text-[#6B7280]">Climate</dt>
                <dd className="font-medium text-[#111827]">
                  {selectedClimate?.label ?? form.city_climate}
                </dd>
              </div>
            </dl>
            <button
              type="button"
              onClick={() => onJumpToTab("overview")}
              className="mt-3 w-full py-2 px-3 rounded-lg border border-[#D1D5DB] bg-white hover:bg-[#F9FAFB] text-[12.5px] font-medium text-[#111827] transition-colors cursor-pointer"
            >
              Edit vehicle details
            </button>
          </div>

          <div className="bg-white rounded-xl border border-[#E5E7EB] p-4 shadow-[0_1px_2px_rgba(0,0,0,0.03)]">
            <h3 className="text-[14px] font-semibold text-[#111827] mb-1.5">
              Improve accuracy
            </h3>
            <p className="text-[12px] text-[#6B7280] leading-relaxed mb-3">
              A dashboard photo shows the range the car displays at a known charge level,
              which checks these estimates against the real car.
            </p>
            <button
              type="button"
              onClick={triggerFileUpload}
              disabled={isUploadingEvidence}
              className="w-full py-2 px-3 rounded-lg bg-[#0F766E] hover:bg-[#115E59] text-white text-[12.5px] font-medium transition-colors cursor-pointer disabled:opacity-60"
            >
              {isUploadingEvidence ? "Extracting..." : "Upload dashboard photo"}
            </button>
          </div>
        </>
      )}

      {activeTab === "valuation" && result && (
        <>
          <div className="bg-white rounded-xl border border-[#E5E7EB] p-4 shadow-[0_1px_2px_rgba(0,0,0,0.03)]">
            <h3 className="text-[14px] font-semibold text-[#111827] mb-3">
              Your offer
            </h3>
            {(() => {
              const band = getFairPriceBand(result);
              return (
                <>
                  <dl className="divide-y divide-[#F3F4F6] text-[13px]">
                    <div className="py-2 flex justify-between">
                      <dt className="text-[#6B7280]">Open at</dt>
                      <dd className="font-semibold tabular-nums text-[#0F766E]">
                        {formatMoney(band.fair, result.valuation.currency)}
                      </dd>
                    </div>
                    <div className="py-2 flex justify-between">
                      <dt className="text-[#6B7280]">Do not pay above</dt>
                      <dd className="font-semibold tabular-nums text-[#111827]">
                        {formatMoney(band.high, result.valuation.currency)}
                      </dd>
                    </div>
                  </dl>
                  <p className="mt-2 text-[11.5px] text-[#6B7280]">
                    The ceiling is the top of the fair range.
                  </p>
                </>
              );
            })()}
          </div>

          <div className="bg-white rounded-xl border border-[#E5E7EB] p-4 shadow-[0_1px_2px_rgba(0,0,0,0.03)]">
            <h3 className="text-[14px] font-semibold text-[#111827] mb-1.5">
              Narrow the range
            </h3>
            <p className="text-[12px] text-[#6B7280] leading-relaxed mb-3">
              A charging session screenshot tightens the battery health interval, which
              tightens the fair price range too.
            </p>
            <button
              type="button"
              onClick={triggerFileUpload}
              disabled={isUploadingEvidence}
              className="w-full py-2 px-3 rounded-lg bg-[#0F766E] hover:bg-[#115E59] text-white text-[12.5px] font-medium transition-colors cursor-pointer disabled:opacity-60"
            >
              {isUploadingEvidence ? "Extracting..." : "Upload charging screenshot"}
            </button>
          </div>
        </>
      )}

      {activeTab === "red_flags" && result && (
        <>
          <div className="bg-white rounded-xl border border-[#E5E7EB] p-4 shadow-[0_1px_2px_rgba(0,0,0,0.03)]">
            <h3 className="text-[14px] font-semibold text-[#111827] mb-0.5">
              Ask the seller
            </h3>
            <p className="text-[12px] text-[#6B7280] mb-3">
              Questions from the flags above
            </p>
            <ol className="divide-y divide-[#F3F4F6] text-[12.5px] text-[#374151]">
              {sellerQuestions.map((q, idx) => (
                <li key={idx} className="py-2.5 flex gap-2.5 leading-relaxed">
                  <span className="font-semibold text-[#6B7280] tabular-nums shrink-0">
                    {idx + 1}
                  </span>
                  <span>{q}</span>
                </li>
              ))}
            </ol>
            <button
              type="button"
              onClick={onCopySellerQuestions}
              className="mt-3 w-full inline-flex items-center justify-center gap-1.5 py-2 px-3 rounded-lg border border-[#D1D5DB] bg-white hover:bg-[#F9FAFB] text-[12.5px] font-medium text-[#111827] transition-colors cursor-pointer"
            >
              {copiedQuestions ? (
                <>
                  <Check className="w-3.5 h-3.5 text-[#0F766E]" />
                  Copied questions
                </>
              ) : (
                <>
                  <Copy className="w-3.5 h-3.5" />
                  Copy questions
                </>
              )}
            </button>
          </div>

          <div className="bg-white rounded-xl border border-[#E5E7EB] p-4 shadow-[0_1px_2px_rgba(0,0,0,0.03)]">
            <h3 className="text-[14px] font-semibold text-[#111827] mb-1.5">
              Resolve open checks
            </h3>
            <p className="text-[12px] text-[#6B7280] leading-relaxed mb-3">
              A dashboard photo and a charging screenshot settle open checks and tighten
              the risk level.
            </p>
            <button
              type="button"
              onClick={triggerFileUpload}
              disabled={isUploadingEvidence}
              className="w-full py-2 px-3 rounded-lg bg-[#0F766E] hover:bg-[#115E59] text-white text-[12.5px] font-medium transition-colors cursor-pointer disabled:opacity-60"
            >
              {isUploadingEvidence ? "Extracting..." : "Upload evidence"}
            </button>
          </div>
        </>
      )}

      {activeTab === "passport" && (
        <>
          <div className="bg-white rounded-xl border border-[#E5E7EB] p-4 shadow-[0_1px_2px_rgba(0,0,0,0.03)]">
            <h3 className="text-[14px] font-semibold text-[#111827] mb-3">
              How it works
            </h3>
            <ol className="space-y-3 text-[12.5px] text-[#374151]">
              <li className="flex gap-2.5">
                <span className="w-5 h-5 rounded-md bg-[#ECFDF5] text-[#0F766E] font-semibold text-[11px] flex items-center justify-center shrink-0">
                  1
                </span>
                <span>Run an assessment. The passport fills itself from the results.</span>
              </li>
              <li className="flex gap-2.5">
                <span className="w-5 h-5 rounded-md bg-[#ECFDF5] text-[#0F766E] font-semibold text-[11px] flex items-center justify-center shrink-0">
                  2
                </span>
                <span>
                  A unique ID is made from the date and the inputs, so the same inputs give
                  the same ID.
                </span>
              </li>
              <li className="flex gap-2.5">
                <span className="w-5 h-5 rounded-md bg-[#ECFDF5] text-[#0F766E] font-semibold text-[11px] flex items-center justify-center shrink-0">
                  3
                </span>
                <span>
                  Print it or save it as a PDF. The page has print styles, so it fits one
                  sheet.
                </span>
              </li>
            </ol>
          </div>

          <div className="bg-white rounded-xl border border-[#E5E7EB] p-4 shadow-[0_1px_2px_rgba(0,0,0,0.03)]">
            <h3 className="text-[14px] font-semibold text-[#111827] mb-2.5">
              Who uses it
            </h3>
            <div className="divide-y divide-[#F3F4F6] text-[12.5px]">
              <div className="py-2">
                <div className="font-semibold text-[#111827]">Buyer</div>
                <div className="text-[#6B7280]">Takes it to negotiate.</div>
              </div>
              <div className="py-2">
                <div className="font-semibold text-[#111827]">Honest seller</div>
                <div className="text-[#6B7280]">Uses it to justify the price.</div>
              </div>
              <div className="py-2">
                <div className="font-semibold text-[#111827]">Lender or insurer</div>
                <div className="text-[#6B7280]">Sees the basis for a value.</div>
              </div>
            </div>
          </div>

          <div className="bg-white rounded-xl border border-[#E5E7EB] p-4 shadow-[0_1px_2px_rgba(0,0,0,0.03)]">
            <h3 className="text-[14px] font-semibold text-[#111827] mb-1.5">
              Better with evidence
            </h3>
            <p className="text-[12px] text-[#6B7280] leading-relaxed mb-3">
              Adding a charging screenshot or dashboard photo changes the evidence label
              and narrows the interval on the passport.
            </p>
            <button
              type="button"
              onClick={triggerFileUpload}
              disabled={isUploadingEvidence}
              className="w-full py-2 px-3 rounded-lg border border-[#D1D5DB] bg-white hover:bg-[#F9FAFB] text-[12.5px] font-medium text-[#111827] transition-colors cursor-pointer"
            >
              Add evidence
            </button>
          </div>
        </>
      )}

      {activeTab === "validation" && (
        <>
          <div className="bg-white rounded-xl border border-[#E5E7EB] p-4 shadow-[0_1px_2px_rgba(0,0,0,0.03)]">
            <h3 className="text-[14px] font-semibold text-[#111827] mb-3">
              How it works
            </h3>
            <ol className="space-y-3 text-[12.5px] text-[#374151]">
              <li className="flex gap-2.5">
                <span className="w-5 h-5 rounded-md bg-[#ECFDF5] text-[#0F766E] font-semibold text-[11px] flex items-center justify-center shrink-0">
                  1
                </span>
                <span>Add cases with a known true answer.</span>
              </li>
              <li className="flex gap-2.5">
                <span className="w-5 h-5 rounded-md bg-[#ECFDF5] text-[#0F766E] font-semibold text-[11px] flex items-center justify-center shrink-0">
                  2
                </span>
                <span>Run each case through the same pipeline a buyer uses.</span>
              </li>
              <li className="flex gap-2.5">
                <span className="w-5 h-5 rounded-md bg-[#ECFDF5] text-[#0F766E] font-semibold text-[11px] flex items-center justify-center shrink-0">
                  3
                </span>
                <span>Compare the tool's answer with the truth.</span>
              </li>
              <li className="flex gap-2.5">
                <span className="w-5 h-5 rounded-md bg-[#ECFDF5] text-[#0F766E] font-semibold text-[11px] flex items-center justify-center shrink-0">
                  4
                </span>
                <span>Update the four headline numbers and export them.</span>
              </li>
            </ol>
          </div>

          <div className="bg-white rounded-xl border border-[#E5E7EB] p-4 shadow-[0_1px_2px_rgba(0,0,0,0.03)]">
            <h3 className="text-[14px] font-semibold text-[#111827] mb-2">
              Pitch line
            </h3>
            <p className="text-[12.5px] text-[#374151] leading-relaxed">
              "We don't claim to detect lies. We catch contradictions, show our reasoning,
              and report our error rates."
            </p>
          </div>
        </>
      )}
    </aside>
  );
};
