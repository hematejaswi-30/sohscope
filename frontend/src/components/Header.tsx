import React from "react";
import type { AppMode, BuyerTabId } from "../types/api";

interface HeaderProps {
  mode: AppMode;
  onModeChange: (mode: AppMode) => void;
  activeTab: BuyerTabId;
  onTabChange: (tab: BuyerTabId) => void;
  engineReady: boolean;
  engineError?: string | null;
}

const BUYER_TABS: Array<{ id: BuyerTabId; label: string }> = [
  { id: "overview", label: "Overview" },
  { id: "range", label: "Range audit" },
  { id: "valuation", label: "Valuation" },
  { id: "red_flags", label: "Red flags" },
  { id: "passport", label: "Passport" },
  { id: "validation", label: "Validation" },
];

export const Header: React.FC<HeaderProps> = ({
  mode,
  onModeChange,
  activeTab,
  onTabChange,
  engineReady,
  engineError,
}) => {
  return (
    <header className="no-print sticky top-0 z-30 bg-white border-b border-[#E5E7EB]">
      {/* Top Bar */}
      <div className="max-w-[1280px] mx-auto px-4 sm:px-6 h-14 flex items-center justify-between gap-4">
        {/* Brand */}
        <div className="flex items-center gap-2.5">
          <div
            className="w-7 h-7 rounded-md bg-[#0F766E] flex items-center justify-center text-white text-[11px] font-bold tracking-tight shrink-0"
            aria-hidden="true"
          >
            SoH
          </div>
          <span className="text-[15px] font-semibold tracking-tight text-[#111827]">
            SoHScope
          </span>
        </div>

        {/* Mode Switcher */}
        <nav
          id="mode-switcher"
          aria-label="Evaluation mode"
          className="inline-flex items-center bg-[#F3F4F6] p-0.5 rounded-lg border border-[#E5E7EB]"
        >
          <button
            id="tab-buyer-mode"
            type="button"
            onClick={() => onModeChange("buyer")}
            aria-pressed={mode === "buyer"}
            className={`px-3.5 py-1 text-[13px] font-medium rounded-md transition-colors cursor-pointer ${
              mode === "buyer"
                ? "bg-[#0F766E] text-white shadow-xs"
                : "text-[#4B5563] hover:text-[#111827]"
            }`}
          >
            Buyer
          </button>
          <button
            id="tab-pro-mode"
            type="button"
            onClick={() => onModeChange("pro")}
            aria-pressed={mode === "pro"}
            className={`px-3.5 py-1 text-[13px] font-medium rounded-md transition-colors cursor-pointer ${
              mode === "pro"
                ? "bg-[#0F766E] text-white shadow-xs"
                : "text-[#4B5563] hover:text-[#111827]"
            }`}
          >
            Pro Lab
          </button>
        </nav>

        {/* Engine Status */}
        <div
          id="api-status-badge"
          className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-md text-[12px] font-medium ${
            engineError
              ? "bg-[#FEF2F2] text-[#991B1B]"
              : engineReady
                ? "bg-[#ECFDF5] text-[#065F46]"
                : "bg-[#FEF3C7] text-[#92400E]"
          }`}
        >
          <span
            className={`w-1.5 h-1.5 rounded-full ${
              engineError
                ? "bg-[#DC2626]"
                : engineReady
                  ? "bg-[#10B981]"
                  : "bg-[#F59E0B]"
            }`}
          />
          {engineError ? "Engine offline" : engineReady ? "Engine ready" : "Connecting..."}
        </div>
      </div>

      {/* Buyer Sub-Navigation */}
      {mode === "buyer" && (
        <div className="border-t border-[#F3F4F6] bg-white">
          <nav
            aria-label="Buyer assessment sections"
            className="max-w-[1280px] mx-auto px-4 sm:px-6 flex items-center gap-6 overflow-x-auto"
          >
            {BUYER_TABS.map((tab) => {
              const isActive = activeTab === tab.id;
              return (
                <button
                  key={tab.id}
                  type="button"
                  onClick={() => onTabChange(tab.id)}
                  className={`py-2.5 text-[13px] font-medium whitespace-nowrap border-b-2 transition-colors cursor-pointer ${
                    isActive
                      ? "border-[#0F766E] text-[#111827]"
                      : "border-transparent text-[#6B7280] hover:text-[#111827]"
                  }`}
                >
                  {tab.label}
                </button>
              );
            })}
          </nav>
        </div>
      )}
    </header>
  );
};
