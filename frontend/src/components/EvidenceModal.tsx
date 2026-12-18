import React, { useState } from "react";
import { X } from "lucide-react";
import type { EvidenceItemInput } from "../types/api";

interface EvidenceModalProps {
  open: boolean;
  onClose: () => void;
  onAdd: (label: string, item: EvidenceItemInput) => void;
}

export const EvidenceModal: React.FC<EvidenceModalProps> = ({
  open,
  onClose,
  onAdd,
}) => {
  const [kind, setKind] = useState<"charging_session" | "dashboard_photo">(
    "charging_session"
  );
  const [kwhAdded, setKwhAdded] = useState("24.5");
  const [socStart, setSocStart] = useState("20");
  const [socEnd, setSocEnd] = useState("85");
  const [chargerType, setChargerType] = useState<"AC" | "DC">("DC");
  const [measuredAt, setMeasuredAt] = useState<"wall" | "charger" | "battery">("charger");

  const [odometerKm, setOdometerKm] = useState("58000");
  const [displayedRangeKm, setDisplayedRangeKm] = useState("245");
  const [socPct, setSocPct] = useState("80");

  if (!open) return null;

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (kind === "charging_session") {
      const kwh = parseFloat(kwhAdded);
      const s0 = parseFloat(socStart);
      const s1 = parseFloat(socEnd);
      if (Number.isNaN(kwh) || Number.isNaN(s0) || Number.isNaN(s1) || s1 <= s0) {
        return;
      }
      onAdd(`Charging: ${kwh} kWh (${s0}→${s1}%)`, {
        evidence_type: "charging_session",
        kwh_added: kwh,
        soc_start: s0,
        soc_end: s1,
        charger_type: chargerType,
        energy_measured_at: measuredAt,
      });
    } else {
      const odo = parseFloat(odometerKm);
      const rng = parseFloat(displayedRangeKm);
      const soc = parseFloat(socPct);
      onAdd(`Dashboard: ${rng} km @ ${soc}%`, {
        evidence_type: "dashboard_photo",
        odometer_km: Number.isNaN(odo) ? null : odo,
        displayed_range_km: Number.isNaN(rng) ? null : rng,
        soc_pct: Number.isNaN(soc) ? null : soc,
      });
    }
    onClose();
  };

  return (
    <div
      className="fixed inset-0 z-50 bg-black/40 flex items-center justify-center p-4"
      role="dialog"
      aria-modal="true"
      aria-labelledby="manual-evidence-title"
    >
      <div className="bg-white rounded-xl border border-[#E5E7EB] w-full max-w-md p-5 shadow-xl">
        <div className="flex items-center justify-between mb-4">
          <h2 id="manual-evidence-title" className="text-[15px] font-semibold text-[#111827]">
            Add manual evidence
          </h2>
          <button
            type="button"
            onClick={onClose}
            className="text-[#6B7280] hover:text-[#111827] cursor-pointer"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        <div className="grid grid-cols-2 gap-2 mb-4 bg-[#F3F4F6] p-1 rounded-lg">
          <button
            type="button"
            onClick={() => setKind("charging_session")}
            className={`py-1.5 text-[12.5px] font-medium rounded-md cursor-pointer ${
              kind === "charging_session"
                ? "bg-white text-[#111827] shadow-xs"
                : "text-[#6B7280]"
            }`}
          >
            Charging session
          </button>
          <button
            type="button"
            onClick={() => setKind("dashboard_photo")}
            className={`py-1.5 text-[12.5px] font-medium rounded-md cursor-pointer ${
              kind === "dashboard_photo"
                ? "bg-white text-[#111827] shadow-xs"
                : "text-[#6B7280]"
            }`}
          >
            Dashboard reading
          </button>
        </div>

        <form onSubmit={handleSubmit} className="space-y-3">
          {kind === "charging_session" ? (
            <>
              <div className="grid grid-cols-3 gap-2.5">
                <div>
                  <label className="block text-[11.5px] font-medium text-[#4B5563] mb-1">
                    kWh added
                  </label>
                  <input
                    type="number"
                    step="0.1"
                    min="0.5"
                    max="200"
                    value={kwhAdded}
                    onChange={(e) => setKwhAdded(e.target.value)}
                    className="w-full h-9 px-2.5 text-[13px] border border-[#D1D5DB] rounded-lg"
                    required
                  />
                </div>
                <div>
                  <label className="block text-[11.5px] font-medium text-[#4B5563] mb-1">
                    Start %
                  </label>
                  <input
                    type="number"
                    min="0"
                    max="99"
                    value={socStart}
                    onChange={(e) => setSocStart(e.target.value)}
                    className="w-full h-9 px-2.5 text-[13px] border border-[#D1D5DB] rounded-lg"
                    required
                  />
                </div>
                <div>
                  <label className="block text-[11.5px] font-medium text-[#4B5563] mb-1">
                    End %
                  </label>
                  <input
                    type="number"
                    min="1"
                    max="100"
                    value={socEnd}
                    onChange={(e) => setSocEnd(e.target.value)}
                    className="w-full h-9 px-2.5 text-[13px] border border-[#D1D5DB] rounded-lg"
                    required
                  />
                </div>
              </div>

              <div className="grid grid-cols-2 gap-2.5">
                <div>
                  <label className="block text-[11.5px] font-medium text-[#4B5563] mb-1">
                    Charger type
                  </label>
                  <select
                    value={chargerType}
                    onChange={(e) => setChargerType(e.target.value as "AC" | "DC")}
                    className="w-full h-9 px-2 text-[13px] border border-[#D1D5DB] rounded-lg"
                  >
                    <option value="DC">DC Fast</option>
                    <option value="AC">AC Slow</option>
                  </select>
                </div>
                <div>
                  <label className="block text-[11.5px] font-medium text-[#4B5563] mb-1">
                    Measured at
                  </label>
                  <select
                    value={measuredAt}
                    onChange={(e) =>
                      setMeasuredAt(e.target.value as "wall" | "charger" | "battery")
                    }
                    className="w-full h-9 px-2 text-[13px] border border-[#D1D5DB] rounded-lg"
                  >
                    <option value="charger">Charger (DC)</option>
                    <option value="wall">Wall meter (AC)</option>
                    <option value="battery">Battery BMS</option>
                  </select>
                </div>
              </div>
            </>
          ) : (
            <div className="grid grid-cols-3 gap-2.5">
              <div>
                <label className="block text-[11.5px] font-medium text-[#4B5563] mb-1">
                  Odometer (km)
                </label>
                <input
                  type="number"
                  min="0"
                  max="500000"
                  value={odometerKm}
                  onChange={(e) => setOdometerKm(e.target.value)}
                  className="w-full h-9 px-2.5 text-[13px] border border-[#D1D5DB] rounded-lg"
                />
              </div>
              <div>
                <label className="block text-[11.5px] font-medium text-[#4B5563] mb-1">
                  Range (km)
                </label>
                <input
                  type="number"
                  min="1"
                  max="1200"
                  value={displayedRangeKm}
                  onChange={(e) => setDisplayedRangeKm(e.target.value)}
                  className="w-full h-9 px-2.5 text-[13px] border border-[#D1D5DB] rounded-lg"
                  required
                />
              </div>
              <div>
                <label className="block text-[11.5px] font-medium text-[#4B5563] mb-1">
                  Charge %
                </label>
                <input
                  type="number"
                  min="1"
                  max="100"
                  value={socPct}
                  onChange={(e) => setSocPct(e.target.value)}
                  className="w-full h-9 px-2.5 text-[13px] border border-[#D1D5DB] rounded-lg"
                  required
                />
              </div>
            </div>
          )}

          <div className="pt-2 flex justify-end gap-2">
            <button
              type="button"
              onClick={onClose}
              className="px-3.5 py-2 rounded-lg border border-[#D1D5DB] text-[12.5px] font-medium text-[#374151] cursor-pointer"
            >
              Cancel
            </button>
            <button
              type="submit"
              className="px-4 py-2 rounded-lg bg-[#0F766E] hover:bg-[#115E59] text-white text-[12.5px] font-medium cursor-pointer"
            >
              Attach evidence
            </button>
          </div>
        </form>
      </div>
    </div>
  );
};
