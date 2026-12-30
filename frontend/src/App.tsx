import { useEffect, useState } from "react";
import {
  ApiClientError,
  getCommodities,
  getCommodityDetail,
  getHealth,
  parseDescription,
  postRecommendations,
} from "./api/client";
import { CatalogBrowser } from "./components/CatalogBrowser";
import { InputPanel, type InputMode } from "./components/InputPanel";
import { Navbar, type ActiveTab } from "./components/Navbar";
import { ResultsDashboard } from "./components/ResultsDashboard";
import type {
  CommodityDetail,
  CommodityListItem,
  CustomFoodInput,
  FoodOverrides,
  HealthResponse,
  Jurisdiction,
  ParseResponse,
  PriorityWeights,
  RecommendationRequest,
  RecommendationResponse,
  StorageInput,
  TransportInput,
} from "./types/api";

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

export default function App() {
  const [activeTab, setActiveTab] = useState<ActiveTab>("recommender");
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [healthError, setHealthError] = useState(false);

  const [commodities, setCommodities] = useState<CommodityListItem[]>([]);
  const [mode, setMode] = useState<InputMode>("preset");
  const [selectedSlug, setSelectedSlug] = useState<string>("potato-chips");
  const [selectedDetail, setSelectedDetail] = useState<CommodityDetail | null>(null);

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

  // Results state
  const [result, setResult] = useState<RecommendationResponse | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [submitError, setSubmitError] = useState<string | null>(null);
  const [isStale, setIsStale] = useState(false);

  // Initial load: health + commodities list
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
        // surfaced when submitting if backend is offline
      });

    return () => {
      mounted = false;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  // Load selected preset detail whenever selectedSlug changes in preset mode
  useEffect(() => {
    if (!selectedSlug) return;
    let active = true;
    getCommodityDetail(selectedSlug)
      .then((d) => {
        if (active) setSelectedDetail(d);
      })
      .catch(() => {
        if (active) setSelectedDetail(null);
      });
    return () => {
      active = false;
    };
  }, [selectedSlug]);

  function markDirty() {
    if (result != null) setIsStale(true);
  }

  function handleSelectSlug(newSlug: string) {
    setSelectedSlug(newSlug);
    setOverrides({});
    markDirty();
  }

  async function handleRunParse() {
    if (parseText.trim().length < 3) return;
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
    setIsSubmitting(true);
    setSubmitError(null);

    const sum = priorities.protection + priorities.cost + priorities.sustainability;
    const safePriorities: PriorityWeights =
      sum > 0 ? priorities : DEFAULT_PRIORITIES;

    const payload: RecommendationRequest =
      mode === "preset"
        ? {
            commodity_slug: selectedSlug,
            overrides: cleanSparseObject(overrides),
            storage: cleanSparseObject(storage),
            transport: cleanSparseObject(transport),
            priorities: safePriorities,
            jurisdiction,
            explain,
          }
        : {
            custom_food: customFood,
            storage: cleanSparseObject(storage),
            transport: cleanSparseObject(transport),
            priorities: safePriorities,
            jurisdiction,
            explain,
          };

    try {
      const res = await postRecommendations(payload);
      setResult(res);
      setIsStale(false);
    } catch (err: unknown) {
      if (err instanceof ApiClientError) {
        setSubmitError(`${err.message} (${err.code})`);
      } else {
        setSubmitError(err instanceof Error ? err.message : "Failed to compute recommendation");
      }
    } finally {
      setIsSubmitting(false);
    }
  }

  return (
    <div className="min-h-screen bg-slate-50 text-slate-900">
      <Navbar
        activeTab={activeTab}
        onTabChange={setActiveTab}
        health={health}
        healthError={healthError}
      />

      <main className="mx-auto max-w-7xl px-4 py-6 sm:px-6">
        {activeTab === "recommender" ? (
          <div className="grid items-start gap-6 lg:grid-cols-12">
            <div className="lg:col-span-4">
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

            <div className="lg:col-span-8">
              <ResultsDashboard
                result={result}
                isLoading={isSubmitting}
                error={submitError}
              />
            </div>
          </div>
        ) : (
          <CatalogBrowser commodities={commodities} />
        )}
      </main>
    </div>
  );
}
