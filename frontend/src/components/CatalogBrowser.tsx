import { useEffect, useState } from "react";
import {
  AlertTriangle,
  ArrowRight,
  BookOpen,
  Layers,
  Package,
  RefreshCw,
  Search,
  ShieldCheck,
  X,
} from "lucide-react";
import type {
  CommodityDetail,
  CommodityListItem,
  FormatType,
  PhysicalState,
  SensitivityLevel,
  StructureDetail,
  StructureListItem,
} from "../types/api";
import {
  formatFormatType,
  formatLayerRole,
  formatMechanicalRating,
  formatPhysicalState,
  titleCaseToken,
} from "../utils/formatters";

interface CatalogBrowserProps {
  commodities: CommodityListItem[];
  structuresByFilterKey: Record<string, StructureListItem[]>;
  loadingStructures: boolean;
  catalogError: string | null;
  onEnsureStructuresFilter: (formatType: FormatType | "", physicalState: PhysicalState | "") => void;
  onRefreshCatalog: () => void;
  onInspectStructure: (code: string) => Promise<StructureDetail | null>;
  onInspectCommodity: (slug: string) => Promise<CommodityDetail | null>;
  onEvaluateCommodity?: (slug: string) => void;
}

type LayerTone = "outer" | "barrier" | "sealant";

function layerTone(material: string, fn: string, isLast: boolean): LayerTone {
  if (isLast) return "sealant";
  const key = `${material} ${fn}`.toLowerCase();
  if (/(barrier|foil|evoh|met|\bal\b|alox|siox|\bpa\b|gas|light)/.test(key)) return "barrier";
  return "outer";
}

const LAYER_TONE_CLASSES: Record<LayerTone, string> = {
  outer: "border-white/10 bg-zinc-800/90",
  barrier: "border-teal-500/30 bg-teal-950/70",
  sealant: "border-sky-500/30 bg-sky-950/60",
};

const MICRO_HEADER = "text-[11px] font-semibold uppercase tracking-wider text-zinc-500";

function sustainabilityGrade(score: number): string {
  if (score >= 80) return "A";
  if (score >= 65) return "B";
  if (score >= 50) return "C";
  if (score >= 35) return "D";
  return "E";
}

function sensitivityPillClasses(level: SensitivityLevel): string {
  switch (level) {
    case "high":
      return "border-rose-500/25 bg-rose-500/[0.12] text-rose-300";
    case "medium":
      return "border-amber-500/30 bg-amber-500/15 text-amber-300";
    case "low":
      return "border-white/10 bg-zinc-800/80 text-zinc-300";
  }
}

function regulatoryDescriptor(code: string): string {
  if (code === "FSSAI") return "FSSAI Packaging Regulations 2018 (Schedules II–IV)";
  if (code === "FDA") return "FDA 21 CFR Part 177 Food-Contact Polymers";
  return code;
}

export function CatalogBrowser({
  commodities,
  structuresByFilterKey,
  loadingStructures,
  catalogError,
  onEnsureStructuresFilter,
  onRefreshCatalog,
  onInspectStructure,
  onInspectCommodity,
  onEvaluateCommodity,
}: CatalogBrowserProps) {
  const [subTab, setSubTab] = useState<"structures" | "commodities">("structures");
  const [formatFilter, setFormatFilter] = useState<FormatType | "">("");
  const [stateFilter, setStateFilter] = useState<PhysicalState | "">("");
  const [categoryFilter, setCategoryFilter] = useState<string>("");
  const [searchQuery, setSearchQuery] = useState("");
  const [detailError, setDetailError] = useState<string | null>(null);

  const [selectedStructure, setSelectedStructure] = useState<StructureDetail | null>(null);
  const [selectedCommodity, setSelectedCommodity] = useState<CommodityDetail | null>(null);

  const filterKey = `${formatFilter}|${stateFilter}`;
  const exactCached = structuresByFilterKey[filterKey];
  const baseAll = structuresByFilterKey["|"];

  useEffect(() => {
    if (!exactCached) {
      onEnsureStructuresFilter(formatFilter, stateFilter);
    }
  }, [exactCached, formatFilter, stateFilter, onEnsureStructuresFilter]);

  useEffect(() => {
    if (!selectedStructure && !selectedCommodity) return;
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        setSelectedStructure(null);
        setSelectedCommodity(null);
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [selectedStructure, selectedCommodity]);

  // Instant zero-flicker derivation: use exact filter cache when ready, else filter cached full list client-side
  const activeStructures: StructureListItem[] =
    exactCached ??
    (baseAll
      ? baseAll.filter(
          (s) =>
            (!formatFilter || s.format_type === formatFilter) &&
            (!stateFilter || s.compatible_states.includes(stateFilter)),
        )
      : []);

  const filteredStructures = activeStructures.filter((s) => {
    if (!searchQuery.trim()) return true;
    const q = searchQuery.toLowerCase();
    return s.code.toLowerCase().includes(q) || s.name.toLowerCase().includes(q);
  });

  const commodityCategories = Array.from(new Set(commodities.map((c) => c.category))).sort();

  const filteredCommodities = commodities.filter((c) => {
    if (categoryFilter && c.category !== categoryFilter) return false;
    if (!searchQuery.trim()) return true;
    const q = searchQuery.toLowerCase();
    return (
      c.name.toLowerCase().includes(q) ||
      c.slug.toLowerCase().includes(q) ||
      c.category.toLowerCase().includes(q)
    );
  });

  async function handleInspectStructure(code: string) {
    setDetailError(null);
    setSelectedCommodity(null);
    const detail = await onInspectStructure(code);
    if (detail) {
      setSelectedStructure(detail);
    } else {
      setDetailError(`Failed to load structure details for ${code}`);
    }
  }

  async function handleInspectCommodity(slug: string) {
    setDetailError(null);
    setSelectedStructure(null);
    const detail = await onInspectCommodity(slug);
    if (detail) {
      setSelectedCommodity(detail);
    } else {
      setDetailError(`Failed to load commodity details for ${slug}`);
    }
  }

  const displayError = detailError || catalogError;

  return (
    <div className="space-y-4">
      {/* Header & Filter Control Bar */}
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-white/[0.08] bg-zinc-900/75 p-4 shadow-card backdrop-blur-md sm:p-5">
        <div className="flex flex-wrap items-center gap-2.5">
          <div
            role="tablist"
            aria-label="Catalog entity type"
            className="inline-flex rounded-xl border border-white/[0.07] bg-zinc-950/75 p-1 text-xs"
          >
            <button
              type="button"
              role="tab"
              aria-selected={subTab === "structures"}
              onClick={() => setSubTab("structures")}
              className={`inline-flex items-center gap-1.5 whitespace-nowrap rounded-lg px-3 py-1.5 font-medium transition-all duration-150 ease-out ${
                subTab === "structures"
                  ? "border border-white/10 bg-zinc-800 text-zinc-50 shadow-pill"
                  : "border border-transparent text-zinc-400 hover:text-zinc-200"
              }`}
            >
              <Layers className="h-3.5 w-3.5 text-teal-400" />
              <span>
                Packaging Structures{" "}
                <span className="font-mono tabular-nums">({activeStructures.length})</span>
              </span>
            </button>
            <button
              type="button"
              role="tab"
              aria-selected={subTab === "commodities"}
              onClick={() => setSubTab("commodities")}
              className={`inline-flex items-center gap-1.5 whitespace-nowrap rounded-lg px-3 py-1.5 font-medium transition-all duration-150 ease-out ${
                subTab === "commodities"
                  ? "border border-white/10 bg-zinc-800 text-zinc-50 shadow-pill"
                  : "border border-transparent text-zinc-400 hover:text-zinc-200"
              }`}
            >
              <Package className="h-3.5 w-3.5 text-teal-400" />
              <span>
                Food Commodities{" "}
                <span className="font-mono tabular-nums">({commodities.length})</span>
              </span>
            </button>
          </div>

          <button
            type="button"
            onClick={onRefreshCatalog}
            data-testid="refresh-catalog-btn"
            title="Refresh catalog from server"
            className="inline-flex items-center gap-1.5 whitespace-nowrap rounded-xl border border-white/[0.08] bg-zinc-950/75 px-3 py-1.5 text-xs font-medium text-zinc-300 transition-all duration-150 ease-out hover:border-white/15 hover:bg-zinc-800/80 hover:text-zinc-50"
          >
            <RefreshCw className={`h-3.5 w-3.5 text-zinc-400 ${loadingStructures ? "animate-spin text-teal-400" : ""}`} />
            Refresh
          </button>
        </div>

        <div className="flex flex-wrap items-center gap-2.5 text-xs">
          {subTab === "structures" ? (
            <>
              <div className="flex items-center gap-1.5">
                <label
                  htmlFor="catalog-format-filter"
                  className="whitespace-nowrap font-medium text-zinc-400"
                >
                  Format Type:
                </label>
                <select
                  id="catalog-format-filter"
                  value={formatFilter}
                  onChange={(e) => setFormatFilter(e.target.value as FormatType | "")}
                  className="rounded-lg border border-white/[0.07] bg-zinc-950/75 px-2.5 py-1.5 text-xs text-zinc-100 transition-all duration-150 ease-out focus:border-teal-400/60 focus:outline-none focus:ring-2 focus:ring-teal-500/20"
                >
                  <option value="">All formats</option>
                  <option value="flexible_pouch">Flexible Pouch</option>
                  <option value="lidding_film">Lidding Film</option>
                  <option value="rigid_bottle">Rigid Bottle</option>
                  <option value="rigid_tray">Rigid Tray</option>
                  <option value="aseptic_carton">Aseptic Carton</option>
                </select>
              </div>

              <div className="flex items-center gap-1.5">
                <label
                  htmlFor="catalog-state-filter"
                  className="whitespace-nowrap font-medium text-zinc-400"
                >
                  Physical State:
                </label>
                <select
                  id="catalog-state-filter"
                  value={stateFilter}
                  onChange={(e) => setStateFilter(e.target.value as PhysicalState | "")}
                  className="rounded-lg border border-white/[0.07] bg-zinc-950/75 px-2.5 py-1.5 text-xs text-zinc-100 transition-all duration-150 ease-out focus:border-teal-400/60 focus:outline-none focus:ring-2 focus:ring-teal-500/20"
                >
                  <option value="">All states</option>
                  <option value="solid">Solid</option>
                  <option value="liquid">Liquid</option>
                  <option value="powder">Powder</option>
                  <option value="semi_solid">Semi-Solid</option>
                </select>
              </div>
            </>
          ) : (
            commodityCategories.length > 0 && (
              <div className="flex flex-wrap items-center gap-1">
                <button
                  type="button"
                  onClick={() => setCategoryFilter("")}
                  className={`whitespace-nowrap rounded-lg border px-2.5 py-1 text-[11px] font-medium transition-all duration-150 ease-out ${
                    categoryFilter === ""
                      ? "border-white/10 bg-zinc-800 text-zinc-50 shadow-pill"
                      : "border-white/[0.07] bg-zinc-950/75 text-zinc-400 hover:border-white/15 hover:text-zinc-200"
                  }`}
                >
                  All
                </button>
                {commodityCategories.map((cat) => (
                  <button
                    key={cat}
                    type="button"
                    onClick={() => setCategoryFilter(cat)}
                    className={`whitespace-nowrap rounded-lg border px-2.5 py-1 text-[11px] font-medium transition-all duration-150 ease-out ${
                      categoryFilter === cat
                        ? "border-white/10 bg-zinc-800 text-zinc-50 shadow-pill"
                        : "border-white/[0.07] bg-zinc-950/75 text-zinc-400 hover:border-white/15 hover:text-zinc-200"
                    }`}
                  >
                    {titleCaseToken(cat)}
                  </button>
                ))}
              </div>
            )
          )}

          <div className="relative">
            <Search className="pointer-events-none absolute left-2.5 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-zinc-500" />
            <input
              type="text"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              placeholder="Search code or name…"
              aria-label="Search catalog"
              className="w-48 rounded-lg border border-white/[0.07] bg-zinc-950/75 py-1.5 pl-8 pr-7 text-xs text-zinc-100 placeholder:text-zinc-500 transition-all duration-150 ease-out focus:border-teal-400/60 focus:outline-none focus:ring-2 focus:ring-teal-500/20 sm:w-56"
            />
            {searchQuery && (
              <button
                type="button"
                onClick={() => setSearchQuery("")}
                aria-label="Clear catalog search"
                className="absolute right-2 top-1/2 -translate-y-1/2 rounded p-0.5 text-zinc-500 transition-colors duration-150 ease-out hover:text-zinc-200"
              >
                <X className="h-3 w-3" />
              </button>
            )}
          </div>
        </div>
      </div>

      {displayError && (
        <div
          role="alert"
          className="flex animate-fade-in-up items-center gap-2 rounded-xl border border-rose-500/25 bg-rose-500/[0.12] p-3.5 text-xs text-rose-200"
        >
          <AlertTriangle className="h-4 w-4 shrink-0 text-rose-300" />
          <span>{displayError}</span>
        </div>
      )}

      {/* Main Catalog View */}
      {subTab === "structures" ? (
        <div
          key="structures-view"
          className="animate-fade-in-up overflow-hidden rounded-2xl border border-white/[0.08] bg-zinc-900/75 shadow-card backdrop-blur-md"
        >
          {loadingStructures && activeStructures.length === 0 ? (
            <div className="p-10 text-center font-mono text-xs text-zinc-400">
              Loading packaging structures…
            </div>
          ) : (
            <div className="overflow-x-auto">
              <table
                data-testid="catalog-structures-table"
                className="min-w-full divide-y divide-white/[0.06] text-left text-xs"
              >
                <thead className="border-b border-white/[0.07] bg-zinc-950/80 text-[11px] font-semibold uppercase tracking-wider text-zinc-500">
                  <tr>
                    <th className="px-4 py-3.5">Structure Code</th>
                    <th className="px-4 py-3.5">Format</th>
                    <th className="px-4 py-3.5">Compatible States</th>
                    <th className="px-4 py-3.5">Thickness</th>
                    <th className="px-4 py-3.5">OTR (dry / wet)</th>
                    <th className="px-4 py-3.5">WVTR</th>
                    <th className="px-4 py-3.5">Cost / Sust.</th>
                    <th className="px-4 py-3.5">Compliance</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-white/[0.05]">
                  {filteredStructures.length === 0 ? (
                    <tr>
                      <td colSpan={8} className="px-4 py-8 text-center text-zinc-500">
                        No packaging structures match the active filters.
                      </td>
                    </tr>
                  ) : (
                    filteredStructures.map((s) => {
                      const isSelected = selectedStructure?.code === s.code;
                      const grade = sustainabilityGrade(s.sustainability_score);
                      return (
                        <tr
                          key={s.code}
                          onClick={() => handleInspectStructure(s.code)}
                          className={`cursor-pointer transition-all duration-150 ease-out ${
                            isSelected ? "bg-teal-500/[0.08]" : "hover:bg-white/[0.03]"
                          }`}
                        >
                          <td className="px-4 py-3.5">
                            <div className="font-display text-sm font-semibold tracking-tight text-zinc-50">
                              {s.code}
                            </div>
                            <div className="mt-0.5 text-xs text-zinc-400">{s.name}</div>
                          </td>
                          <td className="whitespace-nowrap px-4 py-3.5">
                            <span className="rounded-md border border-white/10 bg-zinc-950/75 px-2 py-0.5 text-[11px] font-medium text-zinc-200">
                              {formatFormatType(s.format_type)}
                            </span>
                          </td>
                          <td className="px-4 py-3.5">
                            <div className="flex flex-wrap gap-1">
                              {s.compatible_states.map((st) => (
                                <span
                                  key={st}
                                  className="rounded border border-white/[0.07] bg-zinc-950/65 px-1.5 py-0.5 text-[10px] font-medium text-zinc-300"
                                >
                                  {formatPhysicalState(st)}
                                </span>
                              ))}
                            </div>
                          </td>
                          <td className="whitespace-nowrap px-4 py-3.5 font-mono tabular-nums text-zinc-200">
                            {s.total_thickness_um} µm
                          </td>
                          <td className="whitespace-nowrap px-4 py-3.5 font-mono tabular-nums text-zinc-200">
                            <span>{s.otr_dry}</span>
                            {s.otr_wet != null && (
                              <span className="text-zinc-400"> / {s.otr_wet}</span>
                            )}
                          </td>
                          <td className="whitespace-nowrap px-4 py-3.5 font-mono tabular-nums text-zinc-200">
                            {s.wvtr}
                          </td>
                          <td className="whitespace-nowrap px-4 py-3.5 font-mono tabular-nums text-zinc-300">
                            T{s.cost_tier}/5 ·{" "}
                            <span className="text-zinc-100">
                              {grade} ({s.sustainability_score})
                            </span>
                          </td>
                          <td className="whitespace-nowrap px-4 py-3.5">
                            <div className="flex flex-wrap gap-1">
                              {s.compliance.map((reg) => (
                                <span
                                  key={reg}
                                  className="rounded-md border border-teal-500/30 bg-teal-500/15 px-1.5 py-0.5 font-mono text-[10px] font-semibold tabular-nums text-teal-300"
                                >
                                  {reg}
                                </span>
                              ))}
                            </div>
                          </td>
                        </tr>
                      );
                    })
                  )}
                </tbody>
              </table>
            </div>
          )}
        </div>
      ) : (
        <div
          key="commodities-view"
          className="animate-fade-in-up grid gap-4 sm:grid-cols-2 lg:grid-cols-3"
        >
          {filteredCommodities.length === 0 ? (
            <div className="col-span-full rounded-2xl border border-white/[0.08] bg-zinc-900/75 p-8 text-center text-xs text-zinc-500 shadow-card">
              No seeded commodities match the active search or category filter.
            </div>
          ) : (
            filteredCommodities.map((c) => {
              const isSelected = selectedCommodity?.slug === c.slug;
              return (
                <button
                  key={c.slug}
                  type="button"
                  onClick={() => handleInspectCommodity(c.slug)}
                  className={`group rounded-2xl border bg-zinc-900/75 p-5 text-left shadow-card backdrop-blur-md transition-all duration-150 ease-out hover:border-teal-500/30 hover:shadow-card-hover ${
                    isSelected ? "border-teal-500/40" : "border-white/[0.08]"
                  }`}
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-mono text-xs tabular-nums text-teal-300">{c.slug}</span>
                    <span className="rounded-md border border-white/[0.08] bg-zinc-950/75 px-2 py-0.5 text-[11px] font-medium text-zinc-300">
                      {formatPhysicalState(c.physical_state)}
                    </span>
                  </div>
                  <div className="mt-2 font-display text-base font-semibold tracking-tight text-zinc-50 group-hover:text-white">
                    {c.name}
                  </div>
                  <div className="mt-2 flex items-center justify-between text-xs text-zinc-400">
                    <span>
                      Category: <span className="font-medium text-zinc-300">{titleCaseToken(c.category)}</span>
                    </span>
                    <span className="font-mono text-[11px] text-teal-400/80 transition-transform duration-150 ease-out group-hover:translate-x-0.5 group-hover:text-teal-300">
                      Inspect →
                    </span>
                  </div>
                </button>
              );
            })
          )}
        </div>
      )}

      {/* Slide-Over Detail Inspection Drawer */}
      {(selectedStructure || selectedCommodity) && (
        <div
          className="fixed inset-0 z-40 flex justify-end bg-zinc-950/75 backdrop-blur-sm"
          onClick={() => {
            setSelectedStructure(null);
            setSelectedCommodity(null);
          }}
        >
          <aside
            role="dialog"
            aria-modal="true"
            aria-label={
              selectedStructure
                ? `Structure inspection: ${selectedStructure.code}`
                : `Commodity inspection: ${selectedCommodity?.name ?? ""}`
            }
            onClick={(e) => e.stopPropagation()}
            className="animate-fade-in-up relative z-10 h-full w-full max-w-xl overflow-y-auto border-l border-white/10 bg-zinc-900/95 p-6 shadow-card"
          >
            {selectedStructure && (
              <div className="space-y-5">
                {/* Drawer Header */}
                <div className="flex items-start justify-between gap-3 border-b border-white/[0.08] pb-4">
                  <div className="min-w-0">
                    <div className="flex flex-wrap items-center gap-1.5">
                      <span className="rounded-md border border-white/10 bg-zinc-800 px-2 py-0.5 text-[11px] font-medium text-zinc-200">
                        {formatFormatType(selectedStructure.format_type)}
                      </span>
                      <span className="rounded-md border border-white/[0.07] bg-zinc-950/75 px-2 py-0.5 font-mono text-[11px] tabular-nums text-zinc-300">
                        {selectedStructure.total_thickness_um} µm
                      </span>
                      {selectedStructure.otr_dry <= 1 && (
                        <span className="rounded-md border border-teal-500/30 bg-teal-500/15 px-2 py-0.5 font-mono text-[10px] font-semibold text-teal-300">
                          High Barrier
                        </span>
                      )}
                    </div>
                    <h3 className="mt-2 break-all font-display text-lg font-semibold tracking-tight text-zinc-50">
                      {selectedStructure.code}
                    </h3>
                    <p className="mt-0.5 text-sm leading-relaxed text-zinc-300">
                      {selectedStructure.name}
                    </p>
                  </div>
                  <button
                    type="button"
                    onClick={() => setSelectedStructure(null)}
                    aria-label="Close structure detail"
                    className="rounded-lg border border-white/[0.08] bg-zinc-950/75 p-1.5 text-zinc-400 transition-all duration-150 ease-out hover:border-white/15 hover:bg-zinc-800 hover:text-zinc-100"
                  >
                    <X className="h-4 w-4" />
                  </button>
                </div>

                {/* Outer-to-Inner Layer Stack */}
                <div className="rounded-xl border border-white/[0.07] bg-zinc-950/75 p-4">
                  <div className="mb-3 flex items-center justify-between gap-2">
                    <span className={MICRO_HEADER}>Outer → Inner Layer Stack</span>
                    <span className="font-mono text-[11px] tabular-nums text-zinc-400">
                      {selectedStructure.layers.length} layer{selectedStructure.layers.length === 1 ? "" : "s"} ·{" "}
                      {selectedStructure.total_thickness_um} µm
                    </span>
                  </div>
                  <div className="flex flex-col gap-1.5">
                    {selectedStructure.layers.map((lyr, idx) => {
                      const isLast = idx === selectedStructure.layers.length - 1;
                      const tone = layerTone(lyr.material, lyr.function, isLast);
                      return (
                        <div
                          key={lyr.position}
                          className={`rounded-lg border px-3 py-2 shadow-pill ${LAYER_TONE_CLASSES[tone]}`}
                        >
                          <div className="flex items-center justify-between gap-2">
                            <span className="font-mono text-xs font-semibold text-zinc-50">
                              L{lyr.position} · {lyr.material}
                            </span>
                            <span className="font-mono text-[11px] tabular-nums text-zinc-300">
                              {lyr.thickness_um} µm
                            </span>
                          </div>
                          <div className="mt-0.5 flex items-center justify-between gap-2">
                            <span className="text-[11px] text-zinc-300">
                              {formatLayerRole(lyr.function)}
                            </span>
                            {isLast && (
                              <span className="rounded bg-sky-400 px-1.5 py-0.5 text-[9px] font-semibold uppercase text-zinc-950">
                                Food Contact
                              </span>
                            )}
                          </div>
                        </div>
                      );
                    })}
                  </div>
                </div>

                {/* Barrier, Thermal & Mechanical Spec Matrix */}
                <div className="rounded-xl border border-white/[0.07] bg-zinc-950/75 p-4">
                  <div className={MICRO_HEADER}>Barrier, Thermal &amp; Mechanical Properties</div>
                  <div className="mt-3 grid grid-cols-2 gap-2.5 text-xs">
                    <div className="rounded-lg border border-white/[0.06] bg-zinc-900/70 p-2.5">
                      <span className="block text-[11px] text-zinc-400">Dry OTR (23°C)</span>
                      <span className="mt-0.5 block font-mono text-sm font-semibold tabular-nums text-zinc-50">
                        {selectedStructure.otr_dry}{" "}
                        <span className="text-[10px] font-normal text-zinc-500">cc/m²·d</span>
                      </span>
                    </div>

                    <div className="rounded-lg border border-white/[0.06] bg-zinc-900/70 p-2.5">
                      <span className="block text-[11px] text-zinc-400">
                        Humid OTR (23°C Humid)
                      </span>
                      <span className="mt-0.5 flex items-center gap-1.5 font-mono text-sm font-semibold tabular-nums text-zinc-50">
                        {selectedStructure.otr_wet != null ? (
                          <>
                            <span>{selectedStructure.otr_wet}</span>
                            <span className="text-[10px] font-normal text-zinc-500">cc/m²·d</span>
                          </>
                        ) : (
                          <span className="text-xs font-normal text-zinc-500">Not reported</span>
                        )}
                      </span>
                    </div>

                    <div className="rounded-lg border border-white/[0.06] bg-zinc-900/70 p-2.5">
                      <span className="block text-[11px] text-zinc-400">WVTR</span>
                      <span className="mt-0.5 block font-mono text-sm font-semibold tabular-nums text-zinc-50">
                        {selectedStructure.wvtr}{" "}
                        <span className="text-[10px] font-normal text-zinc-500">g/m²·d</span>
                      </span>
                    </div>

                    <div className="rounded-lg border border-white/[0.06] bg-zinc-900/70 p-2.5">
                      <span className="block text-[11px] text-zinc-400">Thermal Window</span>
                      <span className="mt-0.5 block font-mono text-sm font-semibold tabular-nums text-zinc-50">
                        {selectedStructure.temp_min_c}°C to {selectedStructure.temp_max_c}°C
                      </span>
                    </div>

                    <div className="rounded-lg border border-white/[0.06] bg-zinc-900/70 p-2.5">
                      <span className="block text-[11px] text-zinc-400">Seal / Light / Fat-Acid</span>
                      <span className="mt-0.5 block text-xs font-medium text-zinc-200">
                        {formatMechanicalRating(selectedStructure.sealability)} ·{" "}
                        {formatMechanicalRating(selectedStructure.light_barrier)} ·{" "}
                        {selectedStructure.fat_acid_safe ? "Fat/Acid Safe" : "Restricted"}
                      </span>
                    </div>

                    <div className="rounded-lg border border-white/[0.06] bg-zinc-900/70 p-2.5">
                      <span className="block text-[11px] text-zinc-400">Puncture Strength</span>
                      {selectedStructure.puncture_strength_n != null ? (
                        <span className="mt-0.5 block font-mono text-sm font-semibold tabular-nums text-zinc-50">
                          {selectedStructure.puncture_strength_n} N
                        </span>
                      ) : (
                        <span className="mt-1 inline-block rounded-md border border-amber-500/30 bg-amber-500/15 px-1.5 py-0.5 font-mono text-[10px] font-medium text-amber-300">
                          Fallback · Unreported
                        </span>
                      )}
                    </div>

                    <div className="col-span-2 rounded-lg border border-white/[0.06] bg-zinc-900/70 p-2.5">
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <span className="text-[11px] text-zinc-400">
                          Cost Tier &amp; Sustainability
                        </span>
                        <span className="font-mono text-xs tabular-nums text-zinc-100">
                          Tier {selectedStructure.cost_tier}/5 · Grade{" "}
                          {sustainabilityGrade(selectedStructure.sustainability_score)} (
                          {selectedStructure.sustainability_score}/100)
                        </span>
                      </div>
                      {selectedStructure.recyclability_note && (
                        <p className="mt-1 text-xs text-zinc-400">
                          {selectedStructure.recyclability_note}
                        </p>
                      )}
                    </div>
                  </div>
                </div>

                {/* Explicit Regulatory Mapping */}
                <div className="rounded-xl border border-white/[0.07] bg-zinc-950/75 p-4">
                  <div className="flex items-center gap-1.5">
                    <ShieldCheck className="h-4 w-4 text-teal-400" />
                    <span className={MICRO_HEADER}>Regulatory Mapping</span>
                  </div>
                  <div className="mt-2.5 space-y-2">
                    {selectedStructure.compliance.map((reg) => (
                      <div
                        key={reg}
                        className="flex items-center justify-between gap-2 rounded-lg border border-teal-500/30 bg-teal-500/15 px-3 py-2 text-xs text-teal-200"
                      >
                        <span className="font-mono font-semibold text-teal-300">{reg}</span>
                        <span className="text-right text-[11px] text-teal-100/90">
                          {regulatoryDescriptor(reg)}
                        </span>
                      </div>
                    ))}
                  </div>
                </div>

                {/* Literature & Datasheet Provenance */}
                <div className="rounded-xl border border-white/[0.07] bg-zinc-950/75 p-4">
                  <div className="flex items-center gap-1.5">
                    <BookOpen className="h-4 w-4 text-zinc-400" />
                    <span className={MICRO_HEADER}>Datasheet &amp; Literature Provenance</span>
                  </div>
                  <p className="mt-2 text-sm leading-relaxed text-zinc-300">
                    {selectedStructure.source}
                  </p>
                </div>
              </div>
            )}

            {selectedCommodity && (
              <div className="space-y-5">
                {/* Commodity Drawer Header */}
                <div className="flex items-start justify-between gap-3 border-b border-white/[0.08] pb-4">
                  <div className="min-w-0">
                    <div className="flex flex-wrap items-center gap-1.5">
                      <span className="rounded-md border border-white/10 bg-zinc-800 px-2 py-0.5 text-[11px] font-medium text-zinc-200">
                        {formatPhysicalState(selectedCommodity.physical_state)}
                      </span>
                      <span className="rounded-md border border-white/[0.07] bg-zinc-950/75 px-2 py-0.5 text-[11px] font-medium text-zinc-300">
                        {titleCaseToken(selectedCommodity.category)}
                      </span>
                      <span className="font-mono text-[11px] tabular-nums text-teal-300">
                        {selectedCommodity.slug}
                      </span>
                    </div>
                    <h3 className="mt-2 font-display text-lg font-semibold tracking-tight text-zinc-50">
                      {selectedCommodity.name}
                    </h3>
                  </div>
                  <button
                    type="button"
                    onClick={() => setSelectedCommodity(null)}
                    aria-label="Close commodity detail"
                    className="rounded-lg border border-white/[0.08] bg-zinc-950/75 p-1.5 text-zinc-400 transition-all duration-150 ease-out hover:border-white/15 hover:bg-zinc-800 hover:text-zinc-100"
                  >
                    <X className="h-4 w-4" />
                  </button>
                </div>

                {/* Catalog -> Recommender Handoff CTA */}
                {onEvaluateCommodity && (
                  <button
                    type="button"
                    onClick={() => {
                      const slug = selectedCommodity.slug;
                      setSelectedCommodity(null);
                      onEvaluateCommodity(slug);
                    }}
                    className="inline-flex w-full items-center justify-center gap-2 rounded-xl bg-teal-400 px-4 py-2.5 text-xs font-semibold text-zinc-950 shadow-glow-teal transition-all duration-150 ease-out hover:bg-teal-300 active:scale-[0.99]"
                  >
                    <span>Evaluate in Recommender →</span>
                    <ArrowRight className="h-4 w-4 text-zinc-950" />
                  </button>
                )}

                {/* Sensitivities & Risk Flags */}
                <div className="rounded-xl border border-white/[0.07] bg-zinc-950/75 p-4">
                  <div className={MICRO_HEADER}>Sensitivity &amp; Gate Risk Profile</div>
                  <div className="mt-2.5 flex flex-wrap gap-1.5 font-mono text-[11px]">
                    <span
                      className={`rounded-md border px-2 py-0.5 ${sensitivityPillClasses(selectedCommodity.sensitivities.oxygen)}`}
                    >
                      O₂: {titleCaseToken(selectedCommodity.sensitivities.oxygen)}
                    </span>
                    <span
                      className={`rounded-md border px-2 py-0.5 ${sensitivityPillClasses(selectedCommodity.sensitivities.moisture)}`}
                    >
                      Moisture: {titleCaseToken(selectedCommodity.sensitivities.moisture)}
                    </span>
                    <span
                      className={`rounded-md border px-2 py-0.5 ${sensitivityPillClasses(selectedCommodity.sensitivities.light)}`}
                    >
                      Light: {titleCaseToken(selectedCommodity.sensitivities.light)}
                    </span>
                    {selectedCommodity.sensitivities.crush_sensitive && (
                      <span className="rounded-md border border-rose-500/25 bg-rose-500/[0.12] px-2 py-0.5 text-rose-300">
                        Crush Sensitive (R11)
                      </span>
                    )}
                    {selectedCommodity.respiration_rate != null &&
                      selectedCommodity.respiration_rate > 0 && (
                        <span className="rounded-md border border-rose-500/25 bg-rose-500/[0.12] px-2 py-0.5 text-rose-300">
                          Respiring ({selectedCommodity.respiration_rate})
                        </span>
                      )}
                    {selectedCommodity.ph_min == null && selectedCommodity.ph_max == null && (
                      <span className="rounded-md border border-amber-500/30 bg-amber-500/15 px-2 py-0.5 text-amber-300">
                        pH Unverified
                      </span>
                    )}
                  </div>
                </div>

                {/* Composition & Barrier Requirements */}
                <div className="rounded-xl border border-white/[0.07] bg-zinc-950/75 p-4">
                  <div className={MICRO_HEADER}>Composition &amp; Barrier Targets</div>
                  <div className="mt-3 grid grid-cols-2 gap-2.5 text-xs">
                    <div className="rounded-lg border border-white/[0.06] bg-zinc-900/70 p-2.5">
                      <span className="block text-[11px] text-zinc-400">Water Activity (a_w)</span>
                      <span className="mt-0.5 block font-mono text-sm font-semibold tabular-nums text-zinc-50">
                        {selectedCommodity.water_activity ?? "—"}
                      </span>
                    </div>
                    <div className="rounded-lg border border-white/[0.06] bg-zinc-900/70 p-2.5">
                      <span className="block text-[11px] text-zinc-400">Moisture / Fat</span>
                      <span className="mt-0.5 block font-mono text-sm font-semibold tabular-nums text-zinc-50">
                        {selectedCommodity.moisture_pct != null
                          ? `${selectedCommodity.moisture_pct}%`
                          : "—"}{" "}
                        /{" "}
                        {selectedCommodity.fat_pct != null
                          ? `${selectedCommodity.fat_pct}%`
                          : "—"}
                      </span>
                    </div>
                    <div className="rounded-lg border border-white/[0.06] bg-zinc-900/70 p-2.5">
                      <span className="block text-[11px] text-zinc-400">pH Window</span>
                      {selectedCommodity.ph_min != null ? (
                        <span className="mt-0.5 block font-mono text-sm font-semibold tabular-nums text-zinc-50">
                          {selectedCommodity.ph_min}–{selectedCommodity.ph_max}
                        </span>
                      ) : (
                        <span className="mt-1 inline-block rounded-md border border-amber-500/30 bg-amber-500/15 px-1.5 py-0.5 font-mono text-[10px] font-medium text-amber-300">
                          pH Unverified
                        </span>
                      )}
                    </div>
                    <div className="rounded-lg border border-white/[0.06] bg-zinc-900/70 p-2.5">
                      <span className="block text-[11px] text-zinc-400">Default Storage</span>
                      <span className="mt-0.5 block font-mono text-xs tabular-nums text-zinc-200">
                        {titleCaseToken(selectedCommodity.default_storage.type ?? "ambient")}
                        {selectedCommodity.default_storage.temp_c != null
                          ? ` · ${selectedCommodity.default_storage.temp_c}°C`
                          : ""}
                        {selectedCommodity.default_storage.shelf_life_days != null
                          ? ` · ${selectedCommodity.default_storage.shelf_life_days}d`
                          : ""}
                      </span>
                    </div>
                    <div className="rounded-lg border border-white/[0.06] bg-zinc-900/70 p-2.5">
                      <span className="block text-[11px] text-zinc-400">OTR Target (cc/m²·d)</span>
                      <span className="mt-0.5 block font-mono text-sm font-semibold tabular-nums text-teal-300">
                        {selectedCommodity.req_otr_min != null
                          ? `${selectedCommodity.req_otr_min}–${selectedCommodity.req_otr_max}`
                          : selectedCommodity.req_otr_max != null
                            ? `≤ ${selectedCommodity.req_otr_max}`
                            : "—"}
                      </span>
                    </div>
                    <div className="rounded-lg border border-white/[0.06] bg-zinc-900/70 p-2.5">
                      <span className="block text-[11px] text-zinc-400">Max WVTR (g/m²·d)</span>
                      <span className="mt-0.5 block font-mono text-sm font-semibold tabular-nums text-teal-300">
                        {selectedCommodity.req_wvtr_max != null
                          ? `≤ ${selectedCommodity.req_wvtr_max}`
                          : "—"}
                      </span>
                    </div>
                  </div>

                  {selectedCommodity.spoilage_modes.length > 0 && (
                    <div className="mt-3 border-t border-white/[0.06] pt-3">
                      <span className="block text-[11px] text-zinc-400">Spoilage Modes</span>
                      <div className="mt-1.5 flex flex-wrap gap-1.5">
                        {selectedCommodity.spoilage_modes.map((sm) => (
                          <span
                            key={sm}
                            className="rounded-md border border-white/[0.08] bg-zinc-900/80 px-2 py-0.5 text-[11px] text-zinc-300"
                          >
                            {titleCaseToken(sm)}
                          </span>
                        ))}
                      </div>
                    </div>
                  )}
                </div>

                {/* Literature Provenance */}
                <div className="rounded-xl border border-white/[0.07] bg-zinc-950/75 p-4">
                  <div className="flex items-center gap-1.5">
                    <BookOpen className="h-4 w-4 text-zinc-400" />
                    <span className={MICRO_HEADER}>Literature &amp; Dataset Provenance</span>
                  </div>
                  <p className="mt-2 text-sm leading-relaxed text-zinc-300">
                    {selectedCommodity.source}
                  </p>
                </div>
              </div>
            )}
          </aside>
        </div>
      )}
    </div>
  );
}
