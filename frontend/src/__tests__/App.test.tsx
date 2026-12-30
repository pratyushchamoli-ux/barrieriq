import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import App from "../App";
import type {
  CommodityDetail,
  CommodityList,
  HealthResponse,
  ParseResponse,
  RecommendationResponse,
  StructureList,
} from "../types/api";

const MOCK_HEALTH: HealthResponse = {
  status: "ok",
  database: { status: "ok", detail: null },
  vector_store: { status: "ok", detail: "1249 chunks indexed" },
  llm: { status: "ok", detail: "gemini:gemini-4-hydrogen" },
  versions: { engine: "1.0.0", ruleset: "r1.0", data: "d1.0" },
};

const MOCK_COMMODITIES: CommodityList = {
  items: [
    {
      id: 1,
      slug: "potato-chips",
      name: "Potato chips (crisps)",
      category: "snack",
      physical_state: "solid",
    },
    {
      id: 2,
      slug: "whole-milk-uht",
      name: "UHT whole milk",
      category: "dairy",
      physical_state: "liquid",
    },
  ],
};

const MOCK_CHIPS_DETAIL: CommodityDetail = {
  id: 1,
  slug: "potato-chips",
  name: "Potato chips (crisps)",
  category: "snack",
  physical_state: "solid",
  moisture_pct: 1.86,
  water_activity: 0.3,
  fat_pct: 33.98,
  ph_min: null,
  ph_max: null,
  respiration_rate: null,
  respiration_ref_temp_c: null,
  sensitivities: {
    oxygen: "high",
    moisture: "high",
    light: "high",
    crush_sensitive: true,
  },
  default_storage: {
    type: "ambient",
    temp_c: 22.5,
    rh_pct: null,
    shelf_life_days: null,
  },
  spoilage_modes: ["oxidative rancidity", "loss of crispness"],
  req_otr_min: null,
  req_otr_max: 10.0,
  req_wvtr_max: 3.0,
  source: "USDA FDC + CIRCULABILITY",
};

const MOCK_CHIPS_RECOMMENDATION: RecommendationResponse = {
  request_id: "a7e61207637d",
  status: "ok",
  versions: { engine: "1.0.0", ruleset: "r1.0", data: "d1.0" },
  effective_profile: {
    commodity_slug: "potato-chips",
    name: "Potato chips (crisps)",
    category: "snack",
    is_custom: false,
    physical_state: "solid",
    physical_state_overridden: false,
    moisture_pct: 1.86,
    water_activity: 0.3,
    fat_pct: 33.98,
    ph_min: null,
    ph_max: null,
    respiration_rate: null,
    sensitivities: {
      oxygen: "high",
      moisture: "high",
      light: "high",
      crush_sensitive: true,
    },
    storage_type: "ambient",
    storage_temp_c: 22.5,
    storage_rh_pct: 65.0,
    target_shelf_life_days: 120,
    min_expected_temp_c: 22.5,
    max_expected_temp_c: 22.5,
    rh_eff_pct: 65.0,
    handling_stress: "medium",
    transport_refrigerated: null,
    jurisdiction: "FSSAI",
    req_otr_min: null,
    req_otr_max: 10.0,
    req_wvtr_max: 3.0,
    field_origins: { physical_state: "preset" },
  },
  recommendation: {
    code: "BOPP/MetPET/LDPE",
    name: "BOPP / Metallised PET / LDPE high-barrier snack pouch",
    format_type: "flexible_pouch",
    layers: [
      { position: 1, material: "BOPP", thickness_um: 20, function: "print_moisture" },
      { position: 2, material: "MetPET", thickness_um: 12, function: "gas_light_barrier" },
      { position: 3, material: "LDPE", thickness_um: 30, function: "sealant_food_contact" },
    ],
    total_thickness_um: 62,
    targets: { otr_min: null, otr_max: 10.0, wvtr_max: 3.0 },
    achieved: { otr_effective: 5.0, otr_23c_humid: 5.0, wvtr: 2.0 },
    sealability: "excellent",
    light_barrier: "full",
    puncture_strength_n: null,
    map: {
      mode: "map_gas_flush",
      gas_label: "flush_gas",
      o2_pct: 0,
      co2_pct: 0,
      n2_pct: 100,
      literature_source: "Linde MAPAX Brochure p. 55 (100% N2)",
    },
    shelf_life: {
      documented_days: 20,
      target_days: 120,
      status: "below_target",
    },
    cost_tier: 3,
    sustainability: { score: 20, grade: "E", recyclability_note: "Code 7 multi-material" },
    evidence_level: "optimal",
    score: {
      total: 47.44,
      protection: 0.527,
      cost: 0.5,
      sustainability: 0.2,
      evidence_factor: 1.0,
      barrier_margin: 0.2386,
      compatibility_subscore: 1.0,
      shelf_life_margin: 0.2917,
      mechanical_subscore: 0.7,
      weights: [0.5, 0.3, 0.2],
    },
    safety_flags: [],
    known_failure_modes: [],
    audit_notes: [],
    contrast_reason: null,
  },
  alternatives: [
    {
      code: "PET/Al/CPP",
      name: "PET / Aluminium Foil / CPP pouch",
      format_type: "flexible_pouch",
      layers: [
        { position: 1, material: "PET", thickness_um: 12, function: "outer" },
        { position: 2, material: "Al", thickness_um: 9, function: "barrier" },
        { position: 3, material: "CPP", thickness_um: 50, function: "sealant_food_contact" },
      ],
      total_thickness_um: 71,
      targets: { otr_min: null, otr_max: 10.0, wvtr_max: 3.0 },
      achieved: { otr_effective: 0.0, otr_23c_humid: 0.0, wvtr: 0.0 },
      sealability: "excellent",
      light_barrier: "full",
      puncture_strength_n: 20,
      map: {
        mode: "ambient_air",
        gas_label: "none",
        o2_pct: null,
        co2_pct: null,
        n2_pct: null,
        literature_source: null,
      },
      shelf_life: { documented_days: null, target_days: 120, status: "unverified" },
      cost_tier: 5,
      sustainability: { score: 10, grade: "E", recyclability_note: null },
      evidence_level: "inferred",
      score: {
        total: 20.1,
        protection: 0.63,
        cost: 0.0,
        sustainability: 0.1,
        evidence_factor: 0.6,
        barrier_margin: 1.0,
        compatibility_subscore: 0.3,
        shelf_life_margin: 0.25,
        mechanical_subscore: 1.0,
        weights: [0.5, 0.3, 0.2],
      },
      safety_flags: [],
      known_failure_modes: [],
      audit_notes: [],
      contrast_reason: "maximum_protection",
    },
  ],
  ranked_candidates: [],
  rejected: [
    {
      code: "BOPP/MetPET/LDPE",
      rule_id: "R11_CRUSH",
      mode: "vacuum",
      measured: "vacuum",
      limit: "non_vacuum",
      message: "Vacuum would crush crush-sensitive product",
    },
    {
      code: "LDPE-MONO-30",
      rule_id: "R01_VETO",
      mode: null,
      measured: "unsuitable",
      limit: "suitable",
      message: "Explicit unsuitable veto for potato-chips: moisture ingress and rancidity",
    },
  ],
  safety_flags: [
    {
      flag: "LOW_ACID_AMBIENT",
      message: "Simulated safety flag check for UI banner verification",
      ph_unverified: true,
    },
  ],
  warnings: [
    "Documented shelf life (20 days) is below requested 120 days; accelerated shelf-life validation required",
  ],
  alternatives_note: "Fewer than two genuine contrast alternatives",
  explanation_mode: "llm_grounded",
  explanation: {
    summary: "BOPP/MetPET/LDPE flexible_pouch is selected for Potato chips (crisps) with 100% N2 flush.",
    barrier_rationale: "Achieves OTR 5.0 <= 10.0 and WVTR 2.0 <= 3.0 with full light barrier.",
    map_rationale: "Uses map_gas_flush with 100% N2; vacuum vetoed by R11_CRUSH.",
    safety_notes: ["Confirm FSSAI converter migration CoC."],
    tradeoffs_vs_alternatives: ["PET/Al/CPP provides zero permeation at higher cost tier 5."],
    cited_chunk_ids: ["linde_p81_c00"],
  },
  citations: [
    {
      chunk_id: "linde_p81_c00",
      source_file: "Linde_MAPAX_Brochure_EN.pdf",
      page_number: 81,
      doc_type: "pdf_map",
      title: "Nitrogen",
      excerpt: "Nitrogen N2 is an inert gas with low solubility in water used to prevent rancidity.",
      relevance_score: 0.72,
      topic: "map_atmosphere",
    },
    {
      chunk_id: "fssai_p11_c00",
      source_file: "FSSAI_Packaging_Regulations_2018.pdf",
      page_number: 11,
      doc_type: "pdf_regulation",
      title: "Schedule IV",
      excerpt: "Flexible packaging material based on polyester, polypropylene, and polyethylene.",
      relevance_score: 0.61,
      topic: "regulation",
    },
  ],
};

const ALL_STRUCTURES: StructureList = {
  items: [
    {
      id: 1,
      code: "BOPP/MetPET/LDPE",
      name: "Metallised snack pouch",
      format_type: "flexible_pouch",
      compatible_states: ["solid", "powder"],
      total_thickness_um: 62,
      otr_dry: 5.0,
      otr_wet: null,
      wvtr: 2.0,
      light_barrier: "full",
      sealability: "excellent",
      cost_tier: 3,
      sustainability_score: 20,
      compliance: ["FSSAI", "FDA"],
      atmosphere_modes: ["ambient_air", "vacuum", "map_gas_flush"],
    },
    {
      id: 2,
      code: "LDPE/BOARD/LDPE/AL/LDPE-CARTON",
      name: "Aseptic liquid paperboard brick carton",
      format_type: "aseptic_carton",
      compatible_states: ["liquid"],
      total_thickness_um: 280,
      otr_dry: 0.05,
      otr_wet: null,
      wvtr: 0.2,
      light_barrier: "full",
      sealability: "excellent",
      cost_tier: 4,
      sustainability_score: 35,
      compliance: ["FSSAI", "FDA"],
      atmosphere_modes: ["aseptic", "ambient_air"],
    },
  ],
};

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

describe("BarrierIQ Frontend Workspace", () => {
  const fetchMock = vi.fn();

  beforeEach(() => {
    fetchMock.mockReset();
    window.sessionStorage.clear();
    vi.stubGlobal("fetch", fetchMock);
  });

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  function installBaseHandlers(overrides?: (url: string, init?: RequestInit) => Response | null) {
    fetchMock.mockImplementation(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      if (overrides) {
        const custom = overrides(url, init);
        if (custom) return custom;
      }
      if (url.endsWith("/api/v1/health")) return jsonResponse(MOCK_HEALTH);
      if (url.endsWith("/api/v1/commodities")) return jsonResponse(MOCK_COMMODITIES);
      if (url.includes("/api/v1/commodities/")) return jsonResponse(MOCK_CHIPS_DETAIL);
      if (url.includes("/api/v1/packaging-structures")) {
        const u = new URL(url);
        const fmt = u.searchParams.get("format_type");
        const st = u.searchParams.get("physical_state");
        const filtered = ALL_STRUCTURES.items.filter(
          (i) =>
            (!fmt || i.format_type === fmt) &&
            (!st || i.compatible_states.includes(st as "solid" | "liquid")),
        );
        return jsonResponse({ items: filtered });
      }
      if (url.endsWith("/api/v1/recommendations")) {
        const body = JSON.parse(String(init?.body ?? "{}"));
        if (body.explain === false) {
          return jsonResponse({
            ...MOCK_CHIPS_RECOMMENDATION,
            explanation_mode: "none",
            explanation: null,
          });
        }
        return jsonResponse(MOCK_CHIPS_RECOMMENDATION);
      }
      return jsonResponse({ error: { code: "not_found", message: "Not mocked" } }, 404);
    });
  }

  it("renders preset recommendation flow with primary card, MAP bar, safety flags, citations, and expandable rejection trace", async () => {
    installBaseHandlers();
    const user = userEvent.setup();
    render(<App />);

    await waitFor(() => {
      expect(screen.getByTestId("health-indicator")).toHaveTextContent("System Ready");
    });

    await user.click(screen.getByRole("button", { name: /Get Recommendation/i }));

    const primaryCard = await screen.findByTestId("primary-recommendation-card");
    expect(primaryCard).toHaveTextContent("BOPP/MetPET/LDPE");
    expect(primaryCard).toHaveTextContent("flexible pouch");
    expect(primaryCard).toHaveTextContent("Documented · Optimal");
    expect(primaryCard).toHaveTextContent("Food Contact");

    // MAP bar
    const mapPanel = screen.getByTestId("map-gas-panel");
    expect(mapPanel).toHaveTextContent("map_gas_flush");
    expect(screen.getByTestId("map-stacked-bar")).toHaveTextContent("N₂ 100%");

    // Safety flag & warning banner
    expect(screen.getByTestId("safety-flag-LOW_ACID_AMBIENT")).toHaveTextContent(
      "pH Unverified · Conservative Low-Acid Rule",
    );
    expect(screen.getByTestId("engine-warning-card")).toHaveTextContent(
      "accelerated shelf-life validation required",
    );

    // Grounded explanation & highlighted citation on Rationale & Evidence sub-tab (hydrates via Phase B)
    await user.click(screen.getByRole("tab", { name: /Rationale & Evidence/i }));
    await waitFor(() => {
      expect(screen.getByTestId("explanation-mode-badge")).toHaveTextContent("LLM Grounded");
    });
    const citedCard = screen.getByTestId("citation-linde_p81_c00");
    expect(citedCard).toHaveTextContent("Referenced in Explanation");
    expect(citedCard).toHaveTextContent("Linde_MAPAX_Brochure_EN.pdf");

    // Alternatives & Rejected Candidates Audit Trace sub-tab
    await user.click(screen.getByRole("tab", { name: /Alternatives & Audit/i }));
    const rejSection = screen.getByTestId("rejected-audit-section");
    expect(rejSection).toHaveTextContent("R11_CRUSH");
    expect(rejSection).toHaveTextContent("LDPE-MONO-30");

    // Collapse & re-expand audit trace toggle
    const toggleBtn = within(rejSection).getByRole("button", { name: /Rejected Candidates Audit Trace/i });
    await user.click(toggleBtn);
    expect(rejSection).not.toHaveTextContent("LDPE-MONO-30");
    await user.click(toggleBtn);
    expect(rejSection).toHaveTextContent("LDPE-MONO-30");
  });

  it("handles POST /api/v1/parse confirmation banner before submitting to /recommendations and handles 503 gracefully", async () => {
    const mockParsed: ParseResponse = {
      matched_preset: false,
      commodity_slug: null,
      overrides: {},
      custom_food: {
        name: "Crispy fried banana chips",
        category: "snack",
        physical_state: "solid",
        crush_sensitive: true,
        moisture_sensitivity: "high",
        light_sensitivity: "low",
      },
      storage: { type: "ambient", shelf_life_days: 180 },
      transport: {},
      jurisdiction: "FSSAI",
      assumptions: ["Converted 6 months to 180 days"],
      missing_fields: ["water_activity", "req_otr_max"],
      unmapped_notes: [],
      requires_confirmation: true,
    };

    let parseShould503 = true;
    let recommendationCalls = 0;

    installBaseHandlers((url, init) => {
      if (url.endsWith("/api/v1/parse")) {
        if (parseShould503) {
          return jsonResponse(
            { error: { code: "llm_unavailable", message: "GEMINI_API_KEY not set", details: null } },
            503,
          );
        }
        return jsonResponse(mockParsed);
      }
      if (url.endsWith("/api/v1/recommendations")) {
        recommendationCalls += 1;
        const reqBody = JSON.parse(String(init?.body ?? "{}"));
        expect(reqBody.custom_food?.name).toBe("Crispy fried banana chips");
        expect(reqBody.custom_food?.crush_sensitive).toBe(true);
        expect(reqBody.storage?.shelf_life_days).toBe(180);
        return jsonResponse(MOCK_CHIPS_RECOMMENDATION);
      }
      return null;
    });

    const user = userEvent.setup();
    render(<App />);

    // 1. Graceful 503 check
    const textarea = screen.getByLabelText(/Natural-language food description/i);
    await user.type(textarea, "Crispy fried banana chips for 6 months in India");
    await user.click(screen.getByRole("button", { name: /Parse Description/i }));

    expect(await screen.findByTestId("parse-error-notice")).toHaveTextContent("llm_unavailable");

    // 2. Successful parse -> shows confirmation banner WITHOUT auto-submitting recommendations
    parseShould503 = false;
    await user.click(screen.getByRole("button", { name: /Parse Description/i }));

    const reviewBanner = await screen.findByTestId("parse-review-banner");
    expect(reviewBanner).toHaveTextContent("Converted 6 months to 180 days");
    expect(reviewBanner).toHaveTextContent("water_activity");
    expect(recommendationCalls).toBe(0);

    // 3. User reviews and clicks Get Recommendation (Phase A explain=false + Phase B explain=true)
    await user.click(screen.getByRole("button", { name: /Get Recommendation/i }));
    await waitFor(() => expect(recommendationCalls).toBe(2));
  });

  it("renders no_feasible_solution with active safety flags and auto-expanded rejection audit trace", async () => {
    const noFeasible: RecommendationResponse = {
      ...MOCK_CHIPS_RECOMMENDATION,
      status: "no_feasible_solution",
      recommendation: null,
      alternatives: [],
      ranked_candidates: [],
      safety_flags: [
        {
          flag: "LOW_ACID_AMBIENT",
          message: "Ambient storage with high water activity requires validated thermal process",
          ph_unverified: false,
        },
      ],
    };

    installBaseHandlers((url) => {
      if (url.endsWith("/api/v1/recommendations")) return jsonResponse(noFeasible);
      return null;
    });

    const user = userEvent.setup();
    render(<App />);

    await user.click(screen.getByRole("button", { name: /Get Recommendation/i }));

    expect(await screen.findByTestId("empty-solution-card")).toHaveTextContent(
      "No Feasible Packaging Structure Found",
    );
    expect(screen.getByTestId("safety-flag-LOW_ACID_AMBIENT")).toBeInTheDocument();

    // Rejection audit table is auto-expanded when status === "no_feasible_solution"
    const rejSection = screen.getByTestId("rejected-audit-section");
    expect(rejSection).toHaveTextContent("LDPE-MONO-30");
    expect(rejSection).toHaveTextContent("R01_VETO");
  });

  it("filters packaging structures in the Material & Commodity Catalog tab by format_type and physical_state", async () => {
    installBaseHandlers();
    const user = userEvent.setup();
    render(<App />);

    await user.click(screen.getByRole("button", { name: /Material & Commodity Catalog/i }));

    const table = await screen.findByTestId("catalog-structures-table");
    expect(table).toHaveTextContent("BOPP/MetPET/LDPE");
    expect(table).toHaveTextContent("LDPE/BOARD/LDPE/AL/LDPE-CARTON");

    // Filter by format_type = aseptic_carton
    await user.selectOptions(screen.getByLabelText(/Format Type:/i), "aseptic_carton");
    await waitFor(() => {
      expect(screen.getByTestId("catalog-structures-table")).not.toHaveTextContent("BOPP/MetPET/LDPE");
    });
    expect(screen.getByTestId("catalog-structures-table")).toHaveTextContent(
      "LDPE/BOARD/LDPE/AL/LDPE-CARTON",
    );

    // Filter by physical_state = liquid
    await user.selectOptions(screen.getByLabelText(/Physical State:/i), "liquid");
    await waitFor(() => {
      expect(fetchMock).toHaveBeenCalledWith(
        expect.stringContaining("format_type=aseptic_carton&physical_state=liquid"),
        expect.anything(),
      );
    });
  });

  it("supports explain=false ('Explanation Off') and slash-delimited structure detail inspection", async () => {
    installBaseHandlers((url, init) => {
      if (url.includes("/api/v1/packaging-structures/BOPP/MetPET/LDPE")) {
        return jsonResponse({
          ...ALL_STRUCTURES.items[0],
          layers: [
            { position: 1, material: "BOPP", thickness_um: 20, function: "print" },
            { position: 2, material: "MetPET", thickness_um: 12, function: "barrier" },
            { position: 3, material: "LDPE", thickness_um: 30, function: "sealant_food_contact" },
          ],
          humidity_sensitive: false,
          temp_min_c: -20,
          temp_max_c: 65,
          fat_acid_safe: true,
          puncture_strength_n: null,
          recyclability_note: "Code 7",
          source: "Food Packaging Technology Table 7.4",
        });
      }
      if (url.endsWith("/api/v1/recommendations")) {
        const body = JSON.parse(String(init?.body ?? "{}"));
        expect(body.explain).toBe(false);
        return jsonResponse({
          ...MOCK_CHIPS_RECOMMENDATION,
          explanation_mode: "none",
          explanation: null,
        });
      }
      return null;
    });

    const user = userEvent.setup();
    render(<App />);

    // Uncheck AI Grounded Explanation and submit
    await user.click(screen.getByRole("checkbox", { name: /AI Grounded Explanation/i }));
    await user.click(screen.getByRole("button", { name: /Get Recommendation/i }));

    await screen.findByTestId("primary-recommendation-card");
    await user.click(screen.getByRole("tab", { name: /Rationale & Evidence/i }));
    expect(await screen.findByTestId("explanation-mode-badge")).toHaveTextContent("Explanation Off");

    // Inspect slash-delimited structure detail in Catalog
    await user.click(screen.getByRole("button", { name: /Material & Commodity Catalog/i }));
    const rowCell = await screen.findByText("BOPP/MetPET/LDPE");
    await user.click(rowCell);

    expect(await screen.findByText(/Food Packaging Technology Table 7.4/i)).toBeInTheDocument();
  });

  it("renders Phase A immediately with explanation skeleton, cancels stale Phase B on re-submit, and hydrates newest Phase B", async () => {
    const phaseBResolvers: Array<{
      resolve: (res: Response) => void;
      signal?: AbortSignal | null;
      shelfLifeDays?: number;
    }> = [];

    installBaseHandlers((url, init) => {
      if (url.endsWith("/api/v1/recommendations")) {
        const body = JSON.parse(String(init?.body ?? "{}"));
        if (body.explain === false) {
          return jsonResponse({
            ...MOCK_CHIPS_RECOMMENDATION,
            explanation_mode: "none",
            explanation: null,
          });
        }
        // Phase B (explain === true): hold open until test resolves it
        return new Promise<Response>((resolve) => {
          phaseBResolvers.push({
            resolve,
            signal: init?.signal,
            shelfLifeDays: body.storage?.shelf_life_days,
          });
        }) as unknown as Response;
      }
      return null;
    });

    const user = userEvent.setup();
    render(<App />);

    // 1. Trigger first recommendation: Phase A renders immediately while Phase B shows skeleton
    await user.click(screen.getByRole("button", { name: /Get Recommendation/i }));

    expect(await screen.findByTestId("primary-recommendation-card")).toHaveTextContent("BOPP/MetPET/LDPE");
    expect(screen.getByTestId("map-stacked-bar")).toHaveTextContent("N₂ 100%");

    await user.click(screen.getByRole("tab", { name: /Rationale & Evidence/i }));
    expect(screen.getByTestId("citation-linde_p81_c00")).toBeInTheDocument();
    expect(screen.getByTestId("explanation-loading-skeleton")).toBeInTheDocument();
    expect(screen.getByTestId("explanation-mode-badge")).toHaveTextContent("Generating Explanation…");
    expect(phaseBResolvers.length).toBe(1);

    // 2. Return to Configure and re-submit with updated shelf life BEFORE first Phase B resolves -> aborts first Phase B
    await user.click(screen.getByRole("button", { name: /← Edit Inputs/i }));
    const shelfInput = screen.getByLabelText(/Target Shelf Life/i);
    await user.clear(shelfInput);
    await user.type(shelfInput, "180");
    await user.click(screen.getByRole("button", { name: /Get Recommendation/i }));

    await screen.findByTestId("primary-recommendation-card");
    await waitFor(() => expect(phaseBResolvers.length).toBe(2));
    expect(phaseBResolvers[0].signal?.aborted).toBe(true);

    await user.click(screen.getByRole("tab", { name: /Rationale & Evidence/i }));

    // Resolve stale first Phase B with wrong text — must be ignored!
    phaseBResolvers[0].resolve(
      jsonResponse({
        ...MOCK_CHIPS_RECOMMENDATION,
        explanation_mode: "llm_grounded",
        explanation: {
          ...MOCK_CHIPS_RECOMMENDATION.explanation!,
          summary: "STALE_PHASE_B_SHOULD_BE_IGNORED",
        },
      }),
    );

    // Resolve second (active) Phase B -> hydrates cleanly
    phaseBResolvers[1].resolve(
      jsonResponse({
        ...MOCK_CHIPS_RECOMMENDATION,
        explanation_mode: "llm_grounded",
        explanation: {
          ...MOCK_CHIPS_RECOMMENDATION.explanation!,
          summary: "FRESH_180_DAY_GROUNDED_SUMMARY",
        },
      }),
    );

    await waitFor(() => {
      expect(screen.getByTestId("explanation-mode-badge")).toHaveTextContent("LLM Grounded");
    });
    expect(screen.getByTestId("explanation-panel")).toHaveTextContent("FRESH_180_DAY_GROUNDED_SUMMARY");
    expect(screen.getByTestId("explanation-panel")).not.toHaveTextContent("STALE_PHASE_B_SHOULD_BE_IGNORED");
  });

  it("switches between Packaging Recommender and Material & Commodity Catalog instantly without re-fetching", async () => {
    let commoditiesFetches = 0;
    let structuresFetches = 0;

    installBaseHandlers((url) => {
      if (url.endsWith("/api/v1/commodities")) {
        commoditiesFetches += 1;
        return jsonResponse(MOCK_COMMODITIES);
      }
      if (url.endsWith("/api/v1/packaging-structures")) {
        structuresFetches += 1;
        return jsonResponse(ALL_STRUCTURES);
      }
      return null;
    });

    const user = userEvent.setup();
    render(<App />);

    await waitFor(() => {
      expect(commoditiesFetches).toBe(1);
      expect(structuresFetches).toBe(1);
    });

    // Switch back and forth multiple times — zero additional fetches
    await user.click(screen.getByRole("button", { name: /Material & Commodity Catalog/i }));
    expect(await screen.findByTestId("catalog-structures-table")).toHaveTextContent("BOPP/MetPET/LDPE");

    await user.click(screen.getByRole("button", { name: /Packaging Recommender/i }));
    await user.click(screen.getByRole("button", { name: /Material & Commodity Catalog/i }));
    expect(screen.getByTestId("catalog-structures-table")).toHaveTextContent("LDPE/BOARD/LDPE/AL/LDPE-CARTON");

    expect(commoditiesFetches).toBe(1);
    expect(structuresFetches).toBe(1);
  });

  it("guides Configure -> Report sub-tabs -> Edit Inputs -> View Current Report while preserving form state and recovering on Phase A error", async () => {
    let failPhaseAOnce = true;
    let recommendationCalls = 0;

    installBaseHandlers((url, init) => {
      if (url.endsWith("/api/v1/recommendations")) {
        recommendationCalls += 1;
        if (failPhaseAOnce) {
          failPhaseAOnce = false;
          return jsonResponse(
            { error: { code: "db_unavailable", message: "Neon connection timeout", details: null } },
            503,
          );
        }
        const body = JSON.parse(String(init?.body ?? "{}"));
        if (body.explain === false) {
          return jsonResponse({
            ...MOCK_CHIPS_RECOMMENDATION,
            explanation_mode: "none",
            explanation: null,
          });
        }
        return jsonResponse(MOCK_CHIPS_RECOMMENDATION);
      }
      return null;
    });

    const user = userEvent.setup();
    render(<App />);

    // 1. Initial load shows Configure view only (no side-by-side Report dashboard)
    expect(screen.getByTestId("configure-workspace")).toBeInTheDocument();
    expect(screen.queryByTestId("report-workspace")).not.toBeInTheDocument();
    expect(screen.queryByTestId("primary-recommendation-card")).not.toBeInTheDocument();

    // Enter shelf life so we can verify form preservation across Configure <-> Report transitions
    const shelfInput = screen.getByLabelText(/Target Shelf Life/i);
    await user.type(shelfInput, "120");

    // 2. Phase A error returns automatically to Configure with error alert visible
    await user.click(screen.getByRole("button", { name: /Get Recommendation/i }));
    expect(await screen.findByTestId("configure-submit-error")).toHaveTextContent(
      "Neon connection timeout",
    );
    expect(screen.getByTestId("configure-workspace")).toBeInTheDocument();
    expect(recommendationCalls).toBe(1);

    // 3. Retry succeeds -> transitions to Report view on the Decision sub-tab
    await user.click(screen.getByRole("button", { name: /Get Recommendation/i }));
    expect(await screen.findByTestId("report-workspace")).toBeInTheDocument();
    expect(screen.queryByTestId("configure-workspace")).not.toBeInTheDocument();

    const decisionTab = screen.getByRole("tab", { name: /^Decision$/i });
    expect(decisionTab).toHaveAttribute("aria-selected", "true");
    expect(screen.getByTestId("primary-recommendation-card")).toHaveTextContent("BOPP/MetPET/LDPE");
    await waitFor(() => expect(recommendationCalls).toBe(3)); // 1 failed + Phase A + Phase B

    // Switch through Rationale & Evidence and Alternatives & Audit sub-tabs
    await user.click(screen.getByRole("tab", { name: /Rationale & Evidence/i }));
    expect(await screen.findByTestId("explanation-panel")).toBeInTheDocument();

    await user.click(screen.getByRole("tab", { name: /Alternatives & Audit/i }));
    expect(screen.getByTestId("alternatives-section")).toHaveTextContent("PET/Al/CPP");
    expect(screen.getByTestId("rejected-audit-section")).toHaveTextContent("R11_CRUSH");

    // Navbar Catalog switch and back preserves Report view
    await user.click(screen.getByRole("button", { name: /Material & Commodity Catalog/i }));
    expect(await screen.findByTestId("catalog-structures-table")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: /Packaging Recommender/i }));
    expect(screen.getByTestId("report-workspace")).toBeInTheDocument();

    // 4. Clicking ← Edit Inputs returns to Configure with form state + View Current Report → banner
    await user.click(screen.getByRole("button", { name: /← Edit Inputs/i }));
    expect(screen.getByTestId("configure-workspace")).toBeInTheDocument();
    expect(screen.getByLabelText(/Target Shelf Life/i)).toHaveValue(120);

    const resumeBanner = screen.getByTestId("resume-report-banner");
    expect(resumeBanner).toHaveTextContent("BOPP/MetPET/LDPE");

    await user.click(screen.getByRole("button", { name: /View Current Report →/i }));
    expect(screen.getByTestId("report-workspace")).toBeInTheDocument();
    expect(recommendationCalls).toBe(3); // zero extra API calls when jumping back
  });

  it("updates Priority Weight presets and resets modified preset fields via Reset to preset", async () => {
    installBaseHandlers();
    const user = userEvent.setup();
    render(<App />);

    expect(screen.getByTestId("priority-weights-summary")).toHaveTextContent("50% / 30% / 20%");

    await user.click(screen.getByRole("button", { name: /Eco-First/i }));
    expect(screen.getByTestId("priority-weights-summary")).toHaveTextContent("25% / 15% / 60%");

    await user.click(screen.getByRole("button", { name: /Max Protection/i }));
    expect(screen.getByTestId("priority-weights-summary")).toHaveTextContent("70% / 15% / 15%");

    // Modifying preset shelf life reveals Modified badge + Reset to preset button
    expect(screen.queryByTestId("preset-modified-badge")).not.toBeInTheDocument();
    const shelfInput = screen.getByLabelText(/Target Shelf Life/i);
    await user.type(shelfInput, "180");

    expect(screen.getByTestId("preset-modified-badge")).toHaveTextContent("Modified");
    await user.click(screen.getByRole("button", { name: /Reset to preset/i }));

    expect(shelfInput).toHaveValue(null);
    expect(screen.queryByTestId("preset-modified-badge")).not.toBeInTheDocument();
  });

  it("submits Quick Fill composer on Ctrl+Enter keyboard shortcut", async () => {
    let parseCalls = 0;
    const mockParsed: ParseResponse = {
      matched_preset: true,
      commodity_slug: "whole-milk-uht",
      overrides: {},
      custom_food: null,
      storage: { type: "ambient", shelf_life_days: 180 },
      transport: {},
      jurisdiction: "FSSAI",
      assumptions: ["Matched UHT whole milk preset"],
      missing_fields: [],
      unmapped_notes: [],
      requires_confirmation: true,
    };

    installBaseHandlers((url) => {
      if (url.endsWith("/api/v1/parse")) {
        parseCalls += 1;
        return jsonResponse(mockParsed);
      }
      return null;
    });

    const user = userEvent.setup();
    render(<App />);

    const textarea = screen.getByLabelText(/Natural-language food description/i);
    await user.type(textarea, "Ambient UHT whole milk in India{Control>}{Enter}{/Control}");

    expect(await screen.findByTestId("parse-review-banner")).toHaveTextContent(
      "Preset: whole-milk-uht",
    );
    expect(parseCalls).toBe(1);
  });

  it("hands off a commodity from Catalog via 'Evaluate in Recommender →' into Configure view", async () => {
    const milkDetail: CommodityDetail = {
      ...MOCK_CHIPS_DETAIL,
      id: 2,
      slug: "whole-milk-uht",
      name: "UHT whole milk",
      category: "dairy",
      physical_state: "liquid",
    };

    installBaseHandlers((url) => {
      if (url.endsWith("/api/v1/commodities/whole-milk-uht")) {
        return jsonResponse(milkDetail);
      }
      return null;
    });

    const user = userEvent.setup();
    render(<App />);

    await waitFor(() => {
      expect(screen.getByLabelText(/Food Commodity Preset/i)).toHaveValue("potato-chips");
    });

    // Navigate to Catalog -> Food Commodities -> inspect UHT whole milk -> Evaluate in Recommender →
    await user.click(screen.getByRole("button", { name: /Material & Commodity Catalog/i }));
    await user.click(screen.getByRole("tab", { name: /Food Commodities/i }));
    await user.click(await screen.findByRole("button", { name: /UHT whole milk/i }));

    const handoffBtn = await screen.findByRole("button", { name: /Evaluate in Recommender →/i });
    await user.click(handoffBtn);

    expect(await screen.findByTestId("configure-workspace")).toBeInTheDocument();
    expect(screen.getByLabelText(/Food Commodity Preset/i)).toHaveValue("whole-milk-uht");
  });

  it("stores Recent Runs session history and switches instantaneously between scenarios without re-fetching", async () => {
    let recommendationCalls = 0;

    const milkRec: RecommendationResponse = {
      ...MOCK_CHIPS_RECOMMENDATION,
      request_id: "f9b8c7d6e5a4",
      effective_profile: {
        ...MOCK_CHIPS_RECOMMENDATION.effective_profile,
        commodity_slug: "whole-milk-uht",
        name: "UHT whole milk",
        physical_state: "liquid",
        target_shelf_life_days: 180,
      },
      recommendation: {
        ...MOCK_CHIPS_RECOMMENDATION.recommendation!,
        code: "LDPE/BOARD/LDPE/AL/LDPE-CARTON",
        name: "Aseptic liquid paperboard brick carton",
        format_type: "aseptic_carton",
      },
      explanation: {
        ...MOCK_CHIPS_RECOMMENDATION.explanation!,
        summary: "UHT_MILK_GROUNDED_EXPLANATION",
      },
    };

    installBaseHandlers((url, init) => {
      if (url.endsWith("/api/v1/recommendations")) {
        recommendationCalls += 1;
        const body = JSON.parse(String(init?.body ?? "{}"));
        const isMilk = body.commodity_slug === "whole-milk-uht";
        const target = isMilk ? milkRec : MOCK_CHIPS_RECOMMENDATION;
        if (body.explain === false) {
          return jsonResponse({ ...target, explanation_mode: "none", explanation: null });
        }
        return jsonResponse(target);
      }
      return null;
    });

    const user = userEvent.setup();
    render(<App />);

    await waitFor(() => {
      expect(screen.getByLabelText(/Food Commodity Preset/i)).toHaveValue("potato-chips");
    });

    // Run #1: Potato chips (Phase A + Phase B = 2 calls)
    await user.click(screen.getByRole("button", { name: /Get Recommendation/i }));
    expect(await screen.findByTestId("primary-recommendation-card")).toHaveTextContent(
      "BOPP/MetPET/LDPE",
    );
    await waitFor(() => expect(recommendationCalls).toBe(2));

    // Return to Configure and run #2: UHT whole milk (Phase A + Phase B = 2 more calls -> 4 total)
    await user.click(screen.getByRole("button", { name: /← Edit Inputs/i }));
    await user.selectOptions(screen.getByLabelText(/Food Commodity Preset/i), "whole-milk-uht");
    await user.click(screen.getByRole("button", { name: /Get Recommendation/i }));

    expect(await screen.findByTestId("primary-recommendation-card")).toHaveTextContent(
      "LDPE/BOARD/LDPE/AL/LDPE-CARTON",
    );
    await waitFor(() => expect(recommendationCalls).toBe(4));

    // Recent Runs (2) switcher appears -> jump back to Potato chips with ZERO new API calls
    const recentBtn = screen.getByTestId("recent-runs-trigger");
    expect(recentBtn).toHaveTextContent("Recent Runs (2)");
    await user.click(recentBtn);

    const menu = screen.getByTestId("recent-runs-menu");
    await user.click(within(menu).getByRole("menuitem", { name: /BOPP\/MetPET\/LDPE/i }));

    expect(screen.getByTestId("primary-recommendation-card")).toHaveTextContent("BOPP/MetPET/LDPE");
    await user.click(screen.getByRole("tab", { name: /Rationale & Evidence/i }));
    expect(screen.getByTestId("explanation-mode-badge")).toHaveTextContent("LLM Grounded");
    expect(recommendationCalls).toBe(4);
  });

  it("copies formatted engineering spec sheet and deterministic request_id to clipboard", async () => {
    installBaseHandlers();
    const user = userEvent.setup();
    const writeTextSpy = vi.spyOn(navigator.clipboard, "writeText");
    render(<App />);

    await user.click(screen.getByRole("button", { name: /Get Recommendation/i }));
    await screen.findByTestId("primary-recommendation-card");

    // 1. Copy Spec Sheet
    await user.click(screen.getByRole("button", { name: /Copy Spec Sheet/i }));
    expect(writeTextSpy).toHaveBeenCalledTimes(1);
    const copiedSpec = writeTextSpy.mock.calls[0][0];
    expect(copiedSpec).toContain("BOPP/MetPET/LDPE");
    expect(copiedSpec).toContain("a7e61207637d");
    expect(copiedSpec).toContain("MAP Gas Flush");

    // 2. Copy request_id badge
    await user.click(screen.getByTestId("copy-request-id-btn"));
    expect(writeTextSpy).toHaveBeenCalledWith("a7e61207637d");
  });

  it("aborts in-flight Phase B recommendation call when starting a new Parse Description", async () => {
    const phaseBSignals: Array<AbortSignal | null | undefined> = [];
    const mockParsed: ParseResponse = {
      matched_preset: true,
      commodity_slug: "whole-milk-uht",
      overrides: {},
      custom_food: null,
      storage: { type: "ambient", shelf_life_days: 180 },
      transport: {},
      jurisdiction: "FSSAI",
      assumptions: ["Matched UHT whole milk preset"],
      missing_fields: [],
      unmapped_notes: [],
      requires_confirmation: true,
    };

    installBaseHandlers((url, init) => {
      if (url.endsWith("/api/v1/recommendations")) {
        const body = JSON.parse(String(init?.body ?? "{}"));
        if (body.explain === false) {
          return jsonResponse({
            ...MOCK_CHIPS_RECOMMENDATION,
            explanation_mode: "none",
            explanation: null,
          });
        }
        phaseBSignals.push(init?.signal);
        return new Promise<Response>(() => {
          // Hold Phase B open to verify immediate abort on new Parse Description
        }) as unknown as Response;
      }
      if (url.endsWith("/api/v1/parse")) {
        return jsonResponse(mockParsed);
      }
      return null;
    });

    const user = userEvent.setup();
    render(<App />);

    await user.click(screen.getByRole("button", { name: /Get Recommendation/i }));
    await screen.findByTestId("primary-recommendation-card");
    await waitFor(() => expect(phaseBSignals.length).toBe(1));
    expect(phaseBSignals[0]?.aborted).toBe(false);

    // Return to Configure and trigger Parse Description -> must abort in-flight Phase B immediately
    await user.click(screen.getByRole("button", { name: /← Edit Inputs/i }));
    const textarea = screen.getByLabelText(/Natural-language food description/i);
    await user.type(textarea, "Ambient UHT whole milk in India");
    await user.click(screen.getByRole("button", { name: /Parse Description/i }));

    expect(await screen.findByTestId("parse-review-banner")).toBeInTheDocument();
    expect(phaseBSignals[0]?.aborted).toBe(true);
  });
});
