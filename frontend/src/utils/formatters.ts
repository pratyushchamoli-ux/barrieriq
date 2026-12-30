import type { RecommendationResponse } from "../types/api";

const ATMOSPHERE_LABELS: Record<string, string> = {
  map_gas_flush: "MAP Gas Flush",
  map_equilibrium: "Equilibrium MAP",
  emap_breathable: "Equilibrium Breathable MAP",
  vacuum: "Vacuum",
  ambient: "Ambient Air",
  ambient_air: "Ambient Air",
  aseptic: "Aseptic",
};

const FORMAT_LABELS: Record<string, string> = {
  flexible_pouch: "Flexible Pouch",
  lidding_film: "Lidding Film",
  rigid_bottle: "Rigid Bottle",
  rigid_tray: "Rigid Tray",
  aseptic_carton: "Aseptic Carton",
};

const PHYSICAL_STATE_LABELS: Record<string, string> = {
  solid: "Solid",
  liquid: "Liquid",
  powder: "Powder",
  semi_solid: "Semi-Solid",
};

const LAYER_ROLE_PHRASES: Record<string, string> = {
  print_moisture: "Print · Moisture",
  "print moisture": "Print · Moisture",
  print_substrate: "Print Substrate",
  gas_light_barrier: "Gas & Light Barrier",
  "gas light barrier": "Gas & Light Barrier",
  oxygen_light_barrier: "Oxygen & Light Barrier",
  oxygen_aroma_barrier: "Oxygen & Aroma Barrier",
  sealant_food_contact: "Sealant · Food Contact",
  "sealant food contact": "Sealant · Food Contact",
  structural_moisture_barrier: "Structural · Moisture Barrier",
  structural_board: "Structural Paperboard",
  outer_moisture_seal: "Outer Moisture Seal",
  tie_adhesive: "Tie · Adhesive",
};

const COMPOUND_COMBOS: Array<[string, string]> = [
  ["food_contact", "Food Contact"],
  ["gas_light_barrier", "Gas & Light Barrier"],
  ["light_barrier", "Light Barrier"],
  ["gas_barrier", "Gas Barrier"],
  ["oxygen_barrier", "Oxygen Barrier"],
  ["moisture_barrier", "Moisture Barrier"],
  ["aroma_barrier", "Aroma Barrier"],
  ["heat_seal", "Heat Seal"],
  ["tie_layer", "Tie Layer"],
];

function titleWord(word: string): string {
  const lower = word.toLowerCase();
  if (lower === "uv") return "UV";
  if (lower === "o2") return "O₂";
  if (lower === "co2") return "CO₂";
  if (lower === "n2") return "N₂";
  if (lower === "map") return "MAP";
  if (lower === "emap") return "eMAP";
  if (lower === "uht") return "UHT";
  return lower.charAt(0).toUpperCase() + lower.slice(1);
}

export function titleCaseToken(raw: string): string {
  const cleaned = raw.trim().replace(/_/g, " ");
  if (!cleaned) return "";
  return cleaned
    .split(/\s+/)
    .map(titleWord)
    .join(" ");
}

export function formatAtmosphereMode(mode: string): string {
  const key = mode.trim().toLowerCase();
  return ATMOSPHERE_LABELS[key] ?? titleCaseToken(mode);
}

export function formatFormatType(fmt: string): string {
  const key = fmt.trim().toLowerCase();
  return FORMAT_LABELS[key] ?? titleCaseToken(fmt);
}

export function formatPhysicalState(state: string): string {
  const key = state.trim().toLowerCase();
  return PHYSICAL_STATE_LABELS[key] ?? titleCaseToken(state);
}

export function formatMechanicalRating(val: string): string {
  return titleCaseToken(val);
}

export function formatCitationTopic(topic: string): string {
  const key = topic.trim().toLowerCase();
  switch (key) {
    case "map_atmosphere":
      return "MAP & Atmosphere";
    case "material_barrier":
      return "Material Barrier";
    case "food_safety":
      return "Food Safety";
    case "regulation":
      return "Regulation";
    case "respiration_produce":
      return "Produce Respiration";
    case "shelf_life_compatibility":
      return "Shelf-Life Compatibility";
    default:
      return titleCaseToken(topic);
  }
}

export function formatLayerRole(raw: string): string {
  const trimmed = raw.trim();
  if (!trimmed) return "";
  const exact = LAYER_ROLE_PHRASES[trimmed.toLowerCase()];
  if (exact) return exact;

  // Normalize spaces to underscores so multi-word phrases can be segmented cleanly
  let working = trimmed.toLowerCase().replace(/[\s/,-]+/g, "_");
  const segments: string[] = [];

  while (working.length > 0) {
    let matched = false;
    for (const [prefix, label] of COMPOUND_COMBOS) {
      if (working === prefix) {
        segments.push(label);
        working = "";
        matched = true;
        break;
      }
      if (working.startsWith(`${prefix}_`)) {
        segments.push(label);
        working = working.slice(prefix.length + 1);
        matched = true;
        break;
      }
    }
    if (!matched) {
      const idx = working.indexOf("_");
      if (idx === -1) {
        segments.push(titleWord(working));
        working = "";
      } else {
        const token = working.slice(0, idx);
        if (token) segments.push(titleWord(token));
        working = working.slice(idx + 1);
      }
    }
  }

  return segments.join(" · ");
}

/**
 * Smoothly scrolls window to top on view/tab changes while avoiding
 * unimplemented `window.scrollTo` stderr noise in jsdom unless spied upon.
 */
export function safeScrollToTop(): void {
  if (typeof window === "undefined" || typeof window.scrollTo !== "function") return;
  const fn = window.scrollTo as unknown as { mock?: unknown };
  const isJsdom =
    typeof navigator !== "undefined" && /jsdom/i.test(navigator.userAgent ?? "");
  if (isJsdom && !fn.mock) return;
  try {
    window.scrollTo({ top: 0, behavior: "smooth" });
  } catch {
    // ignore environments without scrollTo support
  }
}

export function buildSpecSheetMarkdown(result: RecommendationResponse): string {
  const p = result.effective_profile;
  const rec = result.recommendation;
  const lines: string[] = [
    "# BarrierIQ Packaging Engineering Specification",
    `Request ID: ${result.request_id}`,
    `Engine: v${result.versions.engine} | Ruleset: ${result.versions.ruleset} | Data: ${result.versions.data}`,
    "",
    "## Evaluated Product & Conditions",
    `- Product: ${p.name}${p.commodity_slug ? ` (${p.commodity_slug})` : " (custom)"}`,
    `- Physical State: ${formatPhysicalState(p.physical_state)}`,
    `- Storage: ${p.storage_temp_c}°C (${titleCaseToken(p.storage_type)})`,
    `- Target Shelf Life: ${p.target_shelf_life_days != null ? `${p.target_shelf_life_days} days` : "Default"}`,
    `- Handling Stress: ${titleCaseToken(p.handling_stress)}`,
    `- Regulatory Jurisdiction: ${p.jurisdiction}`,
    "",
  ];

  if (!rec || result.status !== "ok") {
    lines.push(
      "## Recommendation Status",
      `- Status: ${result.status}`,
      `- Rejected Candidates Evaluated: ${result.rejected.length}`,
      "",
    );
  } else {
    const otrTarget =
      rec.targets.otr_min != null
        ? `${rec.targets.otr_min}–${rec.targets.otr_max}`
        : rec.targets.otr_max != null
          ? `<= ${rec.targets.otr_max}`
          : "N/A";
    const wvtrTarget = rec.targets.wvtr_max != null ? `<= ${rec.targets.wvtr_max}` : "N/A";

    const gasMix =
      rec.map.o2_pct != null && rec.map.co2_pct != null && rec.map.n2_pct != null
        ? `${formatAtmosphereMode(rec.map.mode)} (${rec.map.o2_pct}% O2 / ${rec.map.co2_pct}% CO2 / ${rec.map.n2_pct}% N2)`
        : `${formatAtmosphereMode(rec.map.mode)} (no synthetic gas mix)`;

    lines.push(
      "## Primary Packaging Recommendation",
      `- Structure Code: ${rec.code}`,
      `- Description: ${rec.name}`,
      `- Format: ${formatFormatType(rec.format_type)}`,
      `- Total Thickness: ${rec.total_thickness_um} µm`,
      `- Evidence Level: ${titleCaseToken(rec.evidence_level)}`,
      `- Regulatory Compliance Gate: ${p.jurisdiction} PASS`,
      `- Cost Tier: ${rec.cost_tier}/5 | Sustainability: Grade ${rec.sustainability.grade} (${rec.sustainability.score}/100)`,
      "",
      "## Outer-to-Inner Layer Stack",
      ...rec.layers.map((lyr, idx) => {
        const isInner = idx === rec.layers.length - 1;
        return `  ${lyr.position}. ${lyr.material} — ${lyr.thickness_um} µm (${formatLayerRole(lyr.function)}${isInner ? " [Food Contact]" : ""})`;
      }),
      "",
      "## Barrier & Atmosphere Specification",
      `- OTR (cc/m²·day·atm): Achieved ${rec.achieved.otr_effective} vs. Target ${otrTarget}`,
      `- WVTR (g/m²·day): Achieved ${rec.achieved.wvtr} vs. Target ${wvtrTarget}`,
      `- Light Barrier: ${formatMechanicalRating(rec.light_barrier)} | Sealability: ${formatMechanicalRating(rec.sealability)}`,
      `- Atmosphere / MAP: ${gasMix}`,
      "",
      "## Deterministic Score Breakdown",
      `- Composite Score: ${rec.score.total.toFixed(1)} / 100 (evidence factor E = ${rec.score.evidence_factor.toFixed(2)})`,
      `- Protection: ${(rec.score.protection * 100).toFixed(0)}% | Cost Efficiency: ${(rec.score.cost * 100).toFixed(0)}% | Sustainability: ${(rec.score.sustainability * 100).toFixed(0)}%`,
      "",
    );
  }

  lines.push("## Active Safety Flags & Engineering Warnings");
  if (result.safety_flags.length === 0 && result.warnings.length === 0) {
    lines.push("- None");
  } else {
    for (const sf of result.safety_flags) {
      lines.push(
        `- [SAFETY: ${sf.flag}${sf.ph_unverified ? " · pH Unverified" : ""}] ${sf.message}`,
      );
    }
    for (const w of result.warnings) {
      lines.push(`- [WARNING] ${w}`);
    }
  }

  return lines.join("\n");
}
