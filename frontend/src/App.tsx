import React, { useCallback, useEffect, useMemo, useState } from "react";
import {
  evaluateBuyer,
  extractEvidence,
  fetchCatalog,
  fetchHealth,
} from "./api/client";
import { BuyerSidebar, type BuyerFormState } from "./components/BuyerSidebar";
import { EvidenceModal } from "./components/EvidenceModal";
import { Header } from "./components/Header";
import { ProLabView } from "./components/ProLabView";
import { OverviewTab } from "./components/tabs/OverviewTab";
import { PassportTab } from "./components/tabs/PassportTab";
import { RangeAuditTab } from "./components/tabs/RangeAuditTab";
import { RedFlagsTab } from "./components/tabs/RedFlagsTab";
import { ValidationTab } from "./components/tabs/ValidationTab";
import { ValuationTab } from "./components/tabs/ValuationTab";
import type {
  AppMode,
  AttachedEvidence,
  BuyerTabId,
  CatalogResponse,
  EvaluateResponse,
  EvidenceItemInput,
} from "./types/api";
import { formatMoney } from "./utils/format";

const DEFAULT_FORM: BuyerFormState = {
  ev_model_id: "tata_nexon_ev_lr",
  city_climate: "hot_humid",
  driving_mix: "highway_heavy",
  age_years: 3,
  odometer_km: 58000,
  fast_charging_pct: 65,
  seller_asking_price: "1228000",
};

export const App: React.FC = () => {
  const [mode, setMode] = useState<AppMode>("buyer");
  const [activeTab, setActiveTab] = useState<BuyerTabId>("overview");
  const [engineReady, setEngineReady] = useState(false);
  const [engineError, setEngineError] = useState<string | null>(null);
  const [catalog, setCatalog] = useState<CatalogResponse | null>(null);

  const [form, setForm] = useState<BuyerFormState>(DEFAULT_FORM);
  const [simulatedFastChargingPct, setSimulatedFastChargingPct] = useState<number | null>(
    null
  );
  const [evidenceList, setEvidenceList] = useState<AttachedEvidence[]>([]);
  const [localOcrOnly, setLocalOcrOnly] = useState(false);
  const [isUploadingEvidence, setIsUploadingEvidence] = useState(false);
  const [evidenceError, setEvidenceError] = useState<string | null>(null);
  const [manualModalOpen, setManualModalOpen] = useState(false);

  const [result, setResult] = useState<EvaluateResponse | null>(null);
  const [isRunning, setIsRunning] = useState(false);
  const [evalError, setEvalError] = useState<string | null>(null);
  const [copiedQuestions, setCopiedQuestions] = useState(false);

  const runDiagnostic = useCallback(
    async (
      nextForm: BuyerFormState = form,
      nextEvidence: AttachedEvidence[] = evidenceList,
      nextSimPct: number | null = simulatedFastChargingPct
    ) => {
      setIsRunning(true);
      setEvalError(null);
      try {
        const parsedAsk = parseFloat(nextForm.seller_asking_price);
        const res = await evaluateBuyer({
          ev_model_id: nextForm.ev_model_id,
          age_years: nextForm.age_years,
          odometer_km: nextForm.odometer_km,
          fast_charging_pct: nextForm.fast_charging_pct,
          city_climate: nextForm.city_climate,
          driving_mix: nextForm.driving_mix,
          seller_asking_price:
            !Number.isNaN(parsedAsk) && parsedAsk > 0 ? parsedAsk : null,
          simulated_fast_charging_pct: nextSimPct,
          evidence_items: nextEvidence.map((e) => e.input),
        });
        setResult(res);
      } catch (err) {
        setEvalError(err instanceof Error ? err.message : "Evaluation failed");
      } finally {
        setIsRunning(false);
      }
    },
    [form, evidenceList, simulatedFastChargingPct]
  );

  useEffect(() => {
    let cancelled = false;
    async function init() {
      try {
        const [health, cat] = await Promise.all([fetchHealth(), fetchCatalog()]);
        if (cancelled) return;
        setEngineReady(health.ok && health.model_loaded);
        setCatalog(cat);
        await runDiagnostic(DEFAULT_FORM, [], null);
      } catch (err) {
        if (cancelled) return;
        setEngineError(err instanceof Error ? err.message : "Cannot reach API");
      }
    }
    void init();
    return () => {
      cancelled = true;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const handleFormChange = (patch: Partial<BuyerFormState>) => {
    setForm((prev) => ({ ...prev, ...patch }));
  };

  const handleSimulateFastCharging = (pct: number | null) => {
    setSimulatedFastChargingPct(pct);
    void runDiagnostic(form, evidenceList, pct);
  };

  const handleUploadEvidenceFile = async (file: File) => {
    setIsUploadingEvidence(true);
    setEvidenceError(null);
    try {
      const extracted = await extractEvidence(file, localOcrOnly);
      const label =
        extracted.evidence_type === "charging_session"
          ? `Charging: ${extracted.kwh_added ?? "?"} kWh (${extracted.soc_start ?? "?"}→${extracted.soc_end ?? "?"}%)`
          : extracted.evidence_type === "dashboard_photo"
            ? `Dashboard: ${extracted.displayed_range_km ?? "?"} km @ ${extracted.soc_pct ?? "?"}%`
            : `Image: ${file.name}`;

      const item: AttachedEvidence = {
        id: `ev-${Date.now()}`,
        label,
        source: "upload",
        extraction_method: extracted.extraction_method,
        warnings: extracted.warnings,
        input: {
          evidence_type: extracted.evidence_type,
          kwh_added: extracted.kwh_added,
          soc_start: extracted.soc_start,
          soc_end: extracted.soc_end,
          charger_type: extracted.charger_type,
          energy_measured_at: extracted.energy_measured_at,
          odometer_km: extracted.odometer_km,
          displayed_range_km: extracted.displayed_range_km,
          soc_pct: extracted.soc_pct,
          ambient_temp_c: extracted.ambient_temp_c,
        },
      };
      const next = [...evidenceList, item];
      setEvidenceList(next);
      await runDiagnostic(form, next, simulatedFastChargingPct);
    } catch (err) {
      setEvidenceError(err instanceof Error ? err.message : "OCR extraction failed");
    } finally {
      setIsUploadingEvidence(false);
    }
  };

  const handleAddManualEvidence = (label: string, input: EvidenceItemInput) => {
    const item: AttachedEvidence = {
      id: `ev-${Date.now()}`,
      label,
      source: "manual",
      warnings: [],
      input,
    };
    const next = [...evidenceList, item];
    setEvidenceList(next);
    void runDiagnostic(form, next, simulatedFastChargingPct);
  };

  const handleRemoveEvidence = (id: string) => {
    const next = evidenceList.filter((e) => e.id !== id);
    setEvidenceList(next);
    void runDiagnostic(form, next, simulatedFastChargingPct);
  };

  const climateLabel = useMemo(() => {
    return catalog?.climates.find((c) => c.id === form.city_climate)?.label ?? form.city_climate;
  }, [catalog, form.city_climate]);

  const drivingLabel = useMemo(() => {
    return (
      catalog?.driving_mixes.find((d) => d.id === form.driving_mix)?.label ??
      form.driving_mix
    );
  }, [catalog, form.driving_mix]);

  const sellerQuestions = useMemo(() => {
    if (!result) return [];
    const qs: string[] = [];
    const delta = result.valuation.asking_vs_fair_delta;
    if (delta != null && delta > 0) {
      qs.push(
        `Why is the price ${formatMoney(delta, result.valuation.currency)} above similar cars with this battery health?`
      );
    }
    qs.push("How was the range figure measured, and in what weather?");
    qs.push(
      "Can you share a recent dashboard photo and a charging session screenshot?"
    );
    return qs;
  }, [result]);

  const handleCopySellerQuestions = async () => {
    if (sellerQuestions.length === 0) return;
    await navigator.clipboard.writeText(
      sellerQuestions.map((q, i) => `${i + 1}. ${q}`).join("\n")
    );
    setCopiedQuestions(true);
    setTimeout(() => setCopiedQuestions(false), 2000);
  };

  return (
    <div className="min-h-screen bg-[#F8FAF9] text-[#111827]">
      <Header
        mode={mode}
        onModeChange={setMode}
        activeTab={activeTab}
        onTabChange={setActiveTab}
        engineReady={engineReady}
        engineError={engineError}
      />

      {!catalog ? (
        <div className="max-w-[1280px] mx-auto px-4 sm:px-6 py-12 text-center text-[13.5px] text-[#6B7280]">
          {engineError
            ? `Unable to connect to SoHScope backend: ${engineError}`
            : "Loading SoHScope diagnostic engine..."}
        </div>
      ) : mode === "pro" ? (
        <ProLabView catalog={catalog} />
      ) : (
        <main className="max-w-[1280px] mx-auto px-4 sm:px-6 py-6">
          {evalError && (
            <div className="mb-4 rounded-xl bg-[#FEF2F2] border border-[#FECACA] px-4 py-3 text-[13px] text-[#991B1B]">
              {evalError}
            </div>
          )}

          <div className="flex flex-col lg:flex-row gap-6 items-start">
            {/* Main Column */}
            <div className="flex-1 min-w-0 w-full">
              {activeTab === "validation" ? (
                <ValidationTab />
              ) : !result ? (
                <div className="bg-white rounded-xl border border-[#E5E7EB] p-8 text-center text-[13.5px] text-[#6B7280]">
                  Running forensic diagnostic...
                </div>
              ) : activeTab === "overview" ? (
                <OverviewTab
                  result={result}
                  ageYears={form.age_years}
                  odometerKm={form.odometer_km}
                  climateLabel={climateLabel}
                  fastChargingPct={form.fast_charging_pct}
                  simulatedFastChargingPct={simulatedFastChargingPct}
                  onSimulateFastCharging={handleSimulateFastCharging}
                  onOpenTab={setActiveTab}
                />
              ) : activeTab === "range" ? (
                <RangeAuditTab
                  result={result}
                  climateLabel={climateLabel}
                  drivingLabel={drivingLabel}
                  onOpenTab={setActiveTab}
                />
              ) : activeTab === "valuation" ? (
                <ValuationTab
                  result={result}
                  ageYears={form.age_years}
                  odometerKm={form.odometer_km}
                />
              ) : activeTab === "red_flags" ? (
                <RedFlagsTab
                  result={result}
                  ageYears={form.age_years}
                  odometerKm={form.odometer_km}
                  evidenceList={evidenceList}
                  onCopySellerQuestions={handleCopySellerQuestions}
                  copiedQuestions={copiedQuestions}
                />
              ) : (
                <PassportTab result={result} />
              )}
            </div>

            {/* Sticky Right Sidebar */}
            <BuyerSidebar
              activeTab={activeTab}
              catalog={catalog}
              form={form}
              onFormChange={handleFormChange}
              evidenceList={evidenceList}
              localOcrOnly={localOcrOnly}
              onLocalOcrOnlyChange={setLocalOcrOnly}
              onUploadEvidenceFile={handleUploadEvidenceFile}
              onOpenManualModal={() => setManualModalOpen(true)}
              onRemoveEvidence={handleRemoveEvidence}
              isUploadingEvidence={isUploadingEvidence}
              evidenceError={evidenceError}
              onRunDiagnostic={() => void runDiagnostic()}
              isRunning={isRunning}
              result={result}
              onJumpToTab={setActiveTab}
              sellerQuestions={sellerQuestions}
              onCopySellerQuestions={handleCopySellerQuestions}
              copiedQuestions={copiedQuestions}
            />
          </div>
        </main>
      )}

      <EvidenceModal
        open={manualModalOpen}
        onClose={() => setManualModalOpen(false)}
        onAdd={handleAddManualEvidence}
      />
    </div>
  );
};

export default App;
