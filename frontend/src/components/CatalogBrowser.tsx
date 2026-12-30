import { useEffect, useState } from "react";
import { Layers, Package, Search, X } from "lucide-react";
import {
  getCommodityDetail,
  getStructureDetail,
  getStructures,
} from "../api/client";
import type {
  CommodityDetail,
  CommodityListItem,
  FormatType,
  PhysicalState,
  StructureDetail,
  StructureListItem,
} from "../types/api";

interface CatalogBrowserProps {
  commodities: CommodityListItem[];
}

export function CatalogBrowser({ commodities }: CatalogBrowserProps) {
  const [subTab, setSubTab] = useState<"structures" | "commodities">("structures");
  const [formatFilter, setFormatFilter] = useState<FormatType | "">("");
  const [stateFilter, setStateFilter] = useState<PhysicalState | "">("");
  const [searchQuery, setSearchQuery] = useState("");
  const [structures, setStructures] = useState<StructureListItem[]>([]);
  const [loadingStructures, setLoadingStructures] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const [selectedStructure, setSelectedStructure] = useState<StructureDetail | null>(null);
  const [selectedCommodity, setSelectedCommodity] = useState<CommodityDetail | null>(null);

  useEffect(() => {
    let active = true;
    setLoadingStructures(true);
    setError(null);
    getStructures({
      format_type: formatFilter,
      physical_state: stateFilter,
    })
      .then((res) => {
        if (active) setStructures(res.items);
      })
      .catch((err: unknown) => {
        if (active) setError(err instanceof Error ? err.message : "Failed to load structures");
      })
      .finally(() => {
        if (active) setLoadingStructures(false);
      });
    return () => {
      active = false;
    };
  }, [formatFilter, stateFilter]);

  const filteredStructures = structures.filter((s) => {
    if (!searchQuery.trim()) return true;
    const q = searchQuery.toLowerCase();
    return s.code.toLowerCase().includes(q) || s.name.toLowerCase().includes(q);
  });

  const filteredCommodities = commodities.filter((c) => {
    if (!searchQuery.trim()) return true;
    const q = searchQuery.toLowerCase();
    return (
      c.name.toLowerCase().includes(q) ||
      c.slug.toLowerCase().includes(q) ||
      c.category.toLowerCase().includes(q)
    );
  });

  async function handleInspectStructure(code: string) {
    try {
      const detail = await getStructureDetail(code);
      setSelectedStructure(detail);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to load structure details");
    }
  }

  async function handleInspectCommodity(slug: string) {
    try {
      const detail = await getCommodityDetail(slug);
      setSelectedCommodity(detail);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to load commodity details");
    }
  }

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
        <div className="flex items-center gap-2">
          <div className="inline-flex rounded-lg border border-slate-200 bg-slate-100 p-1 text-xs">
            <button
              type="button"
              onClick={() => setSubTab("structures")}
              className={`inline-flex items-center gap-1.5 rounded-md px-3 py-1.5 font-semibold transition ${
                subTab === "structures" ? "bg-white text-slate-900 shadow-sm" : "text-slate-600"
              }`}
            >
              <Layers className="h-3.5 w-3.5" />
              Packaging Structures ({structures.length})
            </button>
            <button
              type="button"
              onClick={() => setSubTab("commodities")}
              className={`inline-flex items-center gap-1.5 rounded-md px-3 py-1.5 font-semibold transition ${
                subTab === "commodities" ? "bg-white text-slate-900 shadow-sm" : "text-slate-600"
              }`}
            >
              <Package className="h-3.5 w-3.5" />
              Food Commodities ({commodities.length})
            </button>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2.5 text-xs">
          {subTab === "structures" && (
            <>
              <div>
                <label htmlFor="catalog-format-filter" className="mr-1.5 font-medium text-slate-700">
                  Format Type:
                </label>
                <select
                  id="catalog-format-filter"
                  value={formatFilter}
                  onChange={(e) => setFormatFilter(e.target.value as FormatType | "")}
                  className="rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs font-medium"
                >
                  <option value="">All formats</option>
                  <option value="flexible_pouch">flexible_pouch</option>
                  <option value="lidding_film">lidding_film</option>
                  <option value="rigid_bottle">rigid_bottle</option>
                  <option value="rigid_tray">rigid_tray</option>
                  <option value="aseptic_carton">aseptic_carton</option>
                </select>
              </div>

              <div>
                <label htmlFor="catalog-state-filter" className="mr-1.5 font-medium text-slate-700">
                  Physical State:
                </label>
                <select
                  id="catalog-state-filter"
                  value={stateFilter}
                  onChange={(e) => setStateFilter(e.target.value as PhysicalState | "")}
                  className="rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs font-medium"
                >
                  <option value="">All states</option>
                  <option value="solid">solid</option>
                  <option value="liquid">liquid</option>
                  <option value="powder">powder</option>
                  <option value="semi_solid">semi_solid</option>
                </select>
              </div>
            </>
          )}

          <div className="relative">
            <Search className="pointer-events-none absolute left-2.5 top-2 h-3.5 w-3.5 text-slate-400" />
            <input
              type="search"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              placeholder="Search code or name…"
              aria-label="Search catalog"
              className="rounded-lg border border-slate-300 py-1.5 pl-8 pr-3 text-xs"
            />
          </div>
        </div>
      </div>

      {error && (
        <div role="alert" className="rounded-lg border border-red-300 bg-red-50 p-3 text-xs text-red-900">
          {error}
        </div>
      )}

      {subTab === "structures" ? (
        <div className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-sm">
          {loadingStructures ? (
            <div className="p-8 text-center text-xs text-slate-500">Loading packaging structures…</div>
          ) : (
            <div className="overflow-x-auto">
              <table
                data-testid="catalog-structures-table"
                className="min-w-full divide-y divide-slate-200 text-left text-xs"
              >
                <thead className="bg-slate-50 text-[11px] font-semibold uppercase text-slate-600">
                  <tr>
                    <th className="px-4 py-3">Structure Code</th>
                    <th className="px-4 py-3">Format</th>
                    <th className="px-4 py-3">Compatible States</th>
                    <th className="px-4 py-3">Thickness</th>
                    <th className="px-4 py-3">OTR (dry / wet)</th>
                    <th className="px-4 py-3">WVTR</th>
                    <th className="px-4 py-3">Cost / Sust.</th>
                    <th className="px-4 py-3">Compliance</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 bg-white">
                  {filteredStructures.map((s) => (
                    <tr
                      key={s.code}
                      onClick={() => handleInspectStructure(s.code)}
                      className="cursor-pointer transition hover:bg-teal-50/40"
                    >
                      <td className="px-4 py-3">
                        <div className="font-mono font-bold text-teal-800">{s.code}</div>
                        <div className="text-[11px] text-slate-500">{s.name}</div>
                      </td>
                      <td className="whitespace-nowrap px-4 py-3 font-mono text-[11px]">
                        {s.format_type}
                      </td>
                      <td className="px-4 py-3 font-mono text-[11px] text-slate-700">
                        {s.compatible_states.join(", ")}
                      </td>
                      <td className="whitespace-nowrap px-4 py-3 font-mono">
                        {s.total_thickness_um} µm
                      </td>
                      <td className="whitespace-nowrap px-4 py-3 font-mono">
                        {s.otr_dry}
                        {s.otr_wet != null ? ` / ${s.otr_wet}` : ""}
                      </td>
                      <td className="whitespace-nowrap px-4 py-3 font-mono">{s.wvtr}</td>
                      <td className="whitespace-nowrap px-4 py-3 font-mono">
                        T{s.cost_tier} · {s.sustainability_score}/100
                      </td>
                      <td className="whitespace-nowrap px-4 py-3 font-mono text-[11px]">
                        {s.compliance.join(", ")}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      ) : (
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
          {filteredCommodities.map((c) => (
            <button
              key={c.slug}
              type="button"
              onClick={() => handleInspectCommodity(c.slug)}
              className="rounded-xl border border-slate-200 bg-white p-4 text-left shadow-sm transition hover:border-teal-600/40"
            >
              <div className="flex items-center justify-between">
                <span className="font-mono text-xs text-teal-800">{c.slug}</span>
                <span className="rounded border border-slate-200 bg-slate-50 px-2 py-0.5 font-mono text-[11px] text-slate-700">
                  {c.physical_state}
                </span>
              </div>
              <div className="mt-1.5 text-sm font-bold text-slate-900">{c.name}</div>
              <div className="mt-0.5 text-xs text-slate-500">Category: {c.category}</div>
            </button>
          ))}
        </div>
      )}

      {/* Detail Inspection Drawer / Card */}
      {selectedStructure && (
        <div className="rounded-xl border border-teal-300 bg-white p-5 shadow-md">
          <div className="flex items-start justify-between">
            <div>
              <h3 className="font-mono text-base font-bold text-slate-900">
                {selectedStructure.code} — {selectedStructure.name}
              </h3>
              <p className="text-xs text-slate-600">
                Temp window: {selectedStructure.temp_min_c}°C to {selectedStructure.temp_max_c}°C ·
                Fat/Acid safe: {String(selectedStructure.fat_acid_safe)} · Puncture:{" "}
                {selectedStructure.puncture_strength_n != null
                  ? `${selectedStructure.puncture_strength_n} N`
                  : "unreported (structural fallback)"}
              </p>
            </div>
            <button
              type="button"
              onClick={() => setSelectedStructure(null)}
              aria-label="Close structure detail"
              className="rounded p-1 text-slate-500 hover:bg-slate-100"
            >
              <X className="h-4 w-4" />
            </button>
          </div>
          <div className="mt-3 flex flex-wrap gap-2">
            {selectedStructure.layers.map((l) => (
              <span
                key={l.position}
                className="rounded border border-slate-300 bg-slate-50 px-2.5 py-1 font-mono text-xs"
              >
                L{l.position}: <strong>{l.material}</strong> ({l.thickness_um} µm, {l.function})
              </span>
            ))}
          </div>
          <p className="mt-3 text-[11px] text-slate-500">
            <strong>Provenance:</strong> {selectedStructure.source}
          </p>
        </div>
      )}

      {selectedCommodity && (
        <div className="rounded-xl border border-teal-300 bg-white p-5 shadow-md">
          <div className="flex items-start justify-between">
            <div>
              <h3 className="text-base font-bold text-slate-900">
                {selectedCommodity.name} ({selectedCommodity.slug})
              </h3>
              <p className="text-xs text-slate-600">
                State: {selectedCommodity.physical_state} · a_w:{" "}
                {selectedCommodity.water_activity ?? "null"} · Moisture:{" "}
                {selectedCommodity.moisture_pct ?? "null"}% · Fat:{" "}
                {selectedCommodity.fat_pct ?? "null"}% · pH:{" "}
                {selectedCommodity.ph_min != null
                  ? `${selectedCommodity.ph_min}–${selectedCommodity.ph_max}`
                  : "null"}
              </p>
            </div>
            <button
              type="button"
              onClick={() => setSelectedCommodity(null)}
              aria-label="Close commodity detail"
              className="rounded p-1 text-slate-500 hover:bg-slate-100"
            >
              <X className="h-4 w-4" />
            </button>
          </div>
          <p className="mt-2 text-[11px] text-slate-500">
            <strong>Provenance:</strong> {selectedCommodity.source}
          </p>
        </div>
      )}
    </div>
  );
}
