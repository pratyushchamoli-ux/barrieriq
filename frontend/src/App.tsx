import { useCallback, useEffect, useRef, useState } from "react";
import { AlertOctagon, ArrowRight, CheckCircle2 } from "lucide-react";
import {
  ApiClientError,
  getCommodities,
  getCommodityDetail,
  getHealth,
  getStructureDetail,
  getStructures,
  parseDescription,
  postRecommendations,
} from "./api/client";
import { CatalogBrowser } from "./components/CatalogBrowser";
import { InputPanel, type InputMode } from "./components/InputPanel";
import { Navbar, type ActiveTab } from "./components/Navbar";
import { ResultsDashboard, type RecentRunEntry } from "./components/ResultsDashboard";
import type {
  CommodityDetail,
  CommodityListItem,
  CustomFoodInput,
  FoodOverrides,
  FormatType,
  HealthResponse,
  Jurisdiction,
  ParseResponse,
  PhysicalState,
  PriorityWeights,
  RecommendationRequest,
  RecommendationResponse,
  StorageInput,
  StructureDetail,
  StructureListItem,
  TransportInput,
} from "./types/api";
import { safeScrollToTop } from "./utils/formatters";

export type RecommenderView = "configure" | "report";

const RECENT_RUNS_STORAGE_KEY = "barrieriq_recent_runs_v1";
const MAX_RECENT_RUNS = 5;

const DEFAULT_CUSTOM_FOOD: CustomFoodInput = {
  name: "Custom food product",
  category: "snack",
  physical_state: "solid",
  crush_sensitive: false,
  oxygen_sensitivity: "high",
  moisture_sensitivity: "high",
  light_sensitivity: "low",
};

const DEFAULT_PRIORITIES: PriorityWeights = {
  protection: 0.5,
  cost: 0.3,
  sustainability: 0.2,
};

function cleanSparseObject<T extends object>(obj: T): Partial<T> {
  const out: Partial<T> = {};
  for (const [k, v] of Object.entries(obj)) {
    if (v !== undefined && v !== null) {
      (out as Record<string, unknown>)[k] = v;
    }
  }
  return out;
}

function isAbortError(err: unknown): boolean {
  return err instanceof Error && err.name === "AbortError";
}

function readStoredRecentRuns(): RecentRunEntry[] {
  try {
    if (typeof window === "undefined" || !window.sessionStorage) return [];
    const raw = window.sessionStorage.getItem(RECENT_RUNS_STORAGE_KEY);
    if (!raw) return [];
    const parsed = JSON.parse(raw);
    if (!Array.isArray(parsed)) return [];
    return parsed
      .filter((item) => item && typeof item.request_id === "string" && item.response)
      .slice(0, MAX_RECENT_RUNS);
  } catch {
    return [];
  }
}

function persistRecentRuns(runs: RecentRunEntry[]): void {
  try {
    if (typeof window !== "undefined" && window.sessionStorage) {
      window.sessionStorage.setItem(RECENT_RUNS_STORAGE_KEY, JSON.stringify(runs));
    }
  } catch {
    // ignore sessionStorage quota / security errors
  }
}

function buildRecentRunEntry(res: RecommendationResponse): RecentRunEntry {
  return {
    request_id: res.request_id,
    label: res.effective_profile.name,
    structure_code: res.recommendation ? res.recommendation.code : res.status,
    shelf_life_days: res.effective_profile.target_shelf_life_days,
    temp_c: res.effective_profile.storage_temp_c,
    jurisdiction: res.effective_profile.jurisdiction ?? "FSSAI",
    timestamp: Date.now(),
    response: res,
  };
}

export default function App() {
  const [activeTab, setActiveTab] = useState<ActiveTab>("recommender");
  const [recommenderView, setRecommenderView] = useState<RecommenderView>("configure");
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [healthError, setHealthError] = useState(false);

  // Top-level client-side catalog caches (instant tab switching with zero redundant fetches)
  const [commodities, setCommodities] = useState<CommodityListItem[]>([]);
  const [commodityDetailsCache, setCommodityDetailsCache] = useState<Record<string, CommodityDetail>>({});
  const [structuresByFilterKey, setStructuresByFilterKey] = useState<Record<string, StructureListItem[]>>({});
  const [structureDetailsCache, setStructureDetailsCache] = useState<Record<string, StructureDetail>>({});
  const [loadingStructures, setLoadingStructures] = useState(false);
  const [catalogError, setCatalogError] = useState<string | null>(null);
  const inflightFilterKeysRef = useRef<Set<string>>(new Set());

  const [mode, setMode] = useState<InputMode>("preset");
  const [selectedSlug, setSelectedSlug] = useState<string>("potato-chips");

  const [overrides, setOverrides] = useState<FoodOverrides>({});
  const [customFood, setCustomFood] = useState<CustomFoodInput>(DEFAULT_CUSTOM_FOOD);
  const [storage, setStorage] = useState<StorageInput>({});
  const [transport, setTransport] = useState<TransportInput>({ handling_stress: "medium" });
  const [jurisdiction, setJurisdiction] = useState<Jurisdiction>("FSSAI");
  const [priorities, setPriorities] = useState<PriorityWeights>(DEFAULT_PRIORITIES);
  const [explain, setExplain] = useState<boolean>(true);

  // Natural-language parse state
  const [parseText, setParseText] = useState<string>("");
  const [isParsing, setIsParsing] = useState(false);
  const [parseError, setParseError] = useState<string | null>(null);
  const [parseReview, setParseReview] = useState<ParseResponse | null>(null);

  // Two-phase progressive recommendation state + race-condition guards + session run history
  const [result, setResult] = useState<RecommendationResponse | null>(null);
  const [recentRuns, setRecentRuns] = useState<RecentRunEntry[]>(() => readStoredRecentRuns());
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [submitError, setSubmitError] = useState<string | null>(null);
  const [isExplanationLoading, setIsExplanationLoading] = useState(false);
  const [explanationError, setExplanationError] = useState<string | null>(null);
  const [isStale, setIsStale] = useState(false);

  const activeAbortRef = useRef<AbortController | null>(null);
  const requestSeqRef = useRef<number>(0);

  useEffect(() => {
    return () => {
      activeAbortRef.current?.abort();
    };
  }, []);

  const switchTopTab = useCallback((nextTab: ActiveTab) => {
    setActiveTab(nextTab);
    safeScrollToTop();
  }, []);

  const switchRecommenderView = useCallback((nextView: RecommenderView) => {
    setRecommenderView(nextView);
    safeScrollToTop();
  }, []);

  const ensureStructuresFilter = useCallback(
    (formatType: FormatType | "", physicalState: PhysicalState | "") => {
      const key = `${formatType}|${physicalState}`;
      if (inflightFilterKeysRef.current.has(key)) return;
      inflightFilterKeysRef.current.add(key);
      setLoadingStructures(true);
      setCatalogError(null);
      getStructures({ format_type: formatType, physical_state: physicalState })
        .then((res) => {
          setStructuresByFilterKey((prev) => ({ ...prev, [key]: res.items }));
        })
        .catch((err: unknown) => {
          setCatalogError(err instanceof Error ? err.message : "Failed to load structures");
        })
        .finally(() => {
          inflightFilterKeysRef.current.delete(key);
          if (inflightFilterKeysRef.current.size === 0) {
            setLoadingStructures(false);
          }
        });
    },
    [],
  );

  // Initial load: health + commodities + unfiltered structures (warmed once in top-level state)
  useEffect(() => {
    let mounted = true;
    getHealth()
      .then((h) => {
        if (mounted) {
          setHealth(h);
          setHealthError(false);
        }
      })
      .catch(() => {
        if (mounted) setHealthError(true);
      });

    getCommodities()
      .then((res) => {
        if (!mounted) return;
        setCommodities(res.items);
        if (res.items.length > 0 && !res.items.some((i) => i.slug === selectedSlug)) {
          setSelectedSlug(res.items[0].slug);
        }
      })
      .catch(() => {
        // surfaced on submit if backend is offline
      });

    ensureStructuresFilter("", "");

    return () => {
      mounted = false;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  // Load selected preset detail if not already in client cache
  useEffect(() => {
    if (!selectedSlug || commodityDetailsCache[selectedSlug]) return;
    let active = true;
    getCommodityDetail(selectedSlug)
      .then((d) => {
        if (active) {
          setCommodityDetailsCache((prev) => ({ ...prev, [selectedSlug]: d }));
        }
      })
      .catch(() => {
        // ignore
      });
    return () => {
      active = false;
    };
  }, [selectedSlug, commodityDetailsCache]);

  const selectedDetail = selectedSlug ? (commodityDetailsCache[selectedSlug] ?? null) : null;

  const handleRefreshCatalog = useCallback(() => {
    inflightFilterKeysRef.current.clear();
    setStructuresByFilterKey({});
    setStructureDetailsCache({});
    setCommodityDetailsCache({});
    getCommodities()
      .then((res) => setCommodities(res.items))
      .catch(() => {
        // ignore
      });
    ensureStructuresFilter("", "");
  }, [ensureStructuresFilter]);

  const handleInspectStructure = useCallback(
    async (code: string): Promise<StructureDetail | null> => {
      if (structureDetailsCache[code]) return structureDetailsCache[code];
      try {
        const detail = await getStructureDetail(code);
        setStructureDetailsCache((prev) => ({ ...prev, [code]: detail }));
        return detail;
      } catch {
        return null;
      }
    },
    [structureDetailsCache],
  );

  const handleInspectCommodity = useCallback(
    async (slug: string): Promise<CommodityDetail | null> => {
      if (commodityDetailsCache[slug]) return commodityDetailsCache[slug];
      try {
        const detail = await getCommodityDetail(slug);
        setCommodityDetailsCache((prev) => ({ ...prev, [slug]: detail }));
        return detail;
      } catch {
        return null;
      }
    },
    [commodityDetailsCache],
  );

  function markDirty() {
    if (result != null) setIsStale(true);
  }

  function cancelInflightRecommendation() {
    requestSeqRef.current += 1;
    if (activeAbortRef.current) {
      activeAbortRef.current.abort();
      activeAbortRef.current = null;
    }
    setIsSubmitting(false);
    setIsExplanationLoading(false);
  }

  function handleSelectSlug(newSlug: string) {
    setSelectedSlug(newSlug);
    setOverrides({});
    markDirty();
  }

  function handleResetToPreset() {
    setOverrides({});
    setStorage({});
    setTransport({ handling_stress: "medium" });
    setParseReview(null);
    markDirty();
  }

  function handleEvaluateCommodityFromCatalog(slug: string) {
    cancelInflightRecommendation();
    setMode("preset");
    setSelectedSlug(slug);
    setOverrides({});
    setStorage({});
    setTransport({ handling_stress: "medium" });
    setParseReview(null);
    markDirty();
    setActiveTab("recommender");
    setRecommenderView("configure");
    safeScrollToTop();
  }

  function handleSelectRecentRun(requestId: string) {
    const match = recentRuns.find((r) => r.request_id === requestId);
    if (!match) return;
    setResult(match.response);
    setExplanationError(null);
    setIsExplanationLoading(false);
    setRecommenderView("report");
    safeScrollToTop();
  }

  async function handleRunParse() {
    if (parseText.trim().length < 3) return;
    cancelInflightRecommendation();
    setIsParsing(true);
    setParseError(null);
    setParseReview(null);

    try {
      const parsed = await parseDescription({ text: parseText.trim() });
      setParseReview(parsed);

      if (parsed.matched_preset && parsed.commodity_slug) {
        setMode("preset");
        setSelectedSlug(parsed.commodity_slug);
        setOverrides(cleanSparseObject(parsed.overrides));
      } else if (parsed.custom_food) {
        setMode("custom");
        setCustomFood({
          ...DEFAULT_CUSTOM_FOOD,
          ...cleanSparseObject(parsed.custom_food),
          physical_state: parsed.custom_food.physical_state,
          crush_sensitive: parsed.custom_food.crush_sensitive,
        });
        setOverrides({});
      }

      setStorage(cleanSparseObject(parsed.storage));
      setTransport({
        handling_stress: "medium",
        ...cleanSparseObject(parsed.transport),
      });
      if (parsed.jurisdiction) {
        setJurisdiction(parsed.jurisdiction);
      }
      markDirty();
    } catch (err: unknown) {
      if (err instanceof ApiClientError) {
        setParseError(`${err.message} (${err.code}, HTTP ${err.status})`);
      } else {
        setParseError(err instanceof Error ? err.message : "Failed to parse description");
      }
    } finally {
      setIsParsing(false);
    }
  }

  async function handleSubmitRecommendation() {
    const seq = ++requestSeqRef.current;
    activeAbortRef.current?.abort();
    const controller = new AbortController();
    activeAbortRef.current = controller;

    setIsSubmitting(true);
    setSubmitError(null);
    setExplanationError(null);
    setIsExplanationLoading(false);
    switchRecommenderView("report");

    const sum = priorities.protection + priorities.cost + priorities.sustainability;
    const safePriorities: PriorityWeights =
      sum > 0 ? priorities : DEFAULT_PRIORITIES;

    const basePayload: Omit<RecommendationRequest, "explain"> =
      mode === "preset"
        ? {
            commodity_slug: selectedSlug,
            overrides: cleanSparseObject(overrides),
            storage: cleanSparseObject(storage),
            transport: cleanSparseObject(transport),
            priorities: safePriorities,
            jurisdiction,
          }
        : {
            custom_food: customFood,
            storage: cleanSparseObject(storage),
            transport: cleanSparseObject(transport),
            priorities: safePriorities,
            jurisdiction,
          };

    // Phase A: fast deterministic rule engine + RAG citations (`explain: false`)
    let phaseAResult: RecommendationResponse;
    try {
      phaseAResult = await postRecommendations(
        { ...basePayload, explain: false },
        { signal: controller.signal },
      );
    } catch (err: unknown) {
      if (seq !== requestSeqRef.current || controller.signal.aborted || isAbortError(err)) {
        return;
      }
      if (err instanceof ApiClientError) {
        setSubmitError(`${err.message} (${err.code})`);
      } else {
        setSubmitError(err instanceof Error ? err.message : "Failed to compute recommendation");
      }
      setIsSubmitting(false);
      switchRecommenderView("configure");
      return;
    }

    if (seq !== requestSeqRef.current || controller.signal.aborted) {
      return;
    }

    setResult(phaseAResult);
    setRecentRuns((prev) => {
      const entry = buildRecentRunEntry(phaseAResult);
      const next = [entry, ...prev.filter((r) => r.request_id !== phaseAResult.request_id)].slice(
        0,
        MAX_RECENT_RUNS,
      );
      persistRecentRuns(next);
      return next;
    });
    setIsStale(false);
    setIsSubmitting(false);

    if (!explain || phaseAResult.status === "insufficient_data") {
      return;
    }

    // Phase B: async grounded explanation (`explain: true`), hitting backend catalog + RAG cache
    const phaseARequestId = phaseAResult.request_id;
    setIsExplanationLoading(true);
    try {
      const phaseBResult = await postRecommendations(
        { ...basePayload, explain: true },
        { signal: controller.signal },
      );
      if (seq !== requestSeqRef.current || controller.signal.aborted) {
        return;
      }
      // Sync hydrated explanation into BOTH recentRuns and active recommendation (if still viewing this run)
      setRecentRuns((prev) => {
        const next = prev.map((r) =>
          r.request_id === phaseBResult.request_id ? { ...r, response: phaseBResult } : r,
        );
        persistRecentRuns(next);
        return next;
      });
      setResult((curr) =>
        curr && (curr.request_id === phaseBResult.request_id || curr.request_id === phaseARequestId)
          ? phaseBResult
          : curr,
      );
    } catch (err: unknown) {
      if (seq !== requestSeqRef.current || controller.signal.aborted || isAbortError(err)) {
        return;
      }
      if (err instanceof ApiClientError) {
        setExplanationError(`${err.message} (${err.code})`);
      } else {
        setExplanationError(
          err instanceof Error ? err.message : "Failed to load grounded explanation",
        );
      }
    } finally {
      if (seq === requestSeqRef.current && !controller.signal.aborted) {
        setIsExplanationLoading(false);
      }
    }
  }

  return (
    <div className="relative min-h-screen bg-zinc-950 text-zinc-100 selection:bg-teal-500/30 selection:text-teal-200">
      <div
        aria-hidden="true"
        className="no-print pointer-events-none fixed inset-x-0 top-0 z-0 h-[440px]"
        style={{
          background:
            "radial-gradient(ellipse 75% 35% at 50% -10%, rgba(20, 184, 166, 0.14), transparent 70%)",
        }}
      />

      <div className="relative z-10">
        <Navbar
          activeTab={activeTab}
          onTabChange={switchTopTab}
          health={health}
          healthError={healthError}
        />

        <main className="mx-auto max-w-[1440px] px-4 py-6 sm:px-6 lg:px-8 lg:py-8">
          {activeTab === "recommender" ? (
            recommenderView === "configure" ? (
              <div
                key="recommender-configure"
                data-testid="configure-workspace"
                className="animate-fade-in-up mx-auto max-w-5xl space-y-5"
              >
                {submitError && (
                  <div
                    role="alert"
                    data-testid="configure-submit-error"
                    className="flex items-start gap-3 rounded-2xl border border-rose-500/35 bg-rose-950/45 p-4 text-xs text-rose-100 shadow-card"
                  >
                    <AlertOctagon className="mt-0.5 h-5 w-5 shrink-0 text-rose-300" />
                    <div className="min-w-0">
                      <p className="font-display text-sm font-semibold text-rose-50">
                        Recommendation Request Failed
                      </p>
                      <p className="mt-0.5 leading-relaxed text-rose-200/90">{submitError}</p>
                    </div>
                  </div>
                )}

                {result && (
                  <div
                    data-testid="resume-report-banner"
                    className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-teal-500/25 bg-zinc-900/80 px-4 py-3 text-xs shadow-card backdrop-blur-md"
                  >
                    <div className="flex flex-wrap items-center gap-2">
                      <CheckCircle2 className="h-4 w-4 shrink-0 text-teal-400" />
                      <span className="text-zinc-300">Latest evaluated report:</span>
                      <span className="rounded-md border border-teal-500/30 bg-teal-500/10 px-2 py-0.5 font-mono font-semibold text-teal-300">
                        {result.recommendation ? result.recommendation.code : result.status}
                      </span>
                      <span className="text-zinc-400">
                        for <strong className="font-medium text-zinc-200">{result.effective_profile.name}</strong>
                      </span>
                      {isStale && (
                        <span className="rounded-md border border-amber-500/30 bg-amber-500/10 px-1.5 py-0.5 font-mono text-[10px] text-amber-300">
                          inputs modified
                        </span>
                      )}
                    </div>

                    <button
                      type="button"
                      onClick={() => switchRecommenderView("report")}
                      className="inline-flex items-center gap-1.5 whitespace-nowrap rounded-xl border border-white/10 bg-zinc-800 px-3.5 py-1.5 text-xs font-medium text-zinc-50 shadow-pill transition-all duration-150 ease-out hover:border-teal-400/40 hover:bg-zinc-700/80"
                    >
                      <span>View Current Report →</span>
                      <ArrowRight className="h-3.5 w-3.5 text-teal-400" />
                    </button>
                  </div>
                )}

                <InputPanel
                  mode={mode}
                  onModeChange={(m) => {
                    setMode(m);
                    markDirty();
                  }}
                  commodities={commodities}
                  selectedSlug={selectedSlug}
                  onSelectSlug={handleSelectSlug}
                  selectedDetail={selectedDetail}
                  overrides={overrides}
                  onOverridesChange={(ov) => {
                    setOverrides(ov);
                    markDirty();
                  }}
                  onResetOverrides={() => {
                    setOverrides({});
                    markDirty();
                  }}
                  onResetToPreset={handleResetToPreset}
                  customFood={customFood}
                  onCustomFoodChange={(cf) => {
                    setCustomFood(cf);
                    markDirty();
                  }}
                  storage={storage}
                  onStorageChange={(st) => {
                    setStorage(st);
                    markDirty();
                  }}
                  transport={transport}
                  onTransportChange={(tr) => {
                    setTransport(tr);
                    markDirty();
                  }}
                  jurisdiction={jurisdiction}
                  onJurisdictionChange={(j) => {
                    setJurisdiction(j);
                    markDirty();
                  }}
                  priorities={priorities}
                  onPrioritiesChange={(pr) => {
                    setPriorities(pr);
                    markDirty();
                  }}
                  explain={explain}
                  onExplainChange={(v) => {
                    setExplain(v);
                    markDirty();
                  }}
                  parseText={parseText}
                  onParseTextChange={setParseText}
                  onRunParse={handleRunParse}
                  isParsing={isParsing}
                  parseError={parseError}
                  parseReview={parseReview}
                  onDismissParseReview={() => setParseReview(null)}
                  onSubmitRecommendation={handleSubmitRecommendation}
                  isSubmitting={isSubmitting}
                  isStale={isStale}
                />
              </div>
            ) : (
              <div
                key="recommender-report"
                data-testid="report-workspace"
                className="animate-fade-in-up mx-auto max-w-6xl"
              >
                <ResultsDashboard
                  result={result}
                  isLoading={isSubmitting}
                  error={submitError}
                  isExplanationLoading={isExplanationLoading}
                  explanationError={explanationError}
                  onEditInputs={() => switchRecommenderView("configure")}
                  recentRuns={recentRuns}
                  onSelectRecentRun={handleSelectRecentRun}
                />
              </div>
            )
          ) : (
            <div className="animate-fade-in-up">
              <CatalogBrowser
                commodities={commodities}
                structuresByFilterKey={structuresByFilterKey}
                loadingStructures={loadingStructures}
                catalogError={catalogError}
                onEnsureStructuresFilter={ensureStructuresFilter}
                onRefreshCatalog={handleRefreshCatalog}
                onInspectStructure={handleInspectStructure}
                onInspectCommodity={handleInspectCommodity}
                onEvaluateCommodity={handleEvaluateCommodityFromCatalog}
              />
            </div>
          )}
        </main>
      </div>
    </div>
  );
}
