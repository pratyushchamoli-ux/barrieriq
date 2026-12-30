import { useState } from "react";
import {
  AlertOctagon,
  AlertTriangle,
  Award,
  BookOpen,
  CheckCircle2,
  ChevronDown,
  ChevronRight,
  FileText,
  Filter,
  Info,
  Layers,
  ShieldAlert,
  Sparkles,
  Wind,
  XCircle,
} from "lucide-react";
import type {
  CandidateEvaluation,
  Citation,
  ExplanationMode,
  RecommendationResponse,
} from "../types/api";

interface ResultsDashboardProps {
  result: RecommendationResponse | null;
  isLoading: boolean;
  error: string | null;
}

function formatBadgeLabel(fmt: string): string {
  return fmt.replace(/_/g, " ");
}

function evidenceLabel(ev: CandidateEvaluation["evidence_level"]): {
  label: string;
  classes: string;
} {
  switch (ev) {
    case "optimal":
      return {
        label: "Documented · Optimal",
        classes: "border-emerald-300 bg-emerald-50 text-emerald-900",
      };
    case "acceptable":
      return {
        label: "Documented · Acceptable",
        classes: "border-teal-300 bg-teal-50 text-teal-900",
      };
    case "conditional":
      return {
        label: "Documented · Conditional",
        classes: "border-amber-300 bg-amber-50 text-amber-900",
      };
    case "inferred":
      return {
        label: "Inferred · Barrier-Checked Only",
        classes: "border-slate-300 bg-slate-100 text-slate-800",
      };
  }
}

function shelfLifeBadge(status: CandidateEvaluation["shelf_life"]["status"]): {
  label: string;
  classes: string;
} {
  switch (status) {
    case "supported":
      return {
        label: "Shelf Life Supported",
        classes: "border-emerald-300 bg-emerald-50 text-emerald-900",
      };
    case "below_target":
      return {
        label: "Below Target · Validate",
        classes: "border-amber-300 bg-amber-50 text-amber-900",
      };
    case "unverified":
      return {
        label: "Shelf Life Unverified",
        classes: "border-slate-300 bg-slate-100 text-slate-700",
      };
  }
}

function explanationModeMeta(mode: ExplanationMode): {
  label: string;
  classes: string;
} {
  switch (mode) {
    case "llm_grounded":
      return {
        label: "LLM Grounded",
        classes: "border-teal-300 bg-teal-50 text-teal-900",
      };
    case "template_fallback":
      return {
        label: "Template Fallback",
        classes: "border-slate-300 bg-slate-100 text-slate-800",
      };
    case "none":
      return {
        label: "Explanation Off",
        classes: "border-slate-200 bg-slate-50 text-slate-500",
      };
  }
}

function contrastBadgeLabel(reason: CandidateEvaluation["contrast_reason"]): string {
  switch (reason) {
    case "lowest_cost":
      return "Lowest Cost";
    case "most_sustainable":
      return "Most Sustainable";
    case "maximum_protection":
      return "Maximum Protection";
    default:
      return "Alternative";
  }
}

export function ResultsDashboard({ result, isLoading, error }: ResultsDashboardProps) {
  const [citationsOpen, setCitationsOpen] = useState(true);
  const [rejectedOpen, setRejectedOpen] = useState(false);
  const [ruleFilter, setRuleFilter] = useState<string>("ALL");
  const [rejSearch, setRejSearch] = useState<string>("");

  if (error) {
    return (
      <div
        role="alert"
        className="rounded-xl border border-red-300 bg-red-50 p-5 text-sm text-red-900 shadow-sm"
      >
        <div className="flex items-center gap-2 font-semibold">
          <AlertOctagon className="h-5 w-5 text-red-700" />
          Recommendation Request Error
        </div>
        <p className="mt-1.5 text-xs text-red-800">{error}</p>
      </div>
    );
  }

  if (isLoading && !result) {
    return (
      <div className="flex min-h-[380px] flex-col items-center justify-center rounded-xl border border-slate-200 bg-white p-8 text-center shadow-sm">
        <div className="h-8 w-8 animate-spin rounded-full border-2 border-slate-300 border-t-teal-700" />
        <p className="mt-3 text-sm font-semibold text-slate-800">
          Running Deterministic Rule Pipeline (R01–R11) &amp; Grounded Retrieval…
        </p>
        <p className="mt-1 text-xs text-slate-500">
          Evaluating barrier margins, MAP atmosphere compatibility, safety flags, and literature citations.
        </p>
      </div>
    );
  }

  if (!result) {
    return (
      <div className="flex min-h-[380px] flex-col items-center justify-center rounded-xl border border-dashed border-slate-300 bg-white p-8 text-center">
        <Layers className="h-10 w-10 text-slate-400" />
        <h2 className="mt-3 text-base font-semibold text-slate-800">
          Ready for Packaging Evaluation
        </h2>
        <p className="mt-1 max-w-md text-xs text-slate-500">
          Select a seeded commodity preset or parse a natural-language product description on the left, then click{" "}
          <strong>Get Recommendation</strong>.
        </p>
      </div>
    );
  }

  const primary = result.recommendation;
  const citedSet = new Set(result.explanation?.cited_chunk_ids ?? []);
  const expMeta = explanationModeMeta(result.explanation_mode);

  const uniqueRuleIds = Array.from(new Set(result.rejected.map((r) => r.rule_id))).sort();
  const filteredRejected = result.rejected.filter((r) => {
    if (ruleFilter !== "ALL" && r.rule_id !== ruleFilter) return false;
    if (rejSearch.trim() !== "") {
      const q = rejSearch.toLowerCase();
      return (
        r.code.toLowerCase().includes(q) ||
        r.rule_id.toLowerCase().includes(q) ||
        r.message.toLowerCase().includes(q)
      );
    }
    return true;
  });

  const effectiveRejectedOpen = result.status === "no_feasible_solution" ? true : rejectedOpen;

  return (
    <div className="space-y-4">
      {/* 1. Safety Flags & Warnings Banner (Always First) */}
      {(result.safety_flags.length > 0 || result.warnings.length > 0) && (
        <section aria-label="Safety Flags and Engineering Warnings" className="space-y-2.5">
          {result.safety_flags.map((sf) => (
            <div
              key={sf.flag}
              data-testid={`safety-flag-${sf.flag}`}
              className="rounded-xl border border-red-300 bg-red-50 p-4 text-xs text-red-950 shadow-sm"
            >
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="flex items-center gap-1.5 font-mono text-xs font-bold text-red-800">
                  <ShieldAlert className="h-4 w-4 text-red-700" />
                  {sf.flag}
                </span>
                {sf.ph_unverified && (
                  <span className="rounded border border-red-300 bg-white px-2 py-0.5 font-mono text-[10px] font-semibold text-red-800">
                    pH Unverified · Conservative Low-Acid Rule
                  </span>
                )}
              </div>
              <p className="mt-1.5 leading-relaxed text-red-900">{sf.message}</p>
            </div>
          ))}

          {result.warnings.map((w, idx) => (
            <div
              key={idx}
              data-testid="engine-warning-card"
              className="flex items-start gap-2.5 rounded-xl border border-amber-300 bg-amber-50 p-3.5 text-xs text-amber-950 shadow-sm"
            >
              <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-700" />
              <p className="leading-relaxed">{w}</p>
            </div>
          ))}
        </section>
      )}

      {/* 2. Empty-Solution States (`no_feasible_solution` / `insufficient_data`) */}
      {result.status !== "ok" || !primary ? (
        <section
          data-testid="empty-solution-card"
          className="rounded-xl border border-slate-300 bg-white p-6 shadow-sm"
        >
          <div className="flex items-start gap-3">
            <XCircle className="mt-0.5 h-6 w-6 shrink-0 text-red-600" />
            <div>
              <div className="flex flex-wrap items-center gap-2">
                <h2 className="text-base font-bold text-slate-900">
                  {result.status === "no_feasible_solution"
                    ? "No Feasible Packaging Structure Found"
                    : "Insufficient Barrier / Sensitivity Data"}
                </h2>
                <span className="rounded border border-slate-300 bg-slate-100 px-2 py-0.5 font-mono text-[11px] font-semibold text-slate-700">
                  status: {result.status}
                </span>
                <span className="font-mono text-[11px] text-slate-500">
                  req:{result.request_id}
                </span>
              </div>
              <p className="mt-1.5 text-xs leading-relaxed text-slate-600">
                {result.status === "no_feasible_solution"
                  ? `All ${result.rejected.length} evaluated structure/mode candidates were eliminated by hard engineering constraints (R01–R11). Hard constraints are never relaxed—inspect the Rejection Audit Trace below to see which threshold eliminated each structure.`
                  : "Provide oxygen/moisture sensitivity levels or explicit OTR/WVTR limits so deterministic barrier gates can execute."}
              </p>
              {result.alternatives_note && (
                <p className="mt-2 rounded border border-slate-200 bg-slate-50 px-3 py-1.5 text-xs text-slate-700">
                  {result.alternatives_note}
                </p>
              )}
            </div>
          </div>
        </section>
      ) : (
        /* 3. Primary Recommendation Card */
        <section
          data-testid="primary-recommendation-card"
          className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm"
        >
          <div className="flex flex-wrap items-start justify-between gap-3 border-b border-slate-200 pb-4">
            <div>
              <div className="flex flex-wrap items-center gap-2">
                <span className="rounded bg-teal-700 px-2 py-0.5 text-[11px] font-semibold uppercase tracking-wide text-white">
                  Primary Pick
                </span>
                <span className="rounded border border-slate-300 bg-slate-100 px-2 py-0.5 font-mono text-xs font-semibold text-slate-800">
                  {formatBadgeLabel(primary.format_type)}
                </span>
                <span className="rounded border border-slate-200 bg-slate-50 px-2 py-0.5 font-mono text-xs text-slate-700">
                  {primary.total_thickness_um} µm
                </span>
                <span
                  className={`rounded border px-2 py-0.5 text-xs font-semibold ${evidenceLabel(primary.evidence_level).classes}`}
                >
                  {evidenceLabel(primary.evidence_level).label}
                </span>
                <span
                  className={`rounded border px-2 py-0.5 text-xs font-medium ${shelfLifeBadge(primary.shelf_life.status).classes}`}
                >
                  {shelfLifeBadge(primary.shelf_life.status).label}
                  {primary.shelf_life.documented_days != null
                    ? ` (${primary.shelf_life.documented_days}d doc)`
                    : ""}
                </span>
              </div>
              <h2 className="mt-2 font-mono text-xl font-bold text-slate-900">{primary.code}</h2>
              <p className="text-sm text-slate-600">{primary.name}</p>
            </div>

            <div className="flex items-center gap-3">
              <div className="rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 text-center">
                <div className="text-[10px] font-semibold uppercase tracking-wider text-slate-500">
                  Cost Tier
                </div>
                <div className="font-mono text-base font-bold text-slate-900">
                  {primary.cost_tier}/5
                </div>
              </div>
              <div className="rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 text-center">
                <div className="text-[10px] font-semibold uppercase tracking-wider text-slate-500">
                  Sustainability
                </div>
                <div className="font-mono text-base font-bold text-slate-900">
                  Grade {primary.sustainability.grade}{" "}
                  <span className="text-xs font-normal text-slate-600">
                    ({primary.sustainability.score})
                  </span>
                </div>
              </div>
              <div className="rounded-lg border border-teal-700/30 bg-teal-50 px-3.5 py-2 text-center">
                <div className="text-[10px] font-semibold uppercase tracking-wider text-teal-800">
                  Composite Score
                </div>
                <div className="font-mono text-xl font-bold text-teal-900">
                  {primary.score.total.toFixed(1)}
                </div>
              </div>
            </div>
          </div>

          {/* Proportional Layer Stack Diagram (§9.3) */}
          <div className="mt-4">
            <div className="mb-1.5 flex items-center justify-between text-xs">
              <span className="font-semibold text-slate-800">
                Cross-Section Layer Stack (Outer → Inner Food-Contact)
              </span>
              <span className="font-mono text-[11px] text-slate-500">
                Total: {primary.total_thickness_um} µm
              </span>
            </div>
            <div className="flex w-full overflow-hidden rounded-lg border border-slate-300 bg-slate-100">
              {primary.layers.map((lyr, idx) => {
                const isLast = idx === primary.layers.length - 1;
                const widthPct = Math.max(
                  14,
                  (lyr.thickness_um / Math.max(primary.total_thickness_um, 1)) * 100,
                );
                const bg = isLast
                  ? "bg-teal-100/80 border-teal-300"
                  : idx % 2 === 0
                    ? "bg-white border-slate-200"
                    : "bg-slate-50 border-slate-200";
                return (
                  <div
                    key={lyr.position}
                    style={{ width: `${widthPct}%` }}
                    className={`border-r p-2.5 last:border-r-0 ${bg}`}
                  >
                    <div className="flex items-center justify-between gap-1">
                      <span className="font-mono text-xs font-bold text-slate-900">
                        {lyr.material}
                      </span>
                      <span className="font-mono text-[11px] text-slate-600">
                        {lyr.thickness_um} µm
                      </span>
                    </div>
                    <div className="mt-0.5 truncate text-[10px] text-slate-500">
                      {lyr.function.replace(/_/g, " ")}
                    </div>
                    {isLast && (
                      <span className="mt-1 inline-block rounded bg-teal-700 px-1.5 py-0.5 text-[9px] font-semibold uppercase text-white">
                        Food Contact
                      </span>
                    )}
                  </div>
                );
              })}
            </div>
          </div>

          {/* Grid: Barrier Performance + MAP Panel + Score Breakdown */}
          <div className="mt-4 grid gap-4 lg:grid-cols-3">
            {/* Barrier Performance Comparison */}
            <div className="rounded-lg border border-slate-200 bg-slate-50/70 p-3.5 text-xs">
              <h3 className="flex items-center gap-1.5 font-semibold text-slate-900">
                <CheckCircle2 className="h-4 w-4 text-teal-700" />
                Barrier &amp; Mechanical Specs
              </h3>

              <div className="mt-3 space-y-2.5">
                <div className="rounded border border-slate-200 bg-white p-2.5">
                  <div className="flex justify-between text-[11px] text-slate-600">
                    <span>OTR (cc/m²·day·atm)</span>
                    <span className="font-mono">
                      Target:{" "}
                      {primary.targets.otr_min != null
                        ? `${primary.targets.otr_min}–${primary.targets.otr_max}`
                        : primary.targets.otr_max != null
                          ? `≤ ${primary.targets.otr_max}`
                          : "—"}
                    </span>
                  </div>
                  <div className="mt-1 flex items-baseline justify-between">
                    <span className="font-mono text-sm font-bold text-slate-900">
                      Achieved: {primary.achieved.otr_effective}
                    </span>
                    <span className="font-mono text-[10px] text-emerald-700">PASS</span>
                  </div>
                </div>

                <div className="rounded border border-slate-200 bg-white p-2.5">
                  <div className="flex justify-between text-[11px] text-slate-600">
                    <span>WVTR (g/m²·day)</span>
                    <span className="font-mono">
                      Target:{" "}
                      {primary.targets.wvtr_max != null ? `≤ ${primary.targets.wvtr_max}` : "—"}
                    </span>
                  </div>
                  <div className="mt-1 flex items-baseline justify-between">
                    <span className="font-mono text-sm font-bold text-slate-900">
                      Achieved: {primary.achieved.wvtr}
                    </span>
                    <span className="font-mono text-[10px] text-emerald-700">PASS</span>
                  </div>
                </div>

                <div className="grid grid-cols-3 gap-1.5 pt-1 text-[11px]">
                  <div className="rounded border border-slate-200 bg-white px-2 py-1.5">
                    <span className="block text-[10px] text-slate-500">Light</span>
                    <strong className="font-mono text-slate-800">{primary.light_barrier}</strong>
                  </div>
                  <div className="rounded border border-slate-200 bg-white px-2 py-1.5">
                    <span className="block text-[10px] text-slate-500">Seal</span>
                    <strong className="font-mono text-slate-800">{primary.sealability}</strong>
                  </div>
                  <div className="rounded border border-slate-200 bg-white px-2 py-1.5">
                    <span className="block text-[10px] text-slate-500">Puncture</span>
                    <strong className="font-mono text-slate-800">
                      {primary.puncture_strength_n != null ? `${primary.puncture_strength_n} N` : "Fallback"}
                    </strong>
                  </div>
                </div>
              </div>
            </div>

            {/* Atmosphere / MAP Panel */}
            <div
              data-testid="map-gas-panel"
              className="rounded-lg border border-slate-200 bg-slate-50/70 p-3.5 text-xs"
            >
              <div className="flex items-center justify-between">
                <h3 className="flex items-center gap-1.5 font-semibold text-slate-900">
                  <Wind className="h-4 w-4 text-teal-700" />
                  Atmosphere / MAP
                </h3>
                <span className="rounded border border-teal-300 bg-teal-50 px-2 py-0.5 font-mono text-[11px] font-semibold text-teal-900">
                  {primary.map.mode}
                </span>
              </div>

              {primary.map.o2_pct != null &&
              primary.map.co2_pct != null &&
              primary.map.n2_pct != null ? (
                <div className="mt-3 space-y-2">
                  <div className="flex items-center justify-between text-[11px] text-slate-600">
                    <span>
                      {primary.map.gas_label === "equilibrium_target"
                        ? "Equilibrium Headspace Target"
                        : "Initial Flush Gas Mix"}
                    </span>
                    <span className="font-mono font-semibold text-slate-800">100% sum</span>
                  </div>

                  {/* Proportional 100% Stacked Bar */}
                  <div
                    data-testid="map-stacked-bar"
                    className="flex h-6 w-full overflow-hidden rounded-md border border-slate-300 text-[10px] font-bold text-white"
                  >
                    {primary.map.o2_pct > 0 && (
                      <div
                        style={{ width: `${primary.map.o2_pct}%` }}
                        className="flex items-center justify-center bg-sky-600"
                        title={`O2: ${primary.map.o2_pct}%`}
                      >
                        {primary.map.o2_pct >= 12 ? `O₂ ${primary.map.o2_pct}%` : ""}
                      </div>
                    )}
                    {primary.map.co2_pct > 0 && (
                      <div
                        style={{ width: `${primary.map.co2_pct}%` }}
                        className="flex items-center justify-center bg-amber-600"
                        title={`CO2: ${primary.map.co2_pct}%`}
                      >
                        {primary.map.co2_pct >= 12 ? `CO₂ ${primary.map.co2_pct}%` : ""}
                      </div>
                    )}
                    {primary.map.n2_pct > 0 && (
                      <div
                        style={{ width: `${primary.map.n2_pct}%` }}
                        className="flex items-center justify-center bg-slate-700"
                        title={`N2: ${primary.map.n2_pct}%`}
                      >
                        {primary.map.n2_pct >= 12 ? `N₂ ${primary.map.n2_pct}%` : ""}
                      </div>
                    )}
                  </div>

                  <div className="grid grid-cols-3 gap-1.5 text-center font-mono text-[11px]">
                    <div className="rounded border border-slate-200 bg-white py-1">
                      O₂: <strong>{primary.map.o2_pct}%</strong>
                    </div>
                    <div className="rounded border border-slate-200 bg-white py-1">
                      CO₂: <strong>{primary.map.co2_pct}%</strong>
                    </div>
                    <div className="rounded border border-slate-200 bg-white py-1">
                      N₂: <strong>{primary.map.n2_pct}%</strong>
                    </div>
                  </div>

                  {primary.map.literature_source && (
                    <p className="mt-1 line-clamp-3 text-[11px] leading-snug text-slate-600" title={primary.map.literature_source}>
                      <strong>Provenance:</strong> {primary.map.literature_source}
                    </p>
                  )}
                </div>
              ) : (
                <div className="mt-3 rounded border border-slate-200 bg-white p-3 text-[11px] text-slate-600">
                  <p className="font-medium text-slate-800">No Gas Composition Issued</p>
                  <p className="mt-0.5">
                    Mode <code className="font-mono">{primary.map.mode}</code> (
                    <code className="font-mono">{primary.evidence_level}</code>) does not issue synthetic gas percentages (§5.3).
                  </p>
                </div>
              )}
            </div>

            {/* Deterministic Score Breakdown */}
            <div className="rounded-lg border border-slate-200 bg-slate-50/70 p-3.5 text-xs">
              <div className="flex items-center justify-between">
                <h3 className="flex items-center gap-1.5 font-semibold text-slate-900">
                  <Award className="h-4 w-4 text-teal-700" />
                  Score Breakdown
                </h3>
                <span className="font-mono text-[11px] text-slate-600">
                  E = {primary.score.evidence_factor.toFixed(2)}
                </span>
              </div>

              <div className="mt-3 space-y-2.5">
                {[
                  { label: "Protection (P)", val: primary.score.protection, color: "bg-teal-700" },
                  { label: "Cost Efficiency (C)", val: primary.score.cost, color: "bg-slate-700" },
                  {
                    label: "Sustainability (S)",
                    val: primary.score.sustainability,
                    color: "bg-emerald-600",
                  },
                ].map((row) => (
                  <div key={row.label}>
                    <div className="flex justify-between text-[11px]">
                      <span className="text-slate-700">{row.label}</span>
                      <span className="font-mono font-semibold text-slate-900">
                        {(row.val * 100).toFixed(0)}%
                      </span>
                    </div>
                    <div className="mt-1 h-2 w-full overflow-hidden rounded-full bg-slate-200">
                      <div
                        style={{ width: `${Math.min(100, Math.round(row.val * 100))}%` }}
                        className={`h-full ${row.color}`}
                      />
                    </div>
                  </div>
                ))}

                <div className="mt-2 border-t border-slate-200 pt-2 font-mono text-[10px] text-slate-500">
                  <div>
                    req_id: <strong className="text-slate-700">{result.request_id}</strong>
                  </div>
                  <div>
                    versions: engine {result.versions.engine} · rules {result.versions.ruleset} · data{" "}
                    {result.versions.data}
                  </div>
                </div>
              </div>
            </div>
          </div>
        </section>
      )}

      {/* 4. Genuine-Contrast Alternative Candidates */}
      {primary && (result.alternatives.length > 0 || result.alternatives_note) && (
        <section className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
          <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
            <h3 className="text-sm font-semibold text-slate-900">
              Genuine-Contrast Alternatives ({result.alternatives.length})
            </h3>
            {result.alternatives_note && (
              <span className="flex items-center gap-1 text-[11px] text-slate-500">
                <Info className="h-3.5 w-3.5 text-slate-400" />
                {result.alternatives_note}
              </span>
            )}
          </div>

          {result.alternatives.length > 0 && (
            <div className="grid gap-3 md:grid-cols-3">
              {result.alternatives.map((alt) => (
                <div
                  key={alt.code}
                  className="rounded-lg border border-slate-200 bg-slate-50/60 p-3 text-xs"
                >
                  <div className="flex items-center justify-between gap-1">
                    <span className="rounded border border-teal-300 bg-teal-50 px-1.5 py-0.5 text-[10px] font-semibold text-teal-900">
                      {contrastBadgeLabel(alt.contrast_reason)}
                    </span>
                    <span className="font-mono text-sm font-bold text-slate-900">
                      {alt.score.total.toFixed(1)}
                    </span>
                  </div>
                  <div className="mt-1.5 font-mono text-sm font-bold text-slate-900">
                    {alt.code}
                  </div>
                  <div className="text-[11px] text-slate-600">{alt.name}</div>
                  <div className="mt-2 flex flex-wrap gap-1.5 font-mono text-[10px] text-slate-700">
                    <span className="rounded border border-slate-200 bg-white px-1.5 py-0.5">
                      {formatBadgeLabel(alt.format_type)}
                    </span>
                    <span className="rounded border border-slate-200 bg-white px-1.5 py-0.5">
                      Cost {alt.cost_tier}/5
                    </span>
                    <span className="rounded border border-slate-200 bg-white px-1.5 py-0.5">
                      Grade {alt.sustainability.grade} ({alt.sustainability.score})
                    </span>
                    <span className="rounded border border-slate-200 bg-white px-1.5 py-0.5">
                      {alt.map.mode}
                    </span>
                  </div>
                </div>
              ))}
            </div>
          )}
        </section>
      )}

      {/* 5. Grounded Explanation & Citations Panel */}
      <section
        data-testid="explanation-panel"
        className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm"
      >
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-200 pb-3">
          <h3 className="flex items-center gap-1.5 text-sm font-semibold text-slate-900">
            <Sparkles className="h-4 w-4 text-teal-700" />
            Technical Rationale &amp; Literature Grounding
          </h3>
          <span
            data-testid="explanation-mode-badge"
            className={`rounded-md border px-2.5 py-0.5 text-xs font-semibold ${expMeta.classes}`}
          >
            {expMeta.label}
          </span>
        </div>

        {result.explanation ? (
          <div className="mt-4 space-y-3 text-xs leading-relaxed text-slate-800">
            <div className="rounded-lg border border-slate-200 bg-slate-50 p-3">
              <div className="text-[11px] font-semibold uppercase tracking-wider text-slate-500">
                Summary
              </div>
              <p className="mt-1 text-sm font-medium text-slate-900">
                {result.explanation.summary}
              </p>
            </div>

            <div className="grid gap-3 md:grid-cols-2">
              <div className="rounded-lg border border-slate-200 p-3">
                <div className="text-[11px] font-semibold uppercase tracking-wider text-slate-500">
                  Barrier Rationale
                </div>
                <p className="mt-1 text-slate-700">{result.explanation.barrier_rationale}</p>
              </div>
              <div className="rounded-lg border border-slate-200 p-3">
                <div className="text-[11px] font-semibold uppercase tracking-wider text-slate-500">
                  Atmosphere &amp; MAP Rationale
                </div>
                <p className="mt-1 text-slate-700">{result.explanation.map_rationale}</p>
              </div>
            </div>

            {result.explanation.safety_notes.length > 0 && (
              <div className="rounded-lg border border-amber-200 bg-amber-50/50 p-3">
                <div className="text-[11px] font-semibold uppercase tracking-wider text-amber-900">
                  Safety &amp; Regulatory Notes
                </div>
                <ul className="mt-1 list-disc space-y-1 pl-4 text-slate-800">
                  {result.explanation.safety_notes.map((sn, i) => (
                    <li key={i}>{sn}</li>
                  ))}
                </ul>
              </div>
            )}

            {result.explanation.tradeoffs_vs_alternatives.length > 0 && (
              <div className="rounded-lg border border-slate-200 p-3">
                <div className="text-[11px] font-semibold uppercase tracking-wider text-slate-500">
                  Trade-Offs vs. Alternatives
                </div>
                <ul className="mt-1 list-disc space-y-1 pl-4 text-slate-700">
                  {result.explanation.tradeoffs_vs_alternatives.map((tr, i) => (
                    <li key={i}>{tr}</li>
                  ))}
                </ul>
              </div>
            )}
          </div>
        ) : (
          <p className="mt-3 text-xs text-slate-500">
            AI Grounded Explanation was disabled for this request (<code className="font-mono">explain=false</code>). Deterministic engine scores and retrieved literature citations remain available below.
          </p>
        )}

        {/* Expandable Literature Citations */}
        <div className="mt-4 border-t border-slate-200 pt-3">
          <button
            type="button"
            onClick={() => setCitationsOpen((o) => !o)}
            className="flex w-full items-center justify-between text-left text-xs font-semibold text-slate-800"
          >
            <span className="flex items-center gap-1.5">
              <BookOpen className="h-4 w-4 text-teal-700" />
              Literature &amp; Regulatory Citations ({result.citations.length})
            </span>
            {citationsOpen ? (
              <ChevronDown className="h-4 w-4 text-slate-500" />
            ) : (
              <ChevronRight className="h-4 w-4 text-slate-500" />
            )}
          </button>

          {citationsOpen && (
            <div className="mt-3 space-y-2">
              {result.citations.length === 0 ? (
                <p className="text-xs text-slate-500">
                  No literature chunks returned (vector index unavailable or insufficient input data).
                </p>
              ) : (
                result.citations.map((cit: Citation) => {
                  const isReferenced = citedSet.has(cit.chunk_id);
                  return (
                    <div
                      key={cit.chunk_id}
                      data-testid={`citation-${cit.chunk_id}`}
                      className={`rounded-lg border p-3 text-xs ${
                        isReferenced
                          ? "border-teal-400 bg-teal-50/40"
                          : "border-slate-200 bg-slate-50/40"
                      }`}
                    >
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <div className="flex flex-wrap items-center gap-1.5">
                          <FileText className="h-3.5 w-3.5 text-slate-500" />
                          <span className="font-mono font-semibold text-slate-900">
                            {cit.source_file}
                          </span>
                          <span className="rounded border border-slate-300 bg-white px-1.5 py-0.5 font-mono text-[10px] text-slate-700">
                            p. {cit.page_number}
                          </span>
                          <span className="rounded border border-slate-200 bg-white px-1.5 py-0.5 text-[10px] text-slate-600">
                            {cit.topic.replace(/_/g, " ")}
                          </span>
                          {isReferenced && (
                            <span className="rounded bg-teal-700 px-1.5 py-0.5 text-[10px] font-semibold text-white">
                              Referenced in Explanation
                            </span>
                          )}
                        </div>
                        <span className="font-mono text-[11px] text-slate-500">
                          rel {(cit.relevance_score * 100).toFixed(0)}%
                        </span>
                      </div>
                      <p className="mt-1.5 text-[11px] leading-relaxed text-slate-700">
                        {cit.excerpt}
                      </p>
                    </div>
                  );
                })
              )}
            </div>
          )}
        </div>
      </section>

      {/* 6. Expandable Rejected Candidates Audit Trace */}
      <section
        data-testid="rejected-audit-section"
        className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm"
      >
        <button
          type="button"
          onClick={() => setRejectedOpen((o) => !o)}
          className="flex w-full items-center justify-between text-left text-sm font-semibold text-slate-900"
        >
          <span>
            Rejected Candidates Audit Trace ({result.rejected.length})
          </span>
          {effectiveRejectedOpen ? (
            <ChevronDown className="h-4 w-4 text-slate-500" />
          ) : (
            <ChevronRight className="h-4 w-4 text-slate-500" />
          )}
        </button>

        {effectiveRejectedOpen && (
          <div className="mt-3 space-y-3">
            <div className="flex flex-wrap items-center gap-2 text-xs">
              <div className="flex items-center gap-1.5">
                <Filter className="h-3.5 w-3.5 text-slate-500" />
                <label htmlFor="rule-filter-select" className="font-medium text-slate-700">
                  Gate:
                </label>
                <select
                  id="rule-filter-select"
                  value={ruleFilter}
                  onChange={(e) => setRuleFilter(e.target.value)}
                  className="rounded border border-slate-300 bg-white px-2 py-1 font-mono text-xs"
                >
                  <option value="ALL">All gates ({result.rejected.length})</option>
                  {uniqueRuleIds.map((rid) => (
                    <option key={rid} value={rid}>
                      {rid}
                    </option>
                  ))}
                </select>
              </div>
              <input
                type="search"
                value={rejSearch}
                onChange={(e) => setRejSearch(e.target.value)}
                placeholder="Filter by structure code or reason…"
                aria-label="Filter rejected structures"
                className="min-w-[220px] flex-1 rounded border border-slate-300 px-2.5 py-1 text-xs"
              />
            </div>

            <div className="overflow-x-auto rounded-lg border border-slate-200">
              <table className="min-w-full divide-y divide-slate-200 text-left text-xs">
                <thead className="bg-slate-50 text-[11px] font-semibold uppercase text-slate-600">
                  <tr>
                    <th className="px-3 py-2">Structure / Mode</th>
                    <th className="px-3 py-2">Rule Gate</th>
                    <th className="px-3 py-2">Measured vs Limit</th>
                    <th className="px-3 py-2">Engineering Reason</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 bg-white">
                  {filteredRejected.map((r, idx) => (
                    <tr key={`${r.code}-${r.rule_id}-${r.mode ?? idx}`}>
                      <td className="whitespace-nowrap px-3 py-2 font-mono font-semibold text-slate-900">
                        {r.code}
                        {r.mode && (
                          <span className="ml-1.5 rounded border border-slate-300 bg-slate-100 px-1.5 py-0.5 text-[10px] font-normal text-slate-700">
                            mode:{r.mode}
                          </span>
                        )}
                      </td>
                      <td className="whitespace-nowrap px-3 py-2">
                        <span className="rounded border border-red-200 bg-red-50 px-1.5 py-0.5 font-mono text-[11px] font-semibold text-red-800">
                          {r.rule_id}
                        </span>
                      </td>
                      <td className="whitespace-nowrap px-3 py-2 font-mono text-[11px] text-slate-600">
                        {r.measured != null ? `${r.measured} / ${r.limit ?? "—"}` : "—"}
                      </td>
                      <td className="px-3 py-2 text-slate-700">{r.message}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}
      </section>
    </div>
  );
}
