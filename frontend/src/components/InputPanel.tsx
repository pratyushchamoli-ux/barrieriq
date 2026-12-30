import { AlertCircle, CheckCircle2, RotateCcw, Sparkles, Wand2 } from "lucide-react";
import type {
  CommodityDetail,
  CommodityListItem,
  CustomFoodInput,
  FoodOverrides,
  HandlingStress,
  Jurisdiction,
  ParseResponse,
  PhysicalState,
  PriorityWeights,
  SensitivityLevel,
  StorageInput,
  StorageType,
  TransportInput,
} from "../types/api";

export type InputMode = "preset" | "custom";

export const DEMO_PROMPTS = [
  "Crispy fried banana chips for 6 months shelf life in India, moisture and crush sensitive",
  "Fresh cut spinach leaves chilled for 10 days",
  "Ambient UHT whole milk in India",
] as const;

interface InputPanelProps {
  mode: InputMode;
  onModeChange: (mode: InputMode) => void;
  commodities: CommodityListItem[];
  selectedSlug: string;
  onSelectSlug: (slug: string) => void;
  selectedDetail: CommodityDetail | null;
  overrides: FoodOverrides;
  onOverridesChange: (overrides: FoodOverrides) => void;
  onResetOverrides: () => void;
  customFood: CustomFoodInput;
  onCustomFoodChange: (custom: CustomFoodInput) => void;
  storage: StorageInput;
  onStorageChange: (storage: StorageInput) => void;
  transport: TransportInput;
  onTransportChange: (transport: TransportInput) => void;
  jurisdiction: Jurisdiction;
  onJurisdictionChange: (j: Jurisdiction) => void;
  priorities: PriorityWeights;
  onPrioritiesChange: (p: PriorityWeights) => void;
  explain: boolean;
  onExplainChange: (v: boolean) => void;
  // Natural-language parse state
  parseText: string;
  onParseTextChange: (text: string) => void;
  onRunParse: () => void;
  isParsing: boolean;
  parseError: string | null;
  parseReview: ParseResponse | null;
  onDismissParseReview: () => void;
  // Submit recommendation
  onSubmitRecommendation: () => void;
  isSubmitting: boolean;
  isStale: boolean;
}

function parseOptionalFloat(raw: string): number | null {
  const trimmed = raw.trim();
  if (trimmed === "") return null;
  const n = Number(trimmed);
  return Number.isFinite(n) ? n : null;
}

function parseOptionalInt(raw: string): number | null {
  const trimmed = raw.trim();
  if (trimmed === "") return null;
  const n = Math.round(Number(trimmed));
  return Number.isFinite(n) && n > 0 ? n : null;
}

export function InputPanel(props: InputPanelProps) {
  const {
    mode,
    onModeChange,
    commodities,
    selectedSlug,
    onSelectSlug,
    selectedDetail,
    overrides,
    onOverridesChange,
    onResetOverrides,
    customFood,
    onCustomFoodChange,
    storage,
    onStorageChange,
    transport,
    onTransportChange,
    jurisdiction,
    onJurisdictionChange,
    priorities,
    onPrioritiesChange,
    explain,
    onExplainChange,
    parseText,
    onParseTextChange,
    onRunParse,
    isParsing,
    parseError,
    parseReview,
    onDismissParseReview,
    onSubmitRecommendation,
    isSubmitting,
    isStale,
  } = props;

  const weightSum = priorities.protection + priorities.cost + priorities.sustainability || 1;
  const pctProt = Math.round((priorities.protection / weightSum) * 100);
  const pctCost = Math.round((priorities.cost / weightSum) * 100);
  const pctSust = Math.max(0, 100 - pctProt - pctCost);

  const hasOverrides = Object.values(overrides).some((v) => v !== undefined && v !== null);
  const stateOverridden =
    mode === "preset" &&
    selectedDetail != null &&
    overrides.physical_state != null &&
    overrides.physical_state !== selectedDetail.physical_state;

  return (
    <div className="space-y-4">
      {/* 1. Natural-Language Quick Fill */}
      <section className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
        <div className="mb-2 flex items-center justify-between">
          <h2 className="flex items-center gap-1.5 text-sm font-semibold text-slate-900">
            <Wand2 className="h-4 w-4 text-teal-700" />
            Natural-Language Quick Fill
          </h2>
          <span className="font-mono text-[11px] text-slate-500">POST /api/v1/parse</span>
        </div>
        <p className="mb-2.5 text-xs text-slate-600">
          Describe your product, target shelf life, handling conditions, or market. Parsed fields populate the engineering form below for your review—lab barrier targets are never invented.
        </p>

        <div className="mb-2 flex flex-wrap gap-1.5">
          {DEMO_PROMPTS.map((demo) => (
            <button
              key={demo}
              type="button"
              onClick={() => onParseTextChange(demo)}
              className="rounded-md border border-slate-200 bg-slate-50 px-2 py-1 text-left text-[11px] text-slate-700 transition hover:border-teal-600/40 hover:bg-teal-50/50"
            >
              {demo.length > 52 ? `${demo.slice(0, 52)}…` : demo}
            </button>
          ))}
        </div>

        <label htmlFor="nl-parse-textarea" className="sr-only">
          Natural-language food description
        </label>
        <textarea
          id="nl-parse-textarea"
          rows={3}
          value={parseText}
          onChange={(e) => onParseTextChange(e.target.value)}
          placeholder="e.g., Crispy fried banana chips needing 6 months shelf life in India, sensitive to moisture and crushing"
          className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 placeholder:text-slate-400 focus:border-teal-700 focus:outline-none focus:ring-1 focus:ring-teal-700"
        />

        <div className="mt-2.5 flex items-center justify-between gap-2">
          <span className="text-[11px] text-slate-500">
            {parseText.trim().length}/2000 chars
          </span>
          <button
            type="button"
            disabled={isParsing || parseText.trim().length < 3}
            onClick={onRunParse}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-slate-900 px-3.5 py-1.5 text-xs font-semibold text-white transition hover:bg-slate-800 disabled:cursor-not-allowed disabled:opacity-50"
          >
            <Wand2 className="h-3.5 w-3.5" />
            {isParsing ? "Parsing…" : "Parse Description"}
          </button>
        </div>

        {parseError && (
          <div
            role="status"
            data-testid="parse-error-notice"
            className="mt-3 flex items-start gap-2 rounded-lg border border-amber-300 bg-amber-50 p-3 text-xs text-amber-900"
          >
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-amber-700" />
            <div>
              <p className="font-semibold">Natural-Language Parser Unavailable</p>
              <p className="mt-0.5 text-amber-800">{parseError}</p>
              <p className="mt-1 text-[11px] text-amber-700">
                Manual structured form entry below remains fully active.
              </p>
            </div>
          </div>
        )}

        {parseReview && (
          <div
            role="region"
            aria-label="Review Parsed Inputs"
            data-testid="parse-review-banner"
            className="mt-3 rounded-lg border border-teal-300 bg-teal-50/70 p-3 text-xs text-slate-800"
          >
            <div className="flex items-center justify-between gap-2">
              <span className="flex items-center gap-1.5 font-semibold text-teal-900">
                <CheckCircle2 className="h-4 w-4 text-teal-700" />
                Review Parsed Inputs ({parseReview.matched_preset ? `Preset: ${parseReview.commodity_slug}` : "Custom Food"})
              </span>
              <button
                type="button"
                onClick={onDismissParseReview}
                className="rounded border border-teal-300 bg-white px-2 py-0.5 text-[11px] font-medium text-teal-900 hover:bg-teal-100"
              >
                Confirm &amp; Dismiss
              </button>
            </div>
            <p className="mt-1 text-[11px] text-teal-900/80">
              Verify the populated parameters below, then click <strong>Get Recommendation</strong> to execute the rule engine.
            </p>

            {parseReview.assumptions.length > 0 && (
              <div className="mt-2">
                <p className="font-semibold text-slate-700">Assumptions Applied:</p>
                <ul className="mt-0.5 list-disc space-y-0.5 pl-4 text-[11px] text-slate-700">
                  {parseReview.assumptions.map((a, idx) => (
                    <li key={idx}>{a}</li>
                  ))}
                </ul>
              </div>
            )}

            {parseReview.missing_fields.length > 0 && (
              <div className="mt-2">
                <p className="font-semibold text-slate-700">Unstated / Left Null (No Invention):</p>
                <div className="mt-1 flex flex-wrap gap-1">
                  {parseReview.missing_fields.map((mf) => (
                    <span
                      key={mf}
                      className="rounded border border-slate-300 bg-white px-1.5 py-0.5 font-mono text-[10px] text-slate-700"
                    >
                      {mf}
                    </span>
                  ))}
                </div>
              </div>
            )}

            {parseReview.unmapped_notes.length > 0 && (
              <div className="mt-2">
                <p className="font-semibold text-amber-900">Unmapped Notes:</p>
                <ul className="mt-0.5 list-disc space-y-0.5 pl-4 text-[11px] text-amber-900">
                  {parseReview.unmapped_notes.map((n, idx) => (
                    <li key={idx}>{n}</li>
                  ))}
                </ul>
              </div>
            )}
          </div>
        )}
      </section>

      {/* 2. Structured Input Form */}
      <form
        onSubmit={(e) => {
          e.preventDefault();
          onSubmitRecommendation();
        }}
        className="space-y-4 rounded-xl border border-slate-200 bg-white p-4 shadow-sm"
      >
        <div className="flex items-center justify-between">
          <h2 className="text-sm font-semibold text-slate-900">Product &amp; Barrier Profile</h2>
          <div className="inline-flex rounded-lg border border-slate-200 bg-slate-100 p-0.5 text-xs">
            <button
              type="button"
              onClick={() => onModeChange("preset")}
              className={`rounded-md px-2.5 py-1 font-medium transition ${
                mode === "preset" ? "bg-white text-slate-900 shadow-sm" : "text-slate-600"
              }`}
            >
              Seeded Preset
            </button>
            <button
              type="button"
              onClick={() => onModeChange("custom")}
              className={`rounded-md px-2.5 py-1 font-medium transition ${
                mode === "custom" ? "bg-white text-slate-900 shadow-sm" : "text-slate-600"
              }`}
            >
              Custom Food
            </button>
          </div>
        </div>

        {mode === "preset" ? (
          <div className="space-y-3">
            <div>
              <label htmlFor="preset-select" className="block text-xs font-medium text-slate-700">
                Food Commodity Preset ({commodities.length})
              </label>
              <select
                id="preset-select"
                value={selectedSlug}
                onChange={(e) => onSelectSlug(e.target.value)}
                className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 focus:border-teal-700 focus:outline-none"
              >
                {commodities.map((c) => (
                  <option key={c.slug} value={c.slug}>
                    {c.name} ({c.physical_state} · {c.category})
                  </option>
                ))}
              </select>
            </div>

            {selectedDetail && (
              <div className="rounded-lg border border-slate-200 bg-slate-50 p-3 text-xs">
                <div className="flex items-center justify-between">
                  <span className="font-semibold text-slate-800">Preset Baseline Specs</span>
                  <span className="font-mono text-[11px] text-slate-500">{selectedDetail.slug}</span>
                </div>
                <div className="mt-2 grid grid-cols-2 gap-x-3 gap-y-1 text-[11px] text-slate-700">
                  <div>
                    State: <strong className="font-mono">{selectedDetail.physical_state}</strong>
                  </div>
                  <div>
                    a_w: <strong className="font-mono">{selectedDetail.water_activity ?? "null"}</strong>
                  </div>
                  <div>
                    Moisture: <strong className="font-mono">{selectedDetail.moisture_pct != null ? `${selectedDetail.moisture_pct}%` : "null"}</strong>
                  </div>
                  <div>
                    Fat: <strong className="font-mono">{selectedDetail.fat_pct != null ? `${selectedDetail.fat_pct}%` : "null"}</strong>
                  </div>
                  <div>
                    pH: <strong className="font-mono">{selectedDetail.ph_min != null ? `${selectedDetail.ph_min}–${selectedDetail.ph_max}` : "unverified (null)"}</strong>
                  </div>
                  <div>
                    Crush sensitive: <strong className="font-mono">{String(selectedDetail.sensitivities.crush_sensitive)}</strong>
                  </div>
                  <div>
                    OTR req: <strong className="font-mono">
                      {selectedDetail.req_otr_min != null
                        ? `${selectedDetail.req_otr_min}–${selectedDetail.req_otr_max}`
                        : selectedDetail.req_otr_max != null
                          ? `≤ ${selectedDetail.req_otr_max}`
                          : "—"}
                    </strong>
                  </div>
                  <div>
                    WVTR max: <strong className="font-mono">{selectedDetail.req_wvtr_max != null ? `≤ ${selectedDetail.req_wvtr_max}` : "—"}</strong>
                  </div>
                </div>
              </div>
            )}

            {/* Sparse Preset Overrides */}
            <details className="rounded-lg border border-slate-200 bg-white p-3" open={hasOverrides}>
              <summary className="flex cursor-pointer items-center justify-between text-xs font-semibold text-slate-800">
                <span>
                  Optional Preset Overrides{" "}
                  {hasOverrides && (
                    <span className="ml-1 rounded bg-amber-100 px-1.5 py-0.5 font-mono text-[10px] text-amber-900">
                      active
                    </span>
                  )}
                </span>
                {hasOverrides && (
                  <button
                    type="button"
                    onClick={(e) => {
                      e.preventDefault();
                      onResetOverrides();
                    }}
                    className="inline-flex items-center gap-1 text-[11px] font-medium text-teal-700 hover:underline"
                  >
                    <RotateCcw className="h-3 w-3" />
                    Reset
                  </button>
                )}
              </summary>

              <div className="mt-3 grid grid-cols-2 gap-2.5 text-xs">
                <div>
                  <label htmlFor="ov-physical-state" className="block text-[11px] font-medium text-slate-600">
                    Override Physical State
                  </label>
                  <select
                    id="ov-physical-state"
                    value={overrides.physical_state ?? ""}
                    onChange={(e) =>
                      onOverridesChange({
                        ...overrides,
                        physical_state: (e.target.value || null) as PhysicalState | null,
                      })
                    }
                    className="mt-1 w-full rounded border border-slate-300 bg-white px-2 py-1.5 text-xs"
                  >
                    <option value="">(Preset default)</option>
                    <option value="solid">solid</option>
                    <option value="liquid">liquid</option>
                    <option value="powder">powder</option>
                    <option value="semi_solid">semi_solid</option>
                  </select>
                </div>

                <div>
                  <label htmlFor="ov-crush" className="block text-[11px] font-medium text-slate-600">
                    Override Crush Sensitive
                  </label>
                  <select
                    id="ov-crush"
                    value={overrides.crush_sensitive == null ? "" : String(overrides.crush_sensitive)}
                    onChange={(e) =>
                      onOverridesChange({
                        ...overrides,
                        crush_sensitive:
                          e.target.value === "" ? null : e.target.value === "true",
                      })
                    }
                    className="mt-1 w-full rounded border border-slate-300 bg-white px-2 py-1.5 text-xs"
                  >
                    <option value="">(Preset default)</option>
                    <option value="true">true (veto vacuum)</option>
                    <option value="false">false</option>
                  </select>
                </div>

                <div>
                  <label htmlFor="ov-otr-max" className="block text-[11px] font-medium text-slate-600">
                    Max OTR (cc/m²·day)
                  </label>
                  <input
                    id="ov-otr-max"
                    type="number"
                    step="any"
                    min="0"
                    placeholder="Preset"
                    value={overrides.req_otr_max ?? ""}
                    onChange={(e) =>
                      onOverridesChange({ ...overrides, req_otr_max: parseOptionalFloat(e.target.value) })
                    }
                    className="mt-1 w-full rounded border border-slate-300 px-2 py-1.5 font-mono text-xs"
                  />
                </div>

                <div>
                  <label htmlFor="ov-wvtr-max" className="block text-[11px] font-medium text-slate-600">
                    Max WVTR (g/m²·day)
                  </label>
                  <input
                    id="ov-wvtr-max"
                    type="number"
                    step="any"
                    min="0"
                    placeholder="Preset"
                    value={overrides.req_wvtr_max ?? ""}
                    onChange={(e) =>
                      onOverridesChange({ ...overrides, req_wvtr_max: parseOptionalFloat(e.target.value) })
                    }
                    className="mt-1 w-full rounded border border-slate-300 px-2 py-1.5 font-mono text-xs"
                  />
                </div>
              </div>

              {stateOverridden && (
                <p className="mt-2 rounded border border-amber-200 bg-amber-50 px-2.5 py-1.5 text-[11px] text-amber-900">
                  Overriding <strong>physical_state</strong> drops positive preset pairings to{" "}
                  <code className="font-mono">inferred</code> while keeping <code className="font-mono">unsuitable</code> vetoes active.
                </p>
              )}
            </details>
          </div>
        ) : (
          /* Custom Food Form */
          <div className="space-y-3 text-xs">
            <div className="grid grid-cols-2 gap-2.5">
              <div className="col-span-2">
                <label htmlFor="cf-name" className="block font-medium text-slate-700">
                  Custom Product Name
                </label>
                <input
                  id="cf-name"
                  type="text"
                  value={customFood.name ?? ""}
                  onChange={(e) => onCustomFoodChange({ ...customFood, name: e.target.value })}
                  className="mt-1 w-full rounded-lg border border-slate-300 px-2.5 py-1.5 text-sm"
                />
              </div>

              <div>
                <label htmlFor="cf-state" className="block font-medium text-slate-700">
                  Physical State *
                </label>
                <select
                  id="cf-state"
                  value={customFood.physical_state}
                  onChange={(e) =>
                    onCustomFoodChange({ ...customFood, physical_state: e.target.value as PhysicalState })
                  }
                  className="mt-1 w-full rounded border border-slate-300 bg-white px-2 py-1.5"
                >
                  <option value="solid">solid</option>
                  <option value="liquid">liquid</option>
                  <option value="powder">powder</option>
                  <option value="semi_solid">semi_solid</option>
                </select>
              </div>

              <div>
                <label htmlFor="cf-category" className="block font-medium text-slate-700">
                  Food Category
                </label>
                <select
                  id="cf-category"
                  value={customFood.category ?? ""}
                  onChange={(e) =>
                    onCustomFoodChange({ ...customFood, category: e.target.value || null })
                  }
                  className="mt-1 w-full rounded border border-slate-300 bg-white px-2 py-1.5"
                >
                  <option value="">General / Unspecified</option>
                  <option value="snack">snack</option>
                  <option value="fresh_produce">fresh_produce (breathable)</option>
                  <option value="dairy">dairy</option>
                  <option value="meat">meat</option>
                  <option value="bakery">bakery</option>
                  <option value="beverage">beverage</option>
                  <option value="dry_powder">dry_powder</option>
                </select>
              </div>

              <div>
                <label htmlFor="cf-ox" className="block font-medium text-slate-700">
                  O₂ Sensitivity
                </label>
                <select
                  id="cf-ox"
                  value={customFood.oxygen_sensitivity ?? "high"}
                  onChange={(e) =>
                    onCustomFoodChange({
                      ...customFood,
                      oxygen_sensitivity: e.target.value as SensitivityLevel,
                    })
                  }
                  className="mt-1 w-full rounded border border-slate-300 bg-white px-2 py-1.5"
                >
                  <option value="low">low</option>
                  <option value="medium">medium</option>
                  <option value="high">high</option>
                </select>
              </div>

              <div>
                <label htmlFor="cf-moist" className="block font-medium text-slate-700">
                  Moisture Sensitivity
                </label>
                <select
                  id="cf-moist"
                  value={customFood.moisture_sensitivity ?? "high"}
                  onChange={(e) =>
                    onCustomFoodChange({
                      ...customFood,
                      moisture_sensitivity: e.target.value as SensitivityLevel,
                    })
                  }
                  className="mt-1 w-full rounded border border-slate-300 bg-white px-2 py-1.5"
                >
                  <option value="low">low</option>
                  <option value="medium">medium</option>
                  <option value="high">high</option>
                </select>
              </div>

              <div>
                <label htmlFor="cf-light" className="block font-medium text-slate-700">
                  Light Sensitivity
                </label>
                <select
                  id="cf-light"
                  value={customFood.light_sensitivity ?? "low"}
                  onChange={(e) =>
                    onCustomFoodChange({
                      ...customFood,
                      light_sensitivity: e.target.value as SensitivityLevel,
                    })
                  }
                  className="mt-1 w-full rounded border border-slate-300 bg-white px-2 py-1.5"
                >
                  <option value="low">low</option>
                  <option value="medium">medium</option>
                  <option value="high">high</option>
                </select>
              </div>

              <div className="flex items-end pb-1">
                <label className="flex cursor-pointer items-center gap-2 font-medium text-slate-800">
                  <input
                    type="checkbox"
                    checked={customFood.crush_sensitive}
                    onChange={(e) =>
                      onCustomFoodChange({ ...customFood, crush_sensitive: e.target.checked })
                    }
                    className="h-4 w-4 rounded border-slate-300 text-teal-700"
                  />
                  Crush Sensitive (R11)
                </label>
              </div>

              <div>
                <label htmlFor="cf-aw" className="block text-[11px] font-medium text-slate-600">
                  Water Activity (a_w, 0–1)
                </label>
                <input
                  id="cf-aw"
                  type="number"
                  step="0.01"
                  min="0"
                  max="1"
                  placeholder="Optional"
                  value={customFood.water_activity ?? ""}
                  onChange={(e) =>
                    onCustomFoodChange({ ...customFood, water_activity: parseOptionalFloat(e.target.value) })
                  }
                  className="mt-1 w-full rounded border border-slate-300 px-2 py-1.5 font-mono"
                />
              </div>

              <div>
                <label htmlFor="cf-ph" className="block text-[11px] font-medium text-slate-600">
                  Max pH (0–14)
                </label>
                <input
                  id="cf-ph"
                  type="number"
                  step="0.1"
                  min="0"
                  max="14"
                  placeholder="Optional"
                  value={customFood.ph_max ?? ""}
                  onChange={(e) =>
                    onCustomFoodChange({ ...customFood, ph_max: parseOptionalFloat(e.target.value) })
                  }
                  className="mt-1 w-full rounded border border-slate-300 px-2 py-1.5 font-mono"
                />
              </div>

              <div>
                <label htmlFor="cf-otr" className="block text-[11px] font-medium text-slate-600">
                  Explicit Max OTR
                </label>
                <input
                  id="cf-otr"
                  type="number"
                  step="any"
                  min="0"
                  placeholder="Derived if blank"
                  value={customFood.req_otr_max ?? ""}
                  onChange={(e) =>
                    onCustomFoodChange({ ...customFood, req_otr_max: parseOptionalFloat(e.target.value) })
                  }
                  className="mt-1 w-full rounded border border-slate-300 px-2 py-1.5 font-mono"
                />
              </div>

              <div>
                <label htmlFor="cf-wvtr" className="block text-[11px] font-medium text-slate-600">
                  Explicit Max WVTR
                </label>
                <input
                  id="cf-wvtr"
                  type="number"
                  step="any"
                  min="0"
                  placeholder="Derived if blank"
                  value={customFood.req_wvtr_max ?? ""}
                  onChange={(e) =>
                    onCustomFoodChange({ ...customFood, req_wvtr_max: parseOptionalFloat(e.target.value) })
                  }
                  className="mt-1 w-full rounded border border-slate-300 px-2 py-1.5 font-mono"
                />
              </div>
            </div>
          </div>
        )}

        {/* Storage & Distribution */}
        <div className="border-t border-slate-200 pt-3">
          <h3 className="mb-2.5 text-xs font-semibold uppercase tracking-wider text-slate-500">
            Storage, Transit &amp; Jurisdiction
          </h3>
          <div className="grid grid-cols-2 gap-2.5 text-xs">
            <div>
              <label htmlFor="st-type" className="block font-medium text-slate-700">
                Storage Regime
              </label>
              <select
                id="st-type"
                value={storage.type ?? ""}
                onChange={(e) =>
                  onStorageChange({
                    ...storage,
                    type: (e.target.value || null) as StorageType | null,
                  })
                }
                className="mt-1 w-full rounded border border-slate-300 bg-white px-2 py-1.5"
              >
                <option value="">(Preset / ambient default)</option>
                <option value="ambient">ambient</option>
                <option value="chilled">chilled</option>
                <option value="frozen">frozen</option>
              </select>
            </div>

            <div>
              <label htmlFor="st-temp" className="block font-medium text-slate-700">
                Storage Temp (°C)
              </label>
              <input
                id="st-temp"
                type="number"
                step="0.5"
                placeholder="Default"
                value={storage.temp_c ?? ""}
                onChange={(e) =>
                  onStorageChange({ ...storage, temp_c: parseOptionalFloat(e.target.value) })
                }
                className="mt-1 w-full rounded border border-slate-300 px-2 py-1.5 font-mono"
              />
            </div>

            <div>
              <label htmlFor="st-days" className="block font-medium text-slate-700">
                Target Shelf Life (days)
              </label>
              <input
                id="st-days"
                type="number"
                min="1"
                step="1"
                placeholder="Default"
                value={storage.shelf_life_days ?? ""}
                onChange={(e) =>
                  onStorageChange({ ...storage, shelf_life_days: parseOptionalInt(e.target.value) })
                }
                className="mt-1 w-full rounded border border-slate-300 px-2 py-1.5 font-mono"
              />
            </div>

            <div>
              <label htmlFor="tr-stress" className="block font-medium text-slate-700">
                Handling Stress
              </label>
              <select
                id="tr-stress"
                value={transport.handling_stress ?? "medium"}
                onChange={(e) =>
                  onTransportChange({
                    ...transport,
                    handling_stress: e.target.value as HandlingStress,
                  })
                }
                className="mt-1 w-full rounded border border-slate-300 bg-white px-2 py-1.5"
              >
                <option value="low">low</option>
                <option value="medium">medium</option>
                <option value="high">high (R08 puncture gate)</option>
              </select>
            </div>

            <div>
              <label htmlFor="jurisdiction-select" className="block font-medium text-slate-700">
                Regulatory Jurisdiction
              </label>
              <select
                id="jurisdiction-select"
                value={jurisdiction}
                onChange={(e) => onJurisdictionChange(e.target.value as Jurisdiction)}
                className="mt-1 w-full rounded border border-slate-300 bg-white px-2 py-1.5 font-medium"
              >
                <option value="FSSAI">FSSAI (India, 2018)</option>
                <option value="FDA">FDA (US 21 CFR)</option>
              </select>
            </div>

            <div>
              <label htmlFor="tr-refrig" className="block font-medium text-slate-700">
                Refrigerated Transit
              </label>
              <select
                id="tr-refrig"
                value={transport.refrigerated == null ? "" : String(transport.refrigerated)}
                onChange={(e) =>
                  onTransportChange({
                    ...transport,
                    refrigerated: e.target.value === "" ? null : e.target.value === "true",
                  })
                }
                className="mt-1 w-full rounded border border-slate-300 bg-white px-2 py-1.5"
              >
                <option value="">Matches storage</option>
                <option value="true">Yes (cold chain kept)</option>
                <option value="false">No (ambient transit)</option>
              </select>
            </div>
          </div>
        </div>

        {/* Priority Weights */}
        <div className="border-t border-slate-200 pt-3">
          <div className="mb-2 flex items-center justify-between text-xs">
            <span className="font-semibold uppercase tracking-wider text-slate-500">
              Scoring Priority Weights
            </span>
            <span className="font-mono text-[11px] text-slate-600">
              {pctProt}% / {pctCost}% / {pctSust}%
            </span>
          </div>

          <div className="space-y-2 text-xs">
            <div>
              <div className="flex justify-between text-[11px]">
                <label htmlFor="w-prot" className="font-medium text-slate-700">
                  Barrier &amp; Shelf-Life Protection
                </label>
                <span className="font-mono">{pctProt}%</span>
              </div>
              <input
                id="w-prot"
                type="range"
                min="0"
                max="100"
                value={Math.round(priorities.protection * 100)}
                onChange={(e) =>
                  onPrioritiesChange({ ...priorities, protection: Number(e.target.value) / 100 })
                }
                className="w-full accent-teal-700"
              />
            </div>

            <div>
              <div className="flex justify-between text-[11px]">
                <label htmlFor="w-cost" className="font-medium text-slate-700">
                  Cost Efficiency
                </label>
                <span className="font-mono">{pctCost}%</span>
              </div>
              <input
                id="w-cost"
                type="range"
                min="0"
                max="100"
                value={Math.round(priorities.cost * 100)}
                onChange={(e) =>
                  onPrioritiesChange({ ...priorities, cost: Number(e.target.value) / 100 })
                }
                className="w-full accent-teal-700"
              />
            </div>

            <div>
              <div className="flex justify-between text-[11px]">
                <label htmlFor="w-sust" className="font-medium text-slate-700">
                  Sustainability &amp; Recyclability
                </label>
                <span className="font-mono">{pctSust}%</span>
              </div>
              <input
                id="w-sust"
                type="range"
                min="0"
                max="100"
                value={Math.round(priorities.sustainability * 100)}
                onChange={(e) =>
                  onPrioritiesChange({
                    ...priorities,
                    sustainability: Number(e.target.value) / 100,
                  })
                }
                className="w-full accent-teal-700"
              />
            </div>
          </div>
        </div>

        {/* Explain toggle & Submit */}
        <div className="border-t border-slate-200 pt-3">
          <label className="mb-3 flex cursor-pointer items-center justify-between rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 text-xs">
            <span className="flex items-center gap-1.5 font-medium text-slate-800">
              <Sparkles className="h-3.5 w-3.5 text-teal-700" />
              AI Grounded Explanation
            </span>
            <input
              type="checkbox"
              checked={explain}
              onChange={(e) => onExplainChange(e.target.checked)}
              aria-label="AI Grounded Explanation"
              className="h-4 w-4 rounded border-slate-300 text-teal-700"
            />
          </label>

          {isStale && (
            <p className="mb-2 text-center text-[11px] font-medium text-amber-800">
              Inputs changed since last evaluation — click Get Recommendation to refresh.
            </p>
          )}

          <button
            type="submit"
            disabled={isSubmitting}
            className="w-full rounded-lg bg-teal-700 px-4 py-2.5 text-sm font-semibold text-white shadow-sm transition hover:bg-teal-800 disabled:cursor-not-allowed disabled:opacity-60"
          >
            {isSubmitting ? "Evaluating Constraints & Citations…" : "Get Recommendation"}
          </button>
        </div>
      </form>
    </div>
  );
}
