import {
  AlertCircle,
  ArrowRight,
  ArrowUpRight,
  CheckCircle2,
  ChevronRight,
  RotateCcw,
  Sparkles,
  Wand2,
} from "lucide-react";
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
import { formatPhysicalState, titleCaseToken } from "../utils/formatters";
import { GLOSSARY, InfoTooltip } from "./InfoTooltip";

export type InputMode = "preset" | "custom";

export const DEMO_PROMPTS = [
  "Crispy fried banana chips for 6 months shelf life in India, moisture and crush sensitive",
  "Fresh cut spinach leaves chilled for 10 days",
  "Ambient UHT whole milk in India",
] as const;

export const PRIORITY_PRESETS: ReadonlyArray<{
  label: string;
  weights: PriorityWeights;
  pcts: readonly [number, number, number];
}> = [
  {
    label: "Balanced",
    weights: { protection: 0.5, cost: 0.3, sustainability: 0.2 },
    pcts: [50, 30, 20],
  },
  {
    label: "Max Protection",
    weights: { protection: 0.7, cost: 0.15, sustainability: 0.15 },
    pcts: [70, 15, 15],
  },
  {
    label: "Lowest Cost",
    weights: { protection: 0.25, cost: 0.6, sustainability: 0.15 },
    pcts: [25, 60, 15],
  },
  {
    label: "Eco-First",
    weights: { protection: 0.25, cost: 0.15, sustainability: 0.6 },
    pcts: [25, 15, 60],
  },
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
  onResetToPreset?: () => void;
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

const INPUT_CLASS =
  "w-full rounded-lg border border-white/[0.08] bg-zinc-950/80 px-3 py-2 text-xs text-zinc-100 placeholder:text-zinc-500 transition-all duration-150 ease-out focus:border-teal-400/60 focus:outline-none focus:ring-2 focus:ring-teal-500/20";

const SELECT_CLASS =
  "w-full rounded-lg border border-white/[0.08] bg-zinc-950/80 px-2.5 py-2 text-xs text-zinc-100 transition-all duration-150 ease-out focus:border-teal-400/60 focus:outline-none focus:ring-2 focus:ring-teal-500/20";

const NUMERIC_INPUT_CLASS = `${INPUT_CLASS} no-number-spinners font-mono tabular-nums`;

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
    onResetToPreset,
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
  const hasStorageMods =
    (storage.type != null && storage.type !== selectedDetail?.default_storage.type) ||
    (storage.temp_c != null && storage.temp_c !== selectedDetail?.default_storage.temp_c) ||
    (storage.shelf_life_days != null &&
      storage.shelf_life_days !== selectedDetail?.default_storage.shelf_life_days) ||
    (transport.handling_stress != null && transport.handling_stress !== "medium") ||
    transport.refrigerated != null;

  const isPresetModified = mode === "preset" && (hasOverrides || hasStorageMods);

  const hasCustomLabSpecs =
    customFood.water_activity != null ||
    customFood.ph_max != null ||
    customFood.req_otr_max != null ||
    customFood.req_wvtr_max != null;

  const stateOverridden =
    mode === "preset" &&
    selectedDetail != null &&
    overrides.physical_state != null &&
    overrides.physical_state !== selectedDetail.physical_state;

  const trimmedLen = parseText.trim().length;

  return (
    <div className="space-y-5">
      {/* Tier 1: Top Full-Width Card — Natural-Language Quick Fill */}
      <section className="rounded-2xl border border-white/[0.08] bg-zinc-900/75 p-5 shadow-card backdrop-blur-md sm:p-6">
        <div className="flex items-center justify-between gap-2">
          <h2 className="flex min-w-0 items-center gap-2 whitespace-nowrap font-display text-sm font-semibold tracking-tight text-zinc-50">
            <span className="flex h-6 w-6 shrink-0 items-center justify-center rounded-md border border-teal-400/25 bg-teal-500/10 text-teal-400">
              <Wand2 className="h-3.5 w-3.5" />
            </span>
            <span>Natural-Language Quick Fill</span>
          </h2>
          <span
            title="POST /api/v1/parse"
            className="shrink-0 whitespace-nowrap rounded-md border border-white/[0.08] bg-zinc-950/75 px-2 py-0.5 font-mono text-[10px] tabular-nums text-zinc-400"
          >
            /v1/parse
          </span>
        </div>

        <p className="mt-2 text-xs leading-relaxed text-zinc-400">
          Describe product format, shelf life, handling conditions, or market. Parsed fields populate the engineering profile below—lab barrier targets are never invented.
        </p>

        {/* Horizontal 3-Column Demo Prompt Grid */}
        <div className="mt-3.5 grid grid-cols-1 gap-2.5 md:grid-cols-3">
          {DEMO_PROMPTS.map((demo) => (
            <button
              key={demo}
              type="button"
              onClick={() => onParseTextChange(demo)}
              title={demo}
              className="group flex items-start justify-between gap-2 rounded-xl border border-white/[0.07] bg-zinc-950/55 px-3 py-2.5 text-left text-xs leading-snug text-zinc-300 transition-all duration-150 ease-out hover:border-teal-500/30 hover:bg-zinc-800/70 hover:text-zinc-50"
            >
              <span className="flex min-w-0 items-start gap-1.5">
                <ChevronRight className="mt-0.5 h-3.5 w-3.5 shrink-0 text-teal-400/80 transition-transform duration-150 ease-out group-hover:translate-x-0.5" />
                <span className="line-clamp-2">{demo}</span>
              </span>
              <ArrowUpRight className="mt-0.5 h-3.5 w-3.5 shrink-0 text-zinc-500 transition-colors duration-150 ease-out group-hover:text-teal-400" />
            </button>
          ))}
        </div>

        {/* Unified Command Composer Box */}
        <div className="mt-3.5 overflow-hidden rounded-xl border border-white/[0.08] bg-zinc-950/80 transition-all duration-150 ease-out focus-within:border-teal-400/60 focus-within:ring-2 focus-within:ring-teal-500/20">
          <label htmlFor="nl-parse-textarea" className="sr-only">
            Natural-language food description
          </label>
          <textarea
            id="nl-parse-textarea"
            rows={2}
            maxLength={2000}
            value={parseText}
            onChange={(e) => onParseTextChange(e.target.value)}
            onKeyDown={(e) => {
              if ((e.ctrlKey || e.metaKey) && e.key === "Enter") {
                e.preventDefault();
                if (!isParsing && trimmedLen >= 3) {
                  onRunParse();
                }
              }
            }}
            placeholder="e.g., Crispy fried banana chips needing 6 months shelf life in India, sensitive to moisture and crushing"
            className="block w-full resize-none border-0 bg-transparent px-3.5 py-2.5 text-sm leading-relaxed text-zinc-100 placeholder:text-zinc-500 focus:outline-none"
          />

          <div className="flex items-center justify-between gap-2 border-t border-white/[0.06] bg-zinc-900/60 px-3.5 py-2">
            <span className="flex items-center gap-2 font-mono text-[11px] tabular-nums text-zinc-500">
              <span>{trimmedLen}/2000 chars</span>
              <kbd className="hidden rounded border border-white/10 bg-zinc-950/80 px-1.5 py-0.5 font-mono text-[10px] text-zinc-400 sm:inline">
                Ctrl+↵
              </kbd>
            </span>
            <button
              type="button"
              disabled={isParsing || trimmedLen < 3}
              onClick={onRunParse}
              className="inline-flex items-center gap-1.5 rounded-lg bg-zinc-100 px-3.5 py-1.5 text-xs font-medium text-zinc-950 shadow-pill transition-all duration-150 ease-out hover:bg-white active:scale-[0.99] disabled:cursor-not-allowed disabled:bg-zinc-800 disabled:text-zinc-500 disabled:shadow-none"
            >
              <Wand2 className="h-3.5 w-3.5" />
              {isParsing ? "Parsing…" : "Parse Description"}
            </button>
          </div>
        </div>

        {/* Graceful 503 / Parse Error Notice */}
        {parseError && (
          <div
            role="status"
            data-testid="parse-error-notice"
            className="mt-3.5 flex animate-fade-in-up items-start gap-2.5 rounded-xl border border-amber-500/25 bg-amber-500/10 p-3.5 text-xs text-amber-200"
          >
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-amber-400" />
            <div className="min-w-0 space-y-0.5">
              <p className="font-semibold text-amber-100">Natural-Language Parser Unavailable</p>
              <p className="leading-relaxed text-amber-200/90">{parseError}</p>
              <p className="pt-0.5 text-[11px] text-amber-300/80">
                Manual structured form entry below remains fully active.
              </p>
            </div>
          </div>
        )}

        {/* Review Parsed Inputs Confirmation Banner */}
        {parseReview && (
          <div
            role="region"
            aria-label="Review Parsed Inputs"
            data-testid="parse-review-banner"
            className="mt-3.5 animate-fade-in-up space-y-2.5 rounded-xl border border-teal-500/25 bg-teal-500/10 p-3.5 text-xs text-teal-100"
          >
            <div className="flex flex-wrap items-center justify-between gap-2">
              <span className="flex items-center gap-1.5 font-semibold text-teal-100">
                <CheckCircle2 className="h-4 w-4 shrink-0 text-teal-400" />
                <span>
                  Review Parsed Inputs{" "}
                  <span className="font-mono text-[11px] font-medium text-teal-300">
                    ({parseReview.matched_preset ? `Preset: ${parseReview.commodity_slug}` : "Custom Food"})
                  </span>
                </span>
              </span>
              <button
                type="button"
                onClick={onDismissParseReview}
                className="rounded-md border border-teal-400/25 bg-zinc-950/75 px-2.5 py-1 text-[11px] font-medium text-teal-100 shadow-pill transition-all duration-150 ease-out hover:border-teal-400/45 hover:bg-zinc-900"
              >
                Confirm &amp; Dismiss
              </button>
            </div>

            <p className="text-[11px] leading-relaxed text-teal-100/85">
              Verify the populated parameters below, then click <strong>Get Recommendation</strong> to execute the deterministic rule engine.
            </p>

            <div className="grid grid-cols-1 gap-2.5 md:grid-cols-2">
              {parseReview.assumptions.length > 0 && (
                <div className="rounded-lg border border-white/[0.07] bg-zinc-950/60 px-3 py-2">
                  <p className="text-[11px] font-semibold uppercase tracking-wider text-teal-300/90">
                    Assumptions Applied
                  </p>
                  <ul className="mt-1 list-disc space-y-0.5 pl-4 text-[11px] text-zinc-200">
                    {parseReview.assumptions.map((a, idx) => (
                      <li key={idx}>{a}</li>
                    ))}
                  </ul>
                </div>
              )}

              {parseReview.missing_fields.length > 0 && (
                <div className="rounded-lg border border-white/[0.07] bg-zinc-950/60 px-3 py-2">
                  <p className="text-[11px] font-semibold uppercase tracking-wider text-teal-300/90">
                    Unstated / Left Null (No Invention)
                  </p>
                  <div className="mt-1.5 flex flex-wrap gap-1">
                    {parseReview.missing_fields.map((mf) => (
                      <span
                        key={mf}
                        className="rounded-md border border-white/10 bg-zinc-900/90 px-1.5 py-0.5 font-mono text-[10px] tabular-nums text-zinc-200"
                      >
                        {mf}
                      </span>
                    ))}
                  </div>
                </div>
              )}
            </div>

            {parseReview.unmapped_notes.length > 0 && (
              <div className="rounded-lg border border-amber-500/25 bg-amber-500/10 px-3 py-2 text-amber-200">
                <p className="text-[11px] font-semibold uppercase tracking-wider text-amber-300">
                  Unmapped Notes
                </p>
                <ul className="mt-1 list-disc space-y-0.5 pl-4 text-[11px]">
                  {parseReview.unmapped_notes.map((n, idx) => (
                    <li key={idx}>{n}</li>
                  ))}
                </ul>
              </div>
            )}
          </div>
        )}
      </section>

      {/* Tier 2: Main Full-Width Card — Engineering Profile & Optimization */}
      <form
        onSubmit={(e) => {
          e.preventDefault();
          onSubmitRecommendation();
        }}
        className="rounded-2xl border border-white/[0.08] bg-zinc-900/75 p-5 shadow-card backdrop-blur-md sm:p-6"
      >
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
          {/* Left Column (7/12): Product & Barrier Profile */}
          <div className="space-y-4 lg:col-span-7 lg:pr-2">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <h2 className="font-display text-sm font-semibold tracking-tight text-zinc-50">
                  Product &amp; Barrier Profile
                </h2>
                {isPresetModified && (
                  <span
                    data-testid="preset-modified-badge"
                    className="rounded-md border border-amber-500/30 bg-amber-500/15 px-1.5 py-0.5 font-mono text-[10px] font-medium text-amber-300"
                  >
                    Modified
                  </span>
                )}
              </div>

              <div className="flex items-center gap-2">
                {isPresetModified && (
                  <button
                    type="button"
                    onClick={onResetToPreset ?? onResetOverrides}
                    className="inline-flex items-center gap-1 rounded-lg border border-white/10 bg-zinc-950/80 px-2.5 py-1 text-[11px] font-medium text-teal-300 transition-all duration-150 ease-out hover:border-teal-400/40 hover:bg-zinc-900 hover:text-teal-200"
                  >
                    <RotateCcw className="h-3 w-3" />
                    Reset to preset
                  </button>
                )}
                <span className="whitespace-nowrap font-mono text-[11px] tabular-nums text-zinc-400">
                  {mode === "preset" ? `${commodities.length} presets` : "custom spec"}
                </span>
              </div>
            </div>

            {/* Segmented Mode Switcher */}
            <div
              role="group"
              aria-label="Food input mode"
              className="grid grid-cols-2 gap-1 rounded-xl border border-white/[0.07] bg-zinc-950/70 p-1"
            >
              <button
                type="button"
                onClick={() => onModeChange("preset")}
                className={`whitespace-nowrap rounded-lg px-3 py-1.5 text-xs font-medium transition-all duration-150 ease-out ${
                  mode === "preset"
                    ? "border border-white/10 bg-zinc-800 text-zinc-50 shadow-pill"
                    : "border border-transparent text-zinc-400 hover:text-zinc-200"
                }`}
              >
                Seeded Preset
              </button>
              <button
                type="button"
                onClick={() => onModeChange("custom")}
                className={`whitespace-nowrap rounded-lg px-3 py-1.5 text-xs font-medium transition-all duration-150 ease-out ${
                  mode === "custom"
                    ? "border border-white/10 bg-zinc-800 text-zinc-50 shadow-pill"
                    : "border border-transparent text-zinc-400 hover:text-zinc-200"
                }`}
              >
                Custom Food
              </button>
            </div>

            {mode === "preset" ? (
              <div className="space-y-4">
                <div>
                  <label htmlFor="preset-select" className="mb-1.5 block text-xs font-medium text-zinc-300">
                    Food Commodity Preset
                  </label>
                  <select
                    id="preset-select"
                    value={selectedSlug}
                    onChange={(e) => onSelectSlug(e.target.value)}
                    className="w-full rounded-lg border border-white/[0.08] bg-zinc-950/80 px-3 py-2.5 text-sm text-zinc-100 transition-all duration-150 ease-out focus:border-teal-400/60 focus:outline-none focus:ring-2 focus:ring-teal-500/20"
                  >
                    {commodities.map((c) => (
                      <option key={c.slug} value={c.slug}>
                        {c.name} ({formatPhysicalState(c.physical_state)} · {titleCaseToken(c.category)})
                      </option>
                    ))}
                  </select>
                </div>

                {selectedDetail && (
                  <div className="rounded-xl border border-white/[0.06] bg-zinc-950/55 p-4">
                    <div className="flex items-center justify-between gap-2 border-b border-white/[0.06] pb-2.5">
                      <span className="text-[11px] font-semibold uppercase tracking-wider text-zinc-400">
                        Preset Baseline Specs
                      </span>
                      <span className="rounded border border-white/[0.08] bg-zinc-900/80 px-1.5 py-0.5 font-mono text-[10px] tabular-nums text-zinc-400">
                        {selectedDetail.slug}
                      </span>
                    </div>

                    <div className="mt-3 grid grid-cols-2 gap-x-5 gap-y-2.5 text-xs sm:grid-cols-4">
                      <div>
                        <span className="block text-[10px] uppercase tracking-wider text-zinc-500">State</span>
                        <span className="font-mono font-medium tabular-nums text-zinc-100">
                          {formatPhysicalState(selectedDetail.physical_state)}
                        </span>
                      </div>
                      <div>
                        <span className="flex items-center gap-1 text-[10px] uppercase tracking-wider text-zinc-500">
                          <span>a_w</span>
                          <InfoTooltip term="Water Activity (aw)" definition={GLOSSARY.AW} />
                        </span>
                        <span className="font-mono font-medium tabular-nums text-zinc-100">
                          {selectedDetail.water_activity ?? "—"}
                        </span>
                      </div>
                      <div>
                        <span className="block text-[10px] uppercase tracking-wider text-zinc-500">Moisture</span>
                        <span className="font-mono font-medium tabular-nums text-zinc-100">
                          {selectedDetail.moisture_pct != null ? `${selectedDetail.moisture_pct}%` : "—"}
                        </span>
                      </div>
                      <div>
                        <span className="block text-[10px] uppercase tracking-wider text-zinc-500">Fat</span>
                        <span className="font-mono font-medium tabular-nums text-zinc-100">
                          {selectedDetail.fat_pct != null ? `${selectedDetail.fat_pct}%` : "—"}
                        </span>
                      </div>
                      <div>
                        <span className="flex items-center gap-1 text-[10px] uppercase tracking-wider text-zinc-500">
                          <span>pH</span>
                          {selectedDetail.ph_min == null && (
                            <InfoTooltip term="pH Unverified" definition={GLOSSARY.PH_UNVERIFIED} align="left" />
                          )}
                        </span>
                        <span className="font-mono font-medium tabular-nums text-zinc-100">
                          {selectedDetail.ph_min != null
                            ? `${selectedDetail.ph_min}–${selectedDetail.ph_max}`
                            : "Unverified"}
                        </span>
                      </div>
                      <div>
                        <span className="block text-[10px] uppercase tracking-wider text-zinc-500">Crush (R11)</span>
                        <span className="font-mono font-medium tabular-nums text-zinc-100">
                          {selectedDetail.sensitivities.crush_sensitive ? "Yes" : "No"}
                        </span>
                      </div>
                      <div>
                        <span className="flex items-center gap-1 text-[10px] uppercase tracking-wider text-zinc-500">
                          <span>OTR req</span>
                          <InfoTooltip term="OTR" definition={GLOSSARY.OTR} />
                        </span>
                        <span className="font-mono font-medium tabular-nums text-teal-300">
                          {selectedDetail.req_otr_min != null
                            ? `${selectedDetail.req_otr_min}–${selectedDetail.req_otr_max}`
                            : selectedDetail.req_otr_max != null
                              ? `≤ ${selectedDetail.req_otr_max}`
                              : "—"}
                        </span>
                      </div>
                      <div>
                        <span className="flex items-center gap-1 text-[10px] uppercase tracking-wider text-zinc-500">
                          <span>WVTR max</span>
                          <InfoTooltip term="WVTR" definition={GLOSSARY.WVTR} align="right" />
                        </span>
                        <span className="font-mono font-medium tabular-nums text-teal-300">
                          {selectedDetail.req_wvtr_max != null ? `≤ ${selectedDetail.req_wvtr_max}` : "—"}
                        </span>
                      </div>
                    </div>
                  </div>
                )}

                {/* Collapsible Sparse Preset Overrides */}
                <details
                  className="group rounded-xl border border-white/[0.06] bg-zinc-950/55 p-3.5 transition-colors duration-150 ease-out"
                  open={hasOverrides}
                >
                  <summary className="flex cursor-pointer list-none items-center justify-between gap-2 text-xs font-medium text-zinc-200 [&::-webkit-details-marker]:hidden">
                    <span className="flex items-center gap-1.5">
                      <ChevronRight className="h-3.5 w-3.5 text-zinc-500 transition-transform duration-150 ease-out group-open:rotate-90" />
                      <span>Optional Preset Overrides</span>
                      {hasOverrides && (
                        <span className="rounded-md border border-amber-500/25 bg-amber-500/10 px-1.5 py-0.5 font-mono text-[10px] tabular-nums text-amber-200">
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
                        className="inline-flex items-center gap-1 rounded-md px-1.5 py-0.5 text-[11px] font-medium text-teal-400 transition-colors duration-150 ease-out hover:bg-teal-500/10 hover:text-teal-300"
                      >
                        <RotateCcw className="h-3 w-3" />
                        Reset
                      </button>
                    )}
                  </summary>

                  <div className="mt-3.5 grid grid-cols-1 gap-3.5 sm:grid-cols-2">
                    <div>
                      <label htmlFor="ov-physical-state" className="mb-1 block text-xs font-medium text-zinc-300">
                        Physical State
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
                        className={SELECT_CLASS}
                      >
                        <option value="">(Preset default)</option>
                        <option value="solid">Solid</option>
                        <option value="liquid">Liquid</option>
                        <option value="powder">Powder</option>
                        <option value="semi_solid">Semi-Solid</option>
                      </select>
                    </div>

                    <div>
                      <label htmlFor="ov-crush" className="mb-1 block text-xs font-medium text-zinc-300">
                        Crush Sensitive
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
                        className={SELECT_CLASS}
                      >
                        <option value="">(Preset default)</option>
                        <option value="true">Yes (veto vacuum)</option>
                        <option value="false">No</option>
                      </select>
                    </div>

                    <div>
                      <div className="mb-1 flex items-center gap-1.5">
                        <label htmlFor="ov-otr-max" className="text-xs font-medium text-zinc-300">
                          Max OTR
                        </label>
                        <InfoTooltip term="OTR" definition={GLOSSARY.OTR} align="left" />
                      </div>
                      <div className="relative">
                        <input
                          id="ov-otr-max"
                          type="number"
                          step="any"
                          min="0"
                          placeholder="Preset"
                          value={overrides.req_otr_max ?? ""}
                          onChange={(e) =>
                            onOverridesChange({
                              ...overrides,
                              req_otr_max: parseOptionalFloat(e.target.value),
                            })
                          }
                          className={`${NUMERIC_INPUT_CLASS} pr-16`}
                        />
                        <span className="pointer-events-none absolute inset-y-0 right-2.5 flex items-center font-mono text-[10px] tabular-nums text-zinc-500">
                          cc/m²·d
                        </span>
                      </div>
                    </div>

                    <div>
                      <div className="mb-1 flex items-center gap-1.5">
                        <label htmlFor="ov-wvtr-max" className="text-xs font-medium text-zinc-300">
                          Max WVTR
                        </label>
                        <InfoTooltip term="WVTR" definition={GLOSSARY.WVTR} />
                      </div>
                      <div className="relative">
                        <input
                          id="ov-wvtr-max"
                          type="number"
                          step="any"
                          min="0"
                          placeholder="Preset"
                          value={overrides.req_wvtr_max ?? ""}
                          onChange={(e) =>
                            onOverridesChange({
                              ...overrides,
                              req_wvtr_max: parseOptionalFloat(e.target.value),
                            })
                          }
                          className={`${NUMERIC_INPUT_CLASS} pr-14`}
                        />
                        <span className="pointer-events-none absolute inset-y-0 right-2.5 flex items-center font-mono text-[10px] tabular-nums text-zinc-500">
                          g/m²·d
                        </span>
                      </div>
                    </div>
                  </div>

                  {stateOverridden && (
                    <p className="mt-3 animate-fade-in-up rounded-lg border border-amber-500/25 bg-amber-500/10 px-3 py-2 text-[11px] leading-relaxed text-amber-200">
                      Overriding <strong>physical_state</strong> drops positive preset pairings to{" "}
                      <code className="font-mono text-amber-100">inferred</code> while keeping{" "}
                      <code className="font-mono text-amber-100">unsuitable</code> vetoes active.
                    </p>
                  )}
                </details>
              </div>
            ) : (
              /* Custom Food Form */
              <div className="space-y-3.5">
                <div className="grid grid-cols-1 gap-3.5 sm:grid-cols-2">
                  <div className="sm:col-span-2">
                    <label htmlFor="cf-name" className="mb-1 block text-xs font-medium text-zinc-300">
                      Custom Product Name
                    </label>
                    <input
                      id="cf-name"
                      type="text"
                      placeholder="e.g., Crispy fried banana chips"
                      value={customFood.name ?? ""}
                      onChange={(e) => onCustomFoodChange({ ...customFood, name: e.target.value })}
                      className="w-full rounded-lg border border-white/[0.08] bg-zinc-950/80 px-3 py-2 text-sm text-zinc-100 placeholder:text-zinc-500 transition-all duration-150 ease-out focus:border-teal-400/60 focus:outline-none focus:ring-2 focus:ring-teal-500/20"
                    />
                  </div>

                  <div>
                    <label htmlFor="cf-state" className="mb-1 block text-xs font-medium text-zinc-300">
                      Physical State <span className="text-teal-400">*</span>
                    </label>
                    <select
                      id="cf-state"
                      value={customFood.physical_state}
                      onChange={(e) =>
                        onCustomFoodChange({ ...customFood, physical_state: e.target.value as PhysicalState })
                      }
                      className={SELECT_CLASS}
                    >
                      <option value="solid">Solid</option>
                      <option value="liquid">Liquid</option>
                      <option value="powder">Powder</option>
                      <option value="semi_solid">Semi-Solid</option>
                    </select>
                  </div>

                  <div>
                    <label htmlFor="cf-category" className="mb-1 block text-xs font-medium text-zinc-300">
                      Food Category
                    </label>
                    <select
                      id="cf-category"
                      value={customFood.category ?? ""}
                      onChange={(e) =>
                        onCustomFoodChange({ ...customFood, category: e.target.value || null })
                      }
                      className={SELECT_CLASS}
                    >
                      <option value="">General / Unspecified</option>
                      <option value="snack">Snack</option>
                      <option value="fresh_produce">Fresh Produce (Breathable)</option>
                      <option value="dairy">Dairy</option>
                      <option value="meat">Meat</option>
                      <option value="bakery">Bakery</option>
                      <option value="beverage">Beverage</option>
                      <option value="dry_powder">Dry Powder</option>
                    </select>
                  </div>

                  <div>
                    <label htmlFor="cf-ox" className="mb-1 block text-xs font-medium text-zinc-300">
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
                      className={SELECT_CLASS}
                    >
                      <option value="low">Low</option>
                      <option value="medium">Medium</option>
                      <option value="high">High</option>
                    </select>
                  </div>

                  <div>
                    <label htmlFor="cf-moist" className="mb-1 block text-xs font-medium text-zinc-300">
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
                      className={SELECT_CLASS}
                    >
                      <option value="low">Low</option>
                      <option value="medium">Medium</option>
                      <option value="high">High</option>
                    </select>
                  </div>

                  <div>
                    <label htmlFor="cf-light" className="mb-1 block text-xs font-medium text-zinc-300">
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
                      className={SELECT_CLASS}
                    >
                      <option value="low">Low</option>
                      <option value="medium">Medium</option>
                      <option value="high">High</option>
                    </select>
                  </div>

                  <div className="flex items-end">
                    <label className="flex w-full cursor-pointer items-center justify-between gap-2 rounded-lg border border-white/[0.08] bg-zinc-950/60 px-3 py-2 text-xs font-medium text-zinc-200 transition-all duration-150 ease-out hover:border-teal-500/30 hover:bg-zinc-900/70">
                      <span>Crush Sensitive (R11)</span>
                      <input
                        type="checkbox"
                        checked={customFood.crush_sensitive}
                        onChange={(e) =>
                          onCustomFoodChange({ ...customFood, crush_sensitive: e.target.checked })
                        }
                        className="h-4 w-4 rounded border-zinc-700 bg-zinc-900 accent-teal-400 focus:ring-teal-500/20"
                      />
                    </label>
                  </div>
                </div>

                {/* Collapsible Advanced Lab & Barrier Targets */}
                <details
                  className="group rounded-xl border border-white/[0.06] bg-zinc-950/55 p-3.5 transition-colors duration-150 ease-out"
                  open={hasCustomLabSpecs}
                >
                  <summary className="flex cursor-pointer list-none items-center justify-between gap-2 text-xs font-medium text-zinc-200 [&::-webkit-details-marker]:hidden">
                    <span className="flex items-center gap-1.5">
                      <ChevronRight className="h-3.5 w-3.5 text-zinc-500 transition-transform duration-150 ease-out group-open:rotate-90" />
                      <span>Advanced Lab &amp; Explicit Barrier Targets (Optional)</span>
                    </span>
                    <span className="font-mono text-[10px] text-zinc-500">
                      {hasCustomLabSpecs ? "configured" : "derived if blank"}
                    </span>
                  </summary>

                  <div className="mt-3.5 grid grid-cols-1 gap-3.5 sm:grid-cols-2">
                    <div>
                      <div className="mb-1 flex items-center gap-1.5">
                        <label htmlFor="cf-aw" className="text-xs font-medium text-zinc-300">
                          Water Activity
                        </label>
                        <InfoTooltip term="Water Activity (aw)" definition={GLOSSARY.AW} align="left" />
                      </div>
                      <div className="relative">
                        <input
                          id="cf-aw"
                          type="number"
                          step="0.01"
                          min="0"
                          max="1"
                          placeholder="Optional"
                          value={customFood.water_activity ?? ""}
                          onChange={(e) =>
                            onCustomFoodChange({
                              ...customFood,
                              water_activity: parseOptionalFloat(e.target.value),
                            })
                          }
                          className={`${NUMERIC_INPUT_CLASS} pr-12`}
                        />
                        <span className="pointer-events-none absolute inset-y-0 right-2.5 flex items-center font-mono text-[10px] tabular-nums text-zinc-500">
                          0–1 a_w
                        </span>
                      </div>
                    </div>

                    <div>
                      <label htmlFor="cf-ph" className="mb-1 block text-xs font-medium text-zinc-300">
                        Max pH
                      </label>
                      <div className="relative">
                        <input
                          id="cf-ph"
                          type="number"
                          step="0.1"
                          min="0"
                          max="14"
                          placeholder="Optional"
                          value={customFood.ph_max ?? ""}
                          onChange={(e) =>
                            onCustomFoodChange({
                              ...customFood,
                              ph_max: parseOptionalFloat(e.target.value),
                            })
                          }
                          className={`${NUMERIC_INPUT_CLASS} pr-10`}
                        />
                        <span className="pointer-events-none absolute inset-y-0 right-2.5 flex items-center font-mono text-[10px] tabular-nums text-zinc-500">
                          pH
                        </span>
                      </div>
                    </div>

                    <div>
                      <div className="mb-1 flex items-center gap-1.5">
                        <label htmlFor="cf-otr" className="text-xs font-medium text-zinc-300">
                          Explicit Max OTR
                        </label>
                        <InfoTooltip term="OTR" definition={GLOSSARY.OTR} align="left" />
                      </div>
                      <div className="relative">
                        <input
                          id="cf-otr"
                          type="number"
                          step="any"
                          min="0"
                          placeholder="Derived"
                          value={customFood.req_otr_max ?? ""}
                          onChange={(e) =>
                            onCustomFoodChange({
                              ...customFood,
                              req_otr_max: parseOptionalFloat(e.target.value),
                            })
                          }
                          className={`${NUMERIC_INPUT_CLASS} pr-16`}
                        />
                        <span className="pointer-events-none absolute inset-y-0 right-2.5 flex items-center font-mono text-[10px] tabular-nums text-zinc-500">
                          cc/m²·d
                        </span>
                      </div>
                    </div>

                    <div>
                      <div className="mb-1 flex items-center gap-1.5">
                        <label htmlFor="cf-wvtr" className="text-xs font-medium text-zinc-300">
                          Explicit Max WVTR
                        </label>
                        <InfoTooltip term="WVTR" definition={GLOSSARY.WVTR} />
                      </div>
                      <div className="relative">
                        <input
                          id="cf-wvtr"
                          type="number"
                          step="any"
                          min="0"
                          placeholder="Derived"
                          value={customFood.req_wvtr_max ?? ""}
                          onChange={(e) =>
                            onCustomFoodChange({
                              ...customFood,
                              req_wvtr_max: parseOptionalFloat(e.target.value),
                            })
                          }
                          className={`${NUMERIC_INPUT_CLASS} pr-14`}
                        />
                        <span className="pointer-events-none absolute inset-y-0 right-2.5 flex items-center font-mono text-[10px] tabular-nums text-zinc-500">
                          g/m²·d
                        </span>
                      </div>
                    </div>
                  </div>
                </details>
              </div>
            )}
          </div>

          {/* Right Column (5/12): Storage, Priorities & Anchored Submit */}
          <div className="flex flex-col justify-between space-y-5 border-t border-white/[0.07] pt-5 lg:col-span-5 lg:border-l lg:border-t-0 lg:pl-6 lg:pt-0">
            <div className="divide-y divide-white/[0.07]">
              {/* Storage, Distribution & Jurisdiction */}
              <div className="pb-5">
                <h3 className="mb-3 text-[11px] font-semibold uppercase tracking-wider text-zinc-400">
                  Storage, Distribution &amp; Jurisdiction
                </h3>

                <div className="grid grid-cols-1 gap-3.5 sm:grid-cols-2">
                  <div>
                    <label htmlFor="st-type" className="mb-1 block text-xs font-medium text-zinc-300">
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
                      className={SELECT_CLASS}
                    >
                      <option value="">(Preset / ambient default)</option>
                      <option value="ambient">Ambient</option>
                      <option value="chilled">Chilled</option>
                      <option value="frozen">Frozen</option>
                    </select>
                  </div>

                  <div>
                    <label htmlFor="st-temp" className="mb-1 block text-xs font-medium text-zinc-300">
                      Storage Temp
                    </label>
                    <div className="relative">
                      <input
                        id="st-temp"
                        type="number"
                        step="0.5"
                        placeholder="Default"
                        value={storage.temp_c ?? ""}
                        onChange={(e) =>
                          onStorageChange({ ...storage, temp_c: parseOptionalFloat(e.target.value) })
                        }
                        className={`${NUMERIC_INPUT_CLASS} pr-9`}
                      />
                      <span className="pointer-events-none absolute inset-y-0 right-2.5 flex items-center font-mono text-[11px] tabular-nums text-zinc-500">
                        °C
                      </span>
                    </div>
                  </div>

                  <div>
                    <label htmlFor="st-days" className="mb-1 block text-xs font-medium text-zinc-300">
                      Target Shelf Life
                    </label>
                    <div className="relative">
                      <input
                        id="st-days"
                        type="number"
                        min="1"
                        step="1"
                        placeholder="Default"
                        value={storage.shelf_life_days ?? ""}
                        onChange={(e) =>
                          onStorageChange({
                            ...storage,
                            shelf_life_days: parseOptionalInt(e.target.value),
                          })
                        }
                        className={`${NUMERIC_INPUT_CLASS} pr-12`}
                      />
                      <span className="pointer-events-none absolute inset-y-0 right-2.5 flex items-center font-mono text-[10px] tabular-nums text-zinc-500">
                        days
                      </span>
                    </div>
                  </div>

                  <div>
                    <label htmlFor="tr-stress" className="mb-1 block text-xs font-medium text-zinc-300">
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
                      className={SELECT_CLASS}
                    >
                      <option value="low">Low</option>
                      <option value="medium">Medium</option>
                      <option value="high">High (R08 puncture gate)</option>
                    </select>
                  </div>

                  <div>
                    <label htmlFor="tr-refrig" className="mb-1 block text-xs font-medium text-zinc-300">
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
                      className={SELECT_CLASS}
                    >
                      <option value="">Matches storage</option>
                      <option value="true">Yes (cold chain kept)</option>
                      <option value="false">No (ambient transit)</option>
                    </select>
                  </div>

                  <div>
                    <span className="mb-1 block text-xs font-medium text-zinc-300">
                      Regulatory Jurisdiction
                    </span>
                    <div
                      role="group"
                      aria-label="Regulatory Jurisdiction"
                      className="grid grid-cols-2 gap-1 rounded-xl border border-white/[0.07] bg-zinc-950/70 p-1"
                    >
                      <button
                        type="button"
                        onClick={() => onJurisdictionChange("FSSAI")}
                        aria-pressed={jurisdiction === "FSSAI"}
                        className={`whitespace-nowrap rounded-lg px-2 py-1 text-xs font-medium transition-all duration-150 ease-out ${
                          jurisdiction === "FSSAI"
                            ? "border border-white/10 bg-zinc-800 text-zinc-50 shadow-pill"
                            : "border border-transparent text-zinc-400 hover:text-zinc-200"
                        }`}
                      >
                        FSSAI
                      </button>
                      <button
                        type="button"
                        onClick={() => onJurisdictionChange("FDA")}
                        aria-pressed={jurisdiction === "FDA"}
                        className={`whitespace-nowrap rounded-lg px-2 py-1 text-xs font-medium transition-all duration-150 ease-out ${
                          jurisdiction === "FDA"
                            ? "border border-white/10 bg-zinc-800 text-zinc-50 shadow-pill"
                            : "border border-transparent text-zinc-400 hover:text-zinc-200"
                        }`}
                      >
                        FDA
                      </button>
                    </div>
                  </div>
                </div>
              </div>

              {/* Priority Weights + One-Click Presets */}
              <div className="pt-5">
                <div className="mb-2.5 flex items-center justify-between gap-2">
                  <h3 className="text-[11px] font-semibold uppercase tracking-wider text-zinc-400">
                    Priority Weights
                  </h3>
                  <span
                    data-testid="priority-weights-summary"
                    className="whitespace-nowrap rounded-md border border-white/[0.08] bg-zinc-950/75 px-2 py-0.5 font-mono text-[11px] tabular-nums text-zinc-300"
                  >
                    {pctProt}% / {pctCost}% / {pctSust}%
                  </span>
                </div>

                {/* One-Click Priority Weight Presets */}
                <div
                  role="group"
                  aria-label="Priority weight presets"
                  className="mb-3.5 grid grid-cols-2 gap-1.5 sm:grid-cols-4"
                >
                  {PRIORITY_PRESETS.map((preset) => {
                    const isActive =
                      pctProt === preset.pcts[0] &&
                      pctCost === preset.pcts[1] &&
                      pctSust === preset.pcts[2];
                    return (
                      <button
                        key={preset.label}
                        type="button"
                        aria-pressed={isActive}
                        onClick={() => onPrioritiesChange({ ...preset.weights })}
                        className={`whitespace-nowrap rounded-lg border px-2 py-1 text-[11px] font-medium transition-all duration-150 ease-out ${
                          isActive
                            ? "border-teal-400/50 bg-teal-500/15 text-teal-200 shadow-pill"
                            : "border-white/[0.08] bg-zinc-950/70 text-zinc-400 hover:border-white/20 hover:text-zinc-200"
                        }`}
                      >
                        {preset.label}
                      </button>
                    );
                  })}
                </div>

                <div className="space-y-3">
                  <div>
                    <div className="mb-1 flex items-center justify-between">
                      <label htmlFor="w-prot" className="text-xs font-medium text-zinc-300">
                        Barrier &amp; Shelf-Life Protection
                      </label>
                      <span className="w-10 text-right font-mono text-xs font-medium tabular-nums text-zinc-100">
                        {pctProt}%
                      </span>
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
                      className="engineering-slider w-full accent-teal-400 transition-all duration-150 ease-out"
                    />
                  </div>

                  <div>
                    <div className="mb-1 flex items-center justify-between">
                      <label htmlFor="w-cost" className="text-xs font-medium text-zinc-300">
                        Cost Efficiency
                      </label>
                      <span className="w-10 text-right font-mono text-xs font-medium tabular-nums text-zinc-100">
                        {pctCost}%
                      </span>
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
                      className="engineering-slider w-full accent-teal-400 transition-all duration-150 ease-out"
                    />
                  </div>

                  <div>
                    <div className="mb-1 flex items-center justify-between">
                      <label htmlFor="w-sust" className="text-xs font-medium text-zinc-300">
                        Sustainability &amp; Recyclability
                      </label>
                      <span className="w-10 text-right font-mono text-xs font-medium tabular-nums text-zinc-100">
                        {pctSust}%
                      </span>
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
                      className="engineering-slider w-full accent-teal-400 transition-all duration-150 ease-out"
                    />
                  </div>
                </div>
              </div>
            </div>

            {/* Anchored AI Grounded Explanation & Primary CTA */}
            <div className="space-y-3.5 border-t border-white/[0.07] pt-5">
              <label className="flex cursor-pointer items-center justify-between gap-3 rounded-xl border border-white/[0.06] bg-zinc-950/55 px-3.5 py-2.5 transition-all duration-150 ease-out hover:border-white/15 hover:bg-zinc-950/80">
                <span className="min-w-0">
                  <span className="flex items-center gap-1.5 text-xs font-medium text-zinc-100">
                    <Sparkles className="h-3.5 w-3.5 shrink-0 text-teal-400" />
                    AI Grounded Explanation
                  </span>
                  <span className="mt-0.5 block text-[11px] text-zinc-400">
                    Two-phase progressive citation rationale (never alters engine rank)
                  </span>
                </span>

                <span className="relative inline-flex shrink-0 items-center">
                  <input
                    type="checkbox"
                    checked={explain}
                    onChange={(e) => onExplainChange(e.target.checked)}
                    aria-label="AI Grounded Explanation"
                    className="peer sr-only"
                  />
                  <span
                    aria-hidden="true"
                    className={`inline-flex h-5 w-9 items-center rounded-full p-0.5 transition-all duration-150 ease-out peer-focus-visible:ring-2 peer-focus-visible:ring-teal-400/40 ${
                      explain
                        ? "bg-teal-400 shadow-[0_0_12px_rgba(45,212,191,0.35)]"
                        : "bg-zinc-800 ring-1 ring-inset ring-white/10"
                    }`}
                  >
                    <span
                      className={`h-4 w-4 rounded-full shadow-sm transition-transform duration-150 ease-out ${
                        explain ? "translate-x-4 bg-zinc-950" : "translate-x-0 bg-zinc-400"
                      }`}
                    />
                  </span>
                </span>
              </label>

              {isStale && (
                <div className="animate-fade-in-up rounded-xl border border-amber-500/25 bg-amber-500/10 px-3 py-2 text-center text-[11px] font-medium text-amber-200">
                  Inputs changed since last evaluation — click <strong>Get Recommendation</strong> to refresh.
                </div>
              )}

              <button
                type="submit"
                disabled={isSubmitting}
                className="inline-flex w-full items-center justify-center gap-2 rounded-xl bg-teal-400 px-4 py-2.5 text-sm font-semibold text-zinc-950 shadow-glow-teal transition-all duration-150 ease-out hover:bg-teal-300 active:scale-[0.99] disabled:cursor-not-allowed disabled:opacity-50 disabled:shadow-none"
              >
                <span>{isSubmitting ? "Evaluating Constraints & Citations…" : "Get Recommendation"}</span>
                {!isSubmitting && <ArrowRight className="h-4 w-4 text-zinc-950" />}
              </button>
            </div>
          </div>
        </div>
      </form>
    </div>
  );
}
