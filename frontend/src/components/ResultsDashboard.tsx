import { useEffect, useState } from "react";
import {
  AlertOctagon,
  AlertTriangle,
  BookOpen,
  Check,
  ChevronDown,
  ChevronRight,
  ClipboardCopy,
  Copy,
  FileText,
  Filter,
  History,
  Info,
  Layers,
  Printer,
  ShieldAlert,
  ShieldCheck,
  Sparkles,
  XCircle,
} from "lucide-react";
import type {
  CandidateEvaluation,
  Citation,
  ExplanationMode,
  RecommendationResponse,
} from "../types/api";
import {
  buildSpecSheetMarkdown,
  formatAtmosphereMode,
  formatCitationTopic,
  formatFormatType,
  formatLayerRole,
  formatMechanicalRating,
  formatPhysicalState,
  safeScrollToTop,
  titleCaseToken,
} from "../utils/formatters";
import { GLOSSARY, InfoTooltip } from "./InfoTooltip";

export type ReportSubTab = "decision" | "evidence" | "audit";

export interface RecentRunEntry {
  request_id: string;
  label: string;
  structure_code: string;
  shelf_life_days: number | null;
  temp_c: number;
  jurisdiction: string;
  timestamp: number;
  response: RecommendationResponse;
}

interface ResultsDashboardProps {
  result: RecommendationResponse | null;
  isLoading: boolean;
  error: string | null;
  isExplanationLoading?: boolean;
  explanationError?: string | null;
  onEditInputs?: () => void;
  recentRuns?: RecentRunEntry[];
  onSelectRecentRun?: (requestId: string) => void;
}

function evidenceLabel(ev: CandidateEvaluation["evidence_level"]): {
  label: string;
  classes: string;
} {
  switch (ev) {
    case "optimal":
      return {
        label: "Documented · Optimal",
        classes: "border-emerald-500/30 bg-emerald-500/10 text-emerald-300",
      };
    case "acceptable":
      return {
        label: "Documented · Acceptable",
        classes: "border-teal-500/30 bg-teal-500/10 text-teal-300",
      };
    case "conditional":
      return {
        label: "Documented · Conditional",
        classes: "border-amber-500/30 bg-amber-500/10 text-amber-300",
      };
    case "inferred":
      return {
        label: "Inferred · Barrier-Checked Only",
        classes: "border-white/10 bg-zinc-800/80 text-zinc-300",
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
        classes: "border-emerald-500/30 bg-emerald-500/10 text-emerald-300",
      };
    case "below_target":
      return {
        label: "Below Target · Validate",
        classes: "border-amber-500/30 bg-amber-500/10 text-amber-300",
      };
    case "unverified":
      return {
        label: "Shelf Life Unverified",
        classes: "border-white/10 bg-zinc-800/80 text-zinc-400",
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
        classes: "border-teal-500/30 bg-teal-500/15 text-teal-300",
      };
    case "template_fallback":
      return {
        label: "Template Fallback",
        classes: "border-amber-500/30 bg-amber-500/15 text-amber-300",
      };
    case "none":
      return {
        label: "Explanation Off",
        classes: "border-white/10 bg-zinc-800/80 text-zinc-400",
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

const MICRO_LABEL = "text-[11px] font-semibold uppercase tracking-wider text-zinc-400";

function MarginBar({ ratio, tone }: { ratio: number | null; tone: "teal" | "sky" }) {
  if (ratio == null) return null;
  const pct = Math.max(0, Math.min(100, Math.round(ratio * 100)));
  return (
    <div className="mt-2.5">
      <div className="h-1.5 w-full overflow-hidden rounded-full bg-zinc-800 shadow-[inset_0_1px_2px_rgba(0,0,0,0.6)]">
        <div
          style={{ width: `${pct}%` }}
          className={`h-full rounded-full transition-all duration-200 ease-out ${
            tone === "teal" ? "bg-teal-400" : "bg-sky-400"
          }`}
        />
      </div>
      <div className="mt-1 flex justify-between font-mono text-[10px] tabular-nums text-zinc-500">
        <span>0</span>
        <span>{pct}% of limit used</span>
      </div>
    </div>
  );
}

function DashboardSkeleton({ onEditInputs }: { onEditInputs?: () => void }) {
  return (
    <div className="space-y-5" aria-busy="true" data-testid="dashboard-loading-skeleton">
      <div className="flex items-center justify-between gap-3 rounded-2xl border border-white/[0.08] bg-zinc-900/75 px-4 py-3 shadow-card">
        {onEditInputs ? (
          <button
            type="button"
            onClick={onEditInputs}
            className="inline-flex items-center gap-1.5 whitespace-nowrap rounded-xl border border-white/10 bg-zinc-900 px-3 py-1.5 text-xs font-medium text-zinc-200 transition-all duration-150 ease-out hover:bg-zinc-800"
          >
            ← Edit Inputs
          </button>
        ) : (
          <div className="h-7 w-28 animate-pulse rounded-lg bg-zinc-800" />
        )}
        <div className="h-5 w-48 animate-pulse rounded bg-zinc-800" />
      </div>

      <div className="relative overflow-hidden rounded-2xl border border-teal-500/20 bg-zinc-900/80 p-5 shadow-card">
        <div className="mb-4 flex items-start justify-between gap-3">
          <div className="space-y-2">
            <div className="h-3 w-28 animate-pulse rounded bg-zinc-800" />
            <div className="h-7 w-64 animate-pulse rounded bg-zinc-800" />
          </div>
          <div className="h-12 w-24 animate-pulse rounded-xl bg-zinc-800" />
        </div>
        <div className="grid grid-cols-1 gap-4 xl:grid-cols-12">
          <div className="space-y-2 rounded-xl border border-white/[0.06] bg-zinc-950/65 p-4 xl:col-span-5">
            <div className="h-3 w-24 animate-pulse rounded bg-zinc-800" />
            <div className="h-12 animate-pulse rounded-lg bg-zinc-800/80" />
            <div className="h-9 animate-pulse rounded-lg bg-zinc-800/80" />
            <div className="h-14 animate-pulse rounded-lg bg-zinc-800/80" />
          </div>
          <div className="space-y-3 xl:col-span-7">
            <div className="grid grid-cols-2 gap-3">
              <div className="h-28 animate-pulse rounded-xl border border-white/[0.06] bg-zinc-950/65" />
              <div className="h-28 animate-pulse rounded-xl border border-white/[0.06] bg-zinc-950/65" />
            </div>
            <div className="h-28 animate-pulse rounded-xl border border-white/[0.06] bg-zinc-950/65" />
          </div>
        </div>
        <div className="mt-4 grid grid-cols-3 gap-3 border-t border-white/[0.07] pt-4">
          <div className="h-8 animate-pulse rounded bg-zinc-800/80" />
          <div className="h-8 animate-pulse rounded bg-zinc-800/80" />
          <div className="h-8 animate-pulse rounded bg-zinc-800/80" />
        </div>
      </div>
      <p className="text-center font-mono text-[11px] tabular-nums text-zinc-500">
        Running Deterministic Rule Pipeline (R01–R11) &amp; Grounded Retrieval…
      </p>
    </div>
  );
}

function EmptyState({ onEditInputs }: { onEditInputs?: () => void }) {
  return (
    <div className="bg-engineering-grid relative flex min-h-[380px] flex-col items-center justify-center rounded-2xl border border-white/[0.08] bg-zinc-900/60 p-8 text-center shadow-card backdrop-blur-md">
      <div className="flex h-14 w-14 items-center justify-center rounded-2xl border border-teal-400/25 bg-zinc-900/90 text-teal-400 shadow-[0_0_32px_-6px_rgba(45,212,191,0.45)]">
        <Layers className="h-7 w-7" />
      </div>
      <h2 className="mt-4 font-display text-xl font-semibold tracking-tight text-zinc-50">
        Ready for Packaging Evaluation
      </h2>
      <p className="mt-1.5 max-w-md text-sm leading-relaxed text-zinc-400">
        Configure product, barrier, and distribution inputs to generate an auditable deterministic packaging report.
      </p>
      {onEditInputs && (
        <button
          type="button"
          onClick={onEditInputs}
          className="mt-5 inline-flex items-center gap-1.5 rounded-xl border border-white/10 bg-zinc-900 px-4 py-2 text-xs font-medium text-zinc-200 shadow-pill transition-all duration-150 ease-out hover:bg-zinc-800"
        >
          ← Edit Inputs
        </button>
      )}
    </div>
  );
}

async function writeClipboardText(text: string): Promise<boolean> {
  try {
    if (typeof navigator !== "undefined" && navigator.clipboard?.writeText) {
      await navigator.clipboard.writeText(text);
      return true;
    }
  } catch {
    // ignore clipboard permission error
  }
  return false;
}

export function ResultsDashboard({
  result,
  isLoading,
  error,
  isExplanationLoading = false,
  explanationError = null,
  onEditInputs,
  recentRuns = [],
  onSelectRecentRun,
}: ResultsDashboardProps) {
  const [activeTab, setActiveTab] = useState<ReportSubTab>("decision");
  const [trackedRequestId, setTrackedRequestId] = useState<string | null>(null);
  const [citationsOpen, setCitationsOpen] = useState(true);
  const [rejectedOpen, setRejectedOpen] = useState(true);
  const [ruleFilter, setRuleFilter] = useState<string>("ALL");
  const [rejSearch, setRejSearch] = useState<string>("");
  const [expandedChunks, setExpandedChunks] = useState<Set<string>>(new Set());

  const [copiedReqId, setCopiedReqId] = useState(false);
  const [copiedSpec, setCopiedSpec] = useState(false);
  const [recentMenuOpen, setRecentMenuOpen] = useState(false);

  // Reset sub-tab to 'decision' whenever a new submission begins or a new request_id arrives
  useEffect(() => {
    if (isLoading) {
      setActiveTab("decision");
      setRecentMenuOpen(false);
    }
  }, [isLoading]);

  useEffect(() => {
    if (!recentMenuOpen) return;
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape") setRecentMenuOpen(false);
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [recentMenuOpen]);

  if (result && result.request_id !== trackedRequestId) {
    setTrackedRequestId(result.request_id);
    setActiveTab("decision");
    setRuleFilter("ALL");
    setRejSearch("");
  }

  const handleSelectSubTab = (tab: ReportSubTab) => {
    setActiveTab(tab);
    safeScrollToTop();
  };

  const toggleChunk = (id: string) =>
    setExpandedChunks((prev) => {
      const next = new Set(prev);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });

  if (error) {
    return (
      <div
        role="alert"
        className="space-y-3 rounded-2xl border border-rose-500/35 bg-rose-950/45 p-5 text-sm text-rose-100 shadow-card"
      >
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2 font-semibold">
            <AlertOctagon className="h-5 w-5 text-rose-300" />
            Recommendation Request Error
          </div>
          {onEditInputs && (
            <button
              type="button"
              onClick={onEditInputs}
              className="rounded-xl border border-white/10 bg-zinc-900 px-3 py-1.5 text-xs font-medium text-zinc-200 hover:bg-zinc-800"
            >
              ← Edit Inputs
            </button>
          )}
        </div>
        <p className="text-xs text-rose-200/90">{error}</p>
      </div>
    );
  }

  if (isLoading) {
    return <DashboardSkeleton onEditInputs={onEditInputs} />;
  }

  if (!result) {
    return <EmptyState onEditInputs={onEditInputs} />;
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

  const rankedCount = Math.max(
    result.ranked_candidates.length,
    primary ? 1 + result.alternatives.length : 0,
  );
  const hasBanners = result.safety_flags.length > 0 || result.warnings.length > 0;
  const profile = result.effective_profile;
  const jurisdiction = profile.jurisdiction;

  const otrLimit = primary?.targets.otr_max ?? null;
  const otrRatio =
    primary && otrLimit != null && otrLimit > 0 ? primary.achieved.otr_effective / otrLimit : null;
  const wvtrLimit = primary?.targets.wvtr_max ?? null;
  const wvtrRatio =
    primary && wvtrLimit != null && wvtrLimit > 0 ? primary.achieved.wvtr / wvtrLimit : null;

  // Backend (filters.py R05_OTR) appends this audit note only when humidity switching
  // (humidity_sensitive && otr_wet present && RH_eff > otr_dry RH) is actually applied.
  const humidNote =
    primary?.audit_notes.find((n) => n.startsWith("Humidity-sensitive OTR adjusted")) ?? null;
  const humidActive = humidNote != null;

  async function handleCopyRequestId() {
    if (!result) return;
    await writeClipboardText(result.request_id);
    setCopiedReqId(true);
    window.setTimeout(() => setCopiedReqId(false), 1800);
  }

  async function handleCopySpecSheet() {
    if (!result) return;
    const md = buildSpecSheetMarkdown(result);
    await writeClipboardText(md);
    setCopiedSpec(true);
    window.setTimeout(() => setCopiedSpec(false), 2000);
  }

  function handleExportPdf() {
    if (typeof window !== "undefined" && typeof window.print === "function") {
      window.print();
    }
  }

  const renderRejectedAuditSection = () => (
    <section
      data-testid="rejected-audit-section"
      className="rounded-2xl border border-white/[0.08] bg-zinc-900/75 p-5 shadow-card backdrop-blur-md"
    >
      <button
        type="button"
        onClick={() => setRejectedOpen((o) => !o)}
        className="flex w-full items-center justify-between text-left font-display text-sm font-semibold tracking-tight text-zinc-50"
      >
        <span>Rejected Candidates Audit Trace ({result.rejected.length})</span>
        {effectiveRejectedOpen ? (
          <ChevronDown className="h-4 w-4 text-zinc-500 transition-all duration-150 ease-out" />
        ) : (
          <ChevronRight className="h-4 w-4 text-zinc-500 transition-all duration-150 ease-out" />
        )}
      </button>

      {effectiveRejectedOpen && (
        <div className="mt-3.5 space-y-3">
          <div className="no-print flex flex-wrap items-center gap-2 text-xs">
            <Filter className="h-3.5 w-3.5 text-zinc-500" />
            <div role="group" aria-label="Filter by rule gate" className="flex flex-wrap items-center gap-1.5">
              {["ALL", ...uniqueRuleIds].map((rid) => {
                const active = ruleFilter === rid;
                const count =
                  rid === "ALL"
                    ? result.rejected.length
                    : result.rejected.filter((r) => r.rule_id === rid).length;
                return (
                  <button
                    key={rid}
                    type="button"
                    aria-pressed={active}
                    onClick={() => setRuleFilter(rid)}
                    className={`rounded-md border px-2 py-0.5 font-mono text-[11px] tabular-nums transition-all duration-150 ease-out ${
                      active
                        ? "border-teal-400/50 bg-teal-500/15 text-teal-200"
                        : "border-white/[0.08] bg-zinc-950/60 text-zinc-400 hover:border-white/20 hover:text-zinc-200"
                    }`}
                  >
                    {rid === "ALL" ? "All" : rid} · {count}
                  </button>
                );
              })}
            </div>
            <input
              type="search"
              value={rejSearch}
              onChange={(e) => setRejSearch(e.target.value)}
              placeholder="Filter by structure code or reason…"
              aria-label="Filter rejected structures"
              className="min-w-[220px] flex-1 rounded-lg border border-white/[0.08] bg-zinc-950/80 px-2.5 py-1.5 text-xs text-zinc-100 placeholder:text-zinc-500 transition-all duration-150 ease-out focus:border-teal-400/60 focus:outline-none focus:ring-2 focus:ring-teal-500/20"
            />
          </div>

          <div className="overflow-x-auto rounded-xl border border-white/[0.07]">
            <table className="min-w-full divide-y divide-white/[0.05] text-left text-xs">
              <thead className="border-b border-white/[0.07] bg-zinc-950/80 text-[11px] font-semibold uppercase tracking-wider text-zinc-400">
                <tr>
                  <th className="px-3 py-2.5">Structure / Mode</th>
                  <th className="px-3 py-2.5">Rule Gate</th>
                  <th className="px-3 py-2.5">Measured vs Limit</th>
                  <th className="px-3 py-2.5">Engineering Reason</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-white/[0.05]">
                {filteredRejected.length === 0 && (
                  <tr>
                    <td colSpan={4} className="px-3 py-4 text-center text-zinc-500">
                      No rejections match the current filter.
                    </td>
                  </tr>
                )}
                {filteredRejected.map((r, idx) => (
                  <tr
                    key={`${r.code}-${r.rule_id}-${r.mode ?? idx}`}
                    className="transition-colors duration-150 ease-out hover:bg-white/[0.025]"
                  >
                    <td className="whitespace-nowrap px-3 py-2.5 font-mono font-semibold text-zinc-100">
                      {r.code}
                      {r.mode && (
                        <span className="ml-1.5 rounded-md border border-white/10 bg-zinc-800/80 px-1.5 py-0.5 font-sans text-[10px] font-medium text-zinc-300">
                          {formatAtmosphereMode(r.mode)}
                        </span>
                      )}
                    </td>
                    <td className="whitespace-nowrap px-3 py-2.5">
                      <span className="rounded-md border border-rose-500/25 bg-rose-500/[0.12] px-1.5 py-0.5 font-mono text-[11px] font-semibold text-rose-300">
                        {r.rule_id}
                      </span>
                    </td>
                    <td className="whitespace-nowrap px-3 py-2.5 font-mono text-[11px] tabular-nums text-zinc-400">
                      {r.measured != null ? `${r.measured} / ${r.limit ?? "—"}` : "—"}
                    </td>
                    <td className="px-3 py-2.5 leading-relaxed text-zinc-300">{r.message}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </section>
  );

  return (
    <div className="print-report space-y-5">
      {/* 1. Top Report Context, What-If Switcher & Spec Export Bar (Always Visible) */}
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-white/[0.08] bg-zinc-900/75 px-4 py-3 shadow-card backdrop-blur-md">
        <div className="flex flex-wrap items-center gap-2.5">
          {onEditInputs && (
            <button
              type="button"
              onClick={onEditInputs}
              className="no-print inline-flex items-center gap-1.5 whitespace-nowrap rounded-xl border border-white/10 bg-zinc-900 px-3 py-1.5 text-xs font-medium text-zinc-200 shadow-pill transition-all duration-150 ease-out hover:border-white/20 hover:bg-zinc-800 hover:text-zinc-50"
            >
              ← Edit Inputs
            </button>
          )}

          <div className="flex flex-wrap items-center gap-2 text-xs">
            <span className="font-display font-semibold text-zinc-100">{profile.name}</span>
            <span className="rounded-md border border-white/[0.08] bg-zinc-950/75 px-2 py-0.5 text-[11px] font-medium text-zinc-300">
              {formatPhysicalState(profile.physical_state)}
            </span>
            {profile.target_shelf_life_days != null && (
              <span className="rounded-md border border-white/[0.08] bg-zinc-950/75 px-2 py-0.5 font-mono text-[11px] tabular-nums text-zinc-300">
                {profile.target_shelf_life_days}d target
              </span>
            )}
            <span className="rounded-md border border-white/[0.08] bg-zinc-950/75 px-2 py-0.5 font-mono text-[11px] tabular-nums text-zinc-300">
              {profile.storage_temp_c}°C {titleCaseToken(profile.storage_type)}
            </span>
            <span className="rounded-md border border-teal-500/25 bg-teal-500/10 px-2 py-0.5 font-mono text-[11px] font-medium text-teal-300">
              {jurisdiction}
            </span>
          </div>
        </div>

        {/* Right Cluster: Recent Runs + Export Actions + Copyable Audit Telemetry */}
        <div className="flex flex-wrap items-center gap-2">
          {/* Session Run History / What-If Switcher */}
          {recentRuns.length > 1 && onSelectRecentRun && (
            <div className="no-print relative">
              <button
                type="button"
                data-testid="recent-runs-trigger"
                aria-expanded={recentMenuOpen}
                onClick={() => setRecentMenuOpen((o) => !o)}
                className="inline-flex items-center gap-1.5 whitespace-nowrap rounded-xl border border-white/10 bg-zinc-950/80 px-2.5 py-1.5 text-xs font-medium text-zinc-200 transition-all duration-150 ease-out hover:border-teal-400/40 hover:bg-zinc-900"
              >
                <History className="h-3.5 w-3.5 text-teal-400" />
                <span>Recent Runs ({recentRuns.length})</span>
                <ChevronDown
                  className={`h-3.5 w-3.5 text-zinc-400 transition-transform duration-150 ease-out ${
                    recentMenuOpen ? "rotate-180" : ""
                  }`}
                />
              </button>

              {recentMenuOpen && (
                <div
                  role="menu"
                  data-testid="recent-runs-menu"
                  className="animate-fade-in-up absolute right-0 top-full z-40 mt-2 w-80 rounded-2xl border border-white/15 bg-zinc-950 p-2 shadow-card"
                >
                  <div className="px-2.5 py-1 text-[10px] font-semibold uppercase tracking-wider text-zinc-500">
                    Session What-If History (Zero Refetch)
                  </div>
                  <div className="mt-1 space-y-1">
                    {recentRuns.map((run) => {
                      const isCurrent = run.request_id === result.request_id;
                      return (
                        <button
                          key={run.request_id}
                          type="button"
                          role="menuitem"
                          onClick={() => {
                            setRecentMenuOpen(false);
                            onSelectRecentRun(run.request_id);
                          }}
                          className={`flex w-full items-start justify-between gap-2 rounded-xl border px-3 py-2 text-left text-xs transition-all duration-150 ease-out ${
                            isCurrent
                              ? "border-teal-500/40 bg-teal-500/10 text-zinc-50"
                              : "border-transparent bg-zinc-900/60 text-zinc-300 hover:border-white/10 hover:bg-zinc-900"
                          }`}
                        >
                          <div className="min-w-0">
                            <div className="flex items-center gap-1.5">
                              <span className="truncate font-mono text-xs font-semibold text-teal-300">
                                {run.structure_code}
                              </span>
                              {isCurrent && (
                                <span className="rounded bg-teal-400 px-1.5 py-0.5 text-[9px] font-semibold uppercase text-zinc-950">
                                  Active
                                </span>
                              )}
                            </div>
                            <div className="mt-0.5 truncate text-[11px] text-zinc-300">
                              {run.label}
                            </div>
                            <div className="mt-0.5 font-mono text-[10px] tabular-nums text-zinc-500">
                              {run.shelf_life_days != null ? `${run.shelf_life_days}d · ` : ""}
                              {run.temp_c}°C · {run.jurisdiction} · #{run.request_id.slice(0, 6)}
                            </div>
                          </div>
                        </button>
                      );
                    })}
                  </div>
                </div>
              )}
            </div>
          )}

          {/* One-Click Spec Export */}
          <button
            type="button"
            onClick={handleCopySpecSheet}
            className="no-print inline-flex items-center gap-1.5 whitespace-nowrap rounded-xl border border-white/10 bg-zinc-950/80 px-2.5 py-1.5 text-xs font-medium text-zinc-200 transition-all duration-150 ease-out hover:border-teal-400/40 hover:bg-zinc-900"
          >
            {copiedSpec ? (
              <>
                <Check className="h-3.5 w-3.5 text-emerald-400" />
                <span className="text-emerald-300">Spec Copied</span>
              </>
            ) : (
              <>
                <ClipboardCopy className="h-3.5 w-3.5 text-zinc-400" />
                <span>Copy Spec Sheet</span>
              </>
            )}
          </button>

          <button
            type="button"
            onClick={handleExportPdf}
            className="no-print inline-flex items-center gap-1.5 whitespace-nowrap rounded-xl border border-white/10 bg-zinc-950/80 px-2.5 py-1.5 text-xs font-medium text-zinc-200 transition-all duration-150 ease-out hover:border-white/20 hover:bg-zinc-900"
          >
            <Printer className="h-3.5 w-3.5 text-zinc-400" />
            <span>Export PDF</span>
          </button>

          {/* Audit Telemetry Strip with Click-to-Copy request_id */}
          <div
            data-testid="audit-strip"
            className="flex flex-wrap items-center gap-2 font-mono text-[11px] tabular-nums text-zinc-400"
          >
            <button
              type="button"
              data-testid="copy-request-id-btn"
              onClick={handleCopyRequestId}
              title="Click to copy deterministic request_id"
              aria-label={`Copy request ID ${result.request_id}`}
              className="inline-flex items-center gap-1.5 rounded-md border border-white/10 bg-zinc-950/80 px-2 py-0.5 text-zinc-100 transition-colors duration-150 ease-out hover:border-teal-400/40 hover:text-teal-200"
            >
              <span className="text-zinc-500">req</span>
              <span>{result.request_id}</span>
              {copiedReqId ? (
                <span className="text-[10px] font-semibold text-emerald-300">Copied</span>
              ) : (
                <Copy className="no-print h-2.5 w-2.5 text-zinc-500" />
              )}
            </button>
            <span className="hidden text-zinc-500 xl:inline">
              v{result.versions.engine}/{result.versions.ruleset}
            </span>
            <span className="rounded-md border border-emerald-500/25 bg-emerald-500/10 px-1.5 py-0.5 text-emerald-300">
              {rankedCount} ranked
            </span>
            <span className="rounded-md border border-white/10 bg-zinc-950/80 px-1.5 py-0.5 text-zinc-300">
              {result.rejected.length} rejected
            </span>
          </div>
        </div>
      </div>

      {/* 2. Pinned Food-Safety & Warning Strip (Always Visible Above Tabs) */}
      {hasBanners && (
        <section
          aria-label="Safety Flags and Engineering Warnings"
          className="space-y-2.5"
        >
          {result.safety_flags.map((sf) => (
            <div
              key={sf.flag}
              data-testid={`safety-flag-${sf.flag}`}
              className="rounded-xl border border-rose-500/35 bg-rose-950/45 p-4 text-xs text-rose-100 shadow-card"
            >
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="flex items-center gap-2">
                  <span className="flex h-6 w-6 items-center justify-center rounded-md bg-rose-500/15 text-rose-300 shadow-[0_0_12px_rgba(244,63,94,0.35)]">
                    <ShieldAlert className="h-4 w-4" />
                  </span>
                  <span className="rounded-md border border-rose-500/30 bg-rose-500/15 px-2 py-0.5 font-mono text-xs font-semibold text-rose-300">
                    {sf.flag}
                  </span>
                </span>
                {sf.ph_unverified && (
                  <span className="inline-flex items-center gap-1.5 rounded-md border border-amber-500/30 bg-amber-500/10 px-2 py-0.5 font-mono text-[10px] font-semibold text-amber-300">
                    <span>pH Unverified · Conservative Low-Acid Rule</span>
                    <InfoTooltip term="pH Unverified" definition={GLOSSARY.PH_UNVERIFIED} align="right" />
                  </span>
                )}
              </div>
              <p className="mt-2 leading-relaxed text-rose-100/90">{sf.message}</p>
            </div>
          ))}

          {result.warnings.map((w, idx) => (
            <div
              key={idx}
              data-testid="engine-warning-card"
              className="flex items-start gap-2.5 rounded-xl border border-amber-500/30 bg-amber-950/40 p-3.5 text-xs text-amber-100"
            >
              <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-300" />
              <p className="leading-relaxed">{w}</p>
            </div>
          ))}
        </section>
      )}

      {/* 3. Segmented Report Sub-Tabs */}
      <div
        role="tablist"
        aria-label="Report sections"
        className="no-print inline-flex flex-wrap gap-1 rounded-xl border border-white/[0.07] bg-zinc-900/90 p-1"
      >
        <button
          type="button"
          role="tab"
          aria-selected={activeTab === "decision"}
          onClick={() => handleSelectSubTab("decision")}
          className={`inline-flex items-center gap-2 whitespace-nowrap rounded-lg px-3.5 py-1.5 text-xs font-medium transition-all duration-150 ease-out ${
            activeTab === "decision"
              ? "border border-white/10 bg-zinc-800 text-zinc-50 shadow-pill"
              : "border border-transparent text-zinc-400 hover:text-zinc-200"
          }`}
        >
          <span>Decision</span>
        </button>

        <button
          type="button"
          role="tab"
          aria-selected={activeTab === "evidence"}
          onClick={() => handleSelectSubTab("evidence")}
          className={`inline-flex items-center gap-2 whitespace-nowrap rounded-lg px-3.5 py-1.5 text-xs font-medium transition-all duration-150 ease-out ${
            activeTab === "evidence"
              ? "border border-white/10 bg-zinc-800 text-zinc-50 shadow-pill"
              : "border border-transparent text-zinc-400 hover:text-zinc-200"
          }`}
        >
          <span>Rationale &amp; Evidence</span>
          {isExplanationLoading && (
            <span
              aria-label="Explanation loading"
              className="h-2 w-2 animate-pulse rounded-full bg-teal-400 shadow-[0_0_8px_rgba(45,212,191,0.75)]"
            />
          )}
          <span className="rounded-md border border-white/10 bg-zinc-950/80 px-1.5 py-0.5 font-mono text-[10px] tabular-nums text-zinc-300">
            {result.citations.length}
          </span>
        </button>

        <button
          type="button"
          role="tab"
          aria-selected={activeTab === "audit"}
          onClick={() => handleSelectSubTab("audit")}
          className={`inline-flex items-center gap-2 whitespace-nowrap rounded-lg px-3.5 py-1.5 text-xs font-medium transition-all duration-150 ease-out ${
            activeTab === "audit"
              ? "border border-white/10 bg-zinc-800 text-zinc-50 shadow-pill"
              : "border border-transparent text-zinc-400 hover:text-zinc-200"
          }`}
        >
          <span>Alternatives &amp; Audit</span>
          <span className="rounded-md border border-white/10 bg-zinc-950/80 px-1.5 py-0.5 font-mono text-[10px] tabular-nums text-zinc-300">
            {result.alternatives.length} / {result.rejected.length}
          </span>
        </button>
      </div>

      {/* 4. Active Sub-Tab Panel */}
      {activeTab === "decision" && (
        <div key="panel-decision" className="animate-fade-in-up space-y-5">
          {result.status !== "ok" || !primary ? (
            <>
              <section
                data-testid="empty-solution-card"
                className="rounded-2xl border border-white/[0.08] bg-zinc-900/80 p-6 shadow-card backdrop-blur-md"
              >
                <div className="flex items-start gap-3">
                  <XCircle className="mt-0.5 h-6 w-6 shrink-0 text-rose-400" />
                  <div>
                    <div className="flex flex-wrap items-center gap-2">
                      <h2 className="font-display text-base font-semibold tracking-tight text-zinc-50">
                        {result.status === "no_feasible_solution"
                          ? "No Feasible Packaging Structure Found"
                          : "Insufficient Barrier / Sensitivity Data"}
                      </h2>
                      <span className="rounded-md border border-white/10 bg-zinc-950/80 px-2 py-0.5 font-mono text-[11px] font-semibold tabular-nums text-zinc-300">
                        status: {result.status}
                      </span>
                      <span className="font-mono text-[11px] tabular-nums text-zinc-500">
                        req:{result.request_id}
                      </span>
                    </div>
                    <p className="mt-1.5 text-xs leading-relaxed text-zinc-400">
                      {result.status === "no_feasible_solution"
                        ? `All ${result.rejected.length} evaluated structure/mode candidates were eliminated by hard engineering constraints (R01–R11). Hard constraints are never relaxed—inspect the Rejection Audit Trace below to see which threshold eliminated each structure.`
                        : "Provide oxygen/moisture sensitivity levels or explicit OTR/WVTR limits so deterministic barrier gates can execute."}
                    </p>
                    {result.alternatives_note && (
                      <p className="mt-2 rounded-lg border border-white/[0.07] bg-zinc-950/65 px-3 py-1.5 text-xs text-zinc-300">
                        {result.alternatives_note}
                      </p>
                    )}
                  </div>
                </div>
              </section>

              {renderRejectedAuditSection()}
            </>
          ) : (
            <section
              data-testid="primary-recommendation-card"
              className="relative overflow-hidden rounded-2xl border border-teal-500/25 bg-zinc-900/80 p-5 shadow-card backdrop-blur-md sm:p-6"
            >
              <div className="pointer-events-none absolute inset-x-0 top-0 h-px bg-gradient-to-r from-transparent via-teal-400/40 to-transparent" />

              {/* Header Row */}
              <div className="flex flex-wrap items-start justify-between gap-4 border-b border-white/[0.07] pb-4">
                <div className="min-w-0">
                  <div className="flex flex-wrap items-center gap-1.5">
                    <span className="rounded-md bg-teal-400 px-2 py-0.5 text-[11px] font-semibold uppercase tracking-wide text-zinc-950">
                      Primary Pick
                    </span>
                    <span className="rounded-md border border-white/10 bg-zinc-800/80 px-2 py-0.5 text-xs font-medium text-zinc-200">
                      {formatFormatType(primary.format_type)}
                      <span className="sr-only"> ({primary.format_type.replace(/_/g, " ")})</span>
                    </span>
                    <span className="rounded-md border border-white/10 bg-zinc-950/70 px-2 py-0.5 font-mono text-xs tabular-nums text-zinc-300">
                      {primary.total_thickness_um} µm
                    </span>
                    <span
                      className={`rounded-md border px-2 py-0.5 text-xs font-medium ${evidenceLabel(primary.evidence_level).classes}`}
                    >
                      {evidenceLabel(primary.evidence_level).label}
                    </span>
                    <span
                      className={`rounded-md border px-2 py-0.5 text-xs font-medium ${shelfLifeBadge(primary.shelf_life.status).classes}`}
                    >
                      {shelfLifeBadge(primary.shelf_life.status).label}
                      {primary.shelf_life.documented_days != null
                        ? ` (${primary.shelf_life.documented_days}d doc)`
                        : ""}
                    </span>
                  </div>
                  <h2 className="mt-2.5 break-all font-display text-xl font-semibold tracking-tight text-zinc-50 sm:text-2xl">
                    {primary.code}
                  </h2>
                  <p className="mt-0.5 text-sm text-zinc-400">{primary.name}</p>
                </div>

                <div className="flex flex-wrap items-stretch gap-2.5">
                  <div
                    title={`Structure passed the ${jurisdiction} polymer-class compliance gate`}
                    className="flex flex-col justify-center rounded-xl border border-emerald-500/25 bg-emerald-500/10 px-3 py-2"
                  >
                    <div className="text-[10px] font-semibold uppercase tracking-wider text-emerald-300/80">
                      Compliance
                    </div>
                    <div className="flex items-center gap-1 font-mono text-sm font-semibold text-emerald-300">
                      <ShieldCheck className="h-3.5 w-3.5" />
                      {jurisdiction}
                    </div>
                  </div>
                  <div className="rounded-xl border border-white/10 bg-zinc-950/65 px-3 py-2 text-center">
                    <div className="text-[10px] font-semibold uppercase tracking-wider text-zinc-500">
                      Cost Tier
                    </div>
                    <div className="font-mono text-base font-semibold tabular-nums text-zinc-100">
                      {primary.cost_tier}/5
                    </div>
                  </div>
                  <div className="rounded-xl border border-white/10 bg-zinc-950/65 px-3 py-2 text-center">
                    <div className="text-[10px] font-semibold uppercase tracking-wider text-zinc-500">
                      Sustainability
                    </div>
                    <div className="font-mono text-base font-semibold tabular-nums text-zinc-100">
                      Grade {primary.sustainability.grade}{" "}
                      <span className="text-xs font-normal text-zinc-400">
                        ({primary.sustainability.score})
                      </span>
                    </div>
                  </div>
                  <div className="rounded-xl border border-teal-400/30 bg-teal-500/10 px-4 py-2 text-center shadow-[0_0_24px_-8px_rgba(45,212,191,0.5)]">
                    <div className="flex items-center justify-center gap-1 text-[10px] font-semibold uppercase tracking-wider text-teal-300">
                      <span>Composite Score</span>
                      <InfoTooltip term="Composite Score" definition={GLOSSARY.COMPOSITE_SCORE} align="right" />
                    </div>
                    <div className="font-mono text-2xl font-semibold tabular-nums text-teal-200">
                      {primary.score.total.toFixed(1)}
                    </div>
                  </div>
                </div>
              </div>

              {/* 2-Column Internal Bento */}
              <div className="mt-4 grid grid-cols-1 gap-4 xl:grid-cols-12">
                {/* Left: Outer → Inner Layer Stack */}
                <div className="rounded-xl border border-white/[0.06] bg-zinc-950/65 p-4 xl:col-span-5">
                  <div className="mb-3 flex items-center justify-between gap-2">
                    <span className={MICRO_LABEL}>Layer Stack</span>
                    <span className="font-mono text-[11px] tabular-nums text-zinc-500">
                      Outer → Inner · {primary.total_thickness_um} µm
                    </span>
                  </div>
                  <div className="flex flex-col gap-1.5">
                    {primary.layers.map((lyr, idx) => {
                      const isLast = idx === primary.layers.length - 1;
                      const tone = layerTone(lyr.material, lyr.function, isLast);
                      const heightPx = Math.max(
                        44,
                        Math.round(
                          (lyr.thickness_um / Math.max(primary.total_thickness_um, 1)) * 180,
                        ),
                      );
                      return (
                        <div
                          key={lyr.position}
                          style={{ minHeight: `${heightPx}px` }}
                          className={`flex flex-col justify-center rounded-lg border px-3 py-2 shadow-pill transition-all duration-200 ease-out hover:brightness-125 ${LAYER_TONE_CLASSES[tone]}`}
                        >
                          <div className="flex items-center justify-between gap-2">
                            <span className="font-mono text-xs font-semibold text-zinc-50">
                              {lyr.material}
                            </span>
                            <span className="font-mono text-[11px] tabular-nums text-zinc-300">
                              {lyr.thickness_um} µm
                            </span>
                          </div>
                          <div className="mt-0.5 flex items-center justify-between gap-2">
                            <span className="truncate text-[10px] text-zinc-300">
                              {formatLayerRole(lyr.function)}
                            </span>
                            {isLast && (
                              <span className="shrink-0 rounded bg-sky-400 px-1.5 py-0.5 text-[9px] font-semibold uppercase text-zinc-950">
                                Food Contact
                              </span>
                            )}
                          </div>
                        </div>
                      );
                    })}
                  </div>
                  <div className="mt-3 grid grid-cols-3 gap-1.5 text-[11px]">
                    <div className="rounded-lg border border-white/[0.06] bg-zinc-900/70 px-2 py-1.5">
                      <span className="block text-[10px] text-zinc-500">Light</span>
                      <strong className="font-medium text-zinc-200">
                        {formatMechanicalRating(primary.light_barrier)}
                      </strong>
                    </div>
                    <div className="rounded-lg border border-white/[0.06] bg-zinc-900/70 px-2 py-1.5">
                      <span className="block text-[10px] text-zinc-500">Seal</span>
                      <strong className="font-medium text-zinc-200">
                        {formatMechanicalRating(primary.sealability)}
                      </strong>
                    </div>
                    <div className="rounded-lg border border-white/[0.06] bg-zinc-900/70 px-2 py-1.5">
                      <span className="block text-[10px] text-zinc-500">Puncture</span>
                      <strong className="font-mono font-medium tabular-nums text-zinc-200">
                        {primary.puncture_strength_n != null ? `${primary.puncture_strength_n} N` : "Fallback"}
                      </strong>
                    </div>
                  </div>
                </div>

                {/* Right: Barrier Performance & MAP Atmosphere */}
                <div className="space-y-4 xl:col-span-7">
                  <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                    {/* OTR */}
                    <div className="rounded-xl border border-white/[0.06] bg-zinc-950/65 p-4 transition-all duration-200 ease-out">
                      <div className="flex items-center justify-between gap-2">
                        <span className="flex items-center gap-1.5">
                          <span className={`${MICRO_LABEL} whitespace-nowrap`}>OTR Margin</span>
                          <InfoTooltip term="OTR" definition={GLOSSARY.OTR} align="left" />
                        </span>
                        <span className="font-mono text-[10px] font-semibold text-emerald-400">PASS</span>
                      </div>
                      <div className="mt-1 text-[11px] text-zinc-500">cc/m²·day·atm</div>
                      <div className="mt-2 flex items-baseline justify-between gap-2">
                        <span className="font-mono text-2xl font-semibold tabular-nums text-zinc-50">
                          {primary.achieved.otr_effective}
                        </span>
                        <span className="font-mono text-[11px] tabular-nums text-zinc-400">
                          Target:{" "}
                          {primary.targets.otr_min != null
                            ? `${primary.targets.otr_min}–${primary.targets.otr_max}`
                            : primary.targets.otr_max != null
                              ? `≤ ${primary.targets.otr_max}`
                              : "—"}
                        </span>
                      </div>
                      <span className="sr-only">Achieved: {primary.achieved.otr_effective}</span>
                      <MarginBar ratio={otrRatio} tone="teal" />
                      {humidActive && (
                        <div className="mt-2 rounded-md border border-sky-500/25 bg-sky-500/10 px-2 py-1 font-mono text-[10px] tabular-nums text-sky-300">
                          Humidity-aware wet OTR active · 23°C: {primary.achieved.otr_23c_humid}
                        </div>
                      )}
                    </div>

                    {/* WVTR */}
                    <div className="rounded-xl border border-white/[0.06] bg-zinc-950/65 p-4 transition-all duration-200 ease-out">
                      <div className="flex items-center justify-between gap-2">
                        <span className="flex items-center gap-1.5">
                          <span className={`${MICRO_LABEL} whitespace-nowrap`}>WVTR Margin</span>
                          <InfoTooltip term="WVTR" definition={GLOSSARY.WVTR} />
                        </span>
                        <span className="font-mono text-[10px] font-semibold text-emerald-400">PASS</span>
                      </div>
                      <div className="mt-1 text-[11px] text-zinc-500">g/m²·day</div>
                      <div className="mt-2 flex items-baseline justify-between gap-2">
                        <span className="font-mono text-2xl font-semibold tabular-nums text-zinc-50">
                          {primary.achieved.wvtr}
                        </span>
                        <span className="font-mono text-[11px] tabular-nums text-zinc-400">
                          Target: {primary.targets.wvtr_max != null ? `≤ ${primary.targets.wvtr_max}` : "—"}
                        </span>
                      </div>
                      <span className="sr-only">Achieved: {primary.achieved.wvtr}</span>
                      <MarginBar ratio={wvtrRatio} tone="sky" />
                    </div>
                  </div>

                  {/* MAP Atmosphere */}
                  <div
                    data-testid="map-gas-panel"
                    className="rounded-xl border border-white/[0.06] bg-zinc-950/65 p-4"
                  >
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <span className="flex items-center gap-1.5">
                        <span className={MICRO_LABEL}>MAP Atmosphere</span>
                        <InfoTooltip term="MAP" definition={GLOSSARY.MAP} align="left" />
                      </span>
                      <span className="flex items-center gap-1.5">
                        <span className="rounded-md border border-teal-500/30 bg-teal-500/10 px-2 py-0.5 text-xs font-semibold text-teal-300">
                          {formatAtmosphereMode(primary.map.mode)}
                        </span>
                        <span className="font-mono text-[10px] text-zinc-500">{primary.map.mode}</span>
                      </span>
                    </div>

                    {primary.map.o2_pct != null &&
                    primary.map.co2_pct != null &&
                    primary.map.n2_pct != null ? (
                      <div className="mt-3 space-y-2.5">
                        <div className="flex items-center justify-between text-[11px] text-zinc-400">
                          <span>
                            {primary.map.gas_label === "equilibrium_target"
                              ? "Equilibrium Headspace Target"
                              : "Initial Flush Gas Mix"}
                          </span>
                          <span className="font-mono tabular-nums text-zinc-300">100% sum</span>
                        </div>

                        <div
                          data-testid="map-stacked-bar"
                          className="flex h-7 w-full overflow-hidden rounded-lg border border-white/10 bg-zinc-900 text-[10px] font-semibold tabular-nums text-zinc-950"
                        >
                          {primary.map.o2_pct > 0 && (
                            <div
                              style={{ width: `${primary.map.o2_pct}%` }}
                              className="flex items-center justify-center bg-sky-400 transition-all duration-200 ease-out"
                              title={`O2: ${primary.map.o2_pct}%`}
                            >
                              {primary.map.o2_pct >= 12 ? `O₂ ${primary.map.o2_pct}%` : ""}
                            </div>
                          )}
                          {primary.map.co2_pct > 0 && (
                            <div
                              style={{ width: `${primary.map.co2_pct}%` }}
                              className="flex items-center justify-center bg-indigo-400 transition-all duration-200 ease-out"
                              title={`CO2: ${primary.map.co2_pct}%`}
                            >
                              {primary.map.co2_pct >= 12 ? `CO₂ ${primary.map.co2_pct}%` : ""}
                            </div>
                          )}
                          {primary.map.n2_pct > 0 && (
                            <div
                              style={{ width: `${primary.map.n2_pct}%` }}
                              className="flex items-center justify-center bg-teal-400 transition-all duration-200 ease-out"
                              title={`N2: ${primary.map.n2_pct}%`}
                            >
                              {primary.map.n2_pct >= 12 ? `N₂ ${primary.map.n2_pct}%` : ""}
                            </div>
                          )}
                        </div>

                        <div className="flex flex-wrap gap-x-4 gap-y-1 font-mono text-[11px] tabular-nums text-zinc-300">
                          <span className="flex items-center gap-1.5">
                            <span className="h-2 w-2 rounded-sm bg-sky-400" />
                            O₂ <strong className="font-semibold text-zinc-50">{primary.map.o2_pct}%</strong>
                          </span>
                          <span className="flex items-center gap-1.5">
                            <span className="h-2 w-2 rounded-sm bg-indigo-400" />
                            CO₂ <strong className="font-semibold text-zinc-50">{primary.map.co2_pct}%</strong>
                          </span>
                          <span className="flex items-center gap-1.5">
                            <span className="h-2 w-2 rounded-sm bg-teal-400" />
                            N₂ <strong className="font-semibold text-zinc-50">{primary.map.n2_pct}%</strong>
                          </span>
                        </div>

                        {primary.map.literature_source && (
                          <p
                            className="line-clamp-3 text-[11px] leading-snug text-zinc-400"
                            title={primary.map.literature_source}
                          >
                            <strong className="font-semibold text-zinc-300">Provenance:</strong>{" "}
                            {primary.map.literature_source}
                          </p>
                        )}
                      </div>
                    ) : (
                      <div className="mt-3 rounded-lg border border-white/[0.06] bg-zinc-900/70 p-3 text-[11px] text-zinc-400">
                        <p className="flex items-center gap-1.5 font-medium text-zinc-200">
                          <span className="h-2 w-2 rounded-full bg-zinc-500" />
                          {formatAtmosphereMode(primary.map.mode)} · No Gas Composition Issued
                        </p>
                        <p className="mt-1">
                          Mode <span className="font-medium text-zinc-300">{formatAtmosphereMode(primary.map.mode)}</span> (
                          <span className="font-medium text-zinc-300">{titleCaseToken(primary.evidence_level)}</span>) does not issue
                          synthetic gas percentages (§5.3).
                        </p>
                      </div>
                    )}
                  </div>
                </div>
              </div>

              {/* Footer Strip: Score Breakdown */}
              <div className="mt-4 border-t border-white/[0.07] pt-4">
                <div className="mb-2.5 flex items-center justify-between">
                  <span className={MICRO_LABEL}>Score Breakdown</span>
                  <span className="font-mono text-[11px] tabular-nums text-zinc-500">
                    evidence factor E = {primary.score.evidence_factor.toFixed(2)}
                  </span>
                </div>
                <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
                  {[
                    { label: "Protection (P)", val: primary.score.protection, color: "bg-teal-400" },
                    { label: "Cost Efficiency (C)", val: primary.score.cost, color: "bg-sky-400" },
                    {
                      label: "Sustainability (S)",
                      val: primary.score.sustainability,
                      color: "bg-emerald-400",
                    },
                  ].map((row) => (
                    <div key={row.label}>
                      <div className="flex justify-between text-[11px]">
                        <span className="text-zinc-300">{row.label}</span>
                        <span className="font-mono font-semibold tabular-nums text-zinc-50">
                          {(row.val * 100).toFixed(0)}%
                        </span>
                      </div>
                      <div className="mt-1.5 h-1.5 w-full overflow-hidden rounded-full bg-zinc-800 shadow-[inset_0_1px_2px_rgba(0,0,0,0.6)]">
                        <div
                          style={{ width: `${Math.min(100, Math.round(row.val * 100))}%` }}
                          className={`h-full rounded-full transition-all duration-200 ease-out ${row.color}`}
                        />
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            </section>
          )}
        </div>
      )}

      {activeTab === "evidence" && (
        <div key="panel-evidence" className="animate-fade-in-up space-y-5">
          {/* Grounded Explanation Card */}
          <section
            data-testid="explanation-panel"
            className="rounded-2xl border border-white/[0.08] bg-zinc-900/75 p-5 shadow-card backdrop-blur-md"
          >
            <div className="flex flex-wrap items-center justify-between gap-2 border-b border-white/[0.07] pb-3">
              <h3 className="flex items-center gap-2 font-display text-sm font-semibold tracking-tight text-zinc-50">
                <Sparkles className="h-4 w-4 text-teal-400" />
                Grounded Technical Rationale
              </h3>
              <span
                data-testid="explanation-mode-badge"
                className={`rounded-md border px-2.5 py-0.5 text-xs font-semibold transition-all duration-150 ease-out ${
                  isExplanationLoading
                    ? "animate-pulse border-teal-500/30 bg-teal-500/15 text-teal-300"
                    : expMeta.classes
                }`}
              >
                {isExplanationLoading ? "Generating Explanation…" : expMeta.label}
              </span>
            </div>

            {explanationError && (
              <div
                role="status"
                data-testid="explanation-error-notice"
                className="mt-3 flex items-start gap-2 rounded-xl border border-amber-500/30 bg-amber-950/40 p-3 text-xs text-amber-100"
              >
                <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-300" />
                <div>
                  <p className="font-semibold text-amber-100">Grounded Explanation Unavailable</p>
                  <p className="mt-0.5 leading-relaxed text-amber-200/90">
                    {explanationError} — deterministic recommendation, barrier margins, safety flags, and literature citations remain authoritative.
                  </p>
                </div>
              </div>
            )}

            {isExplanationLoading ? (
              <div
                data-testid="explanation-loading-skeleton"
                aria-busy="true"
                className="mt-4 min-h-[240px] space-y-3"
              >
                <div className="font-mono text-[11px] tabular-nums text-teal-300/80">
                  Generating grounded rationale…
                </div>
                <div className="rounded-xl border border-white/[0.06] bg-zinc-950/60 p-3.5">
                  <div className="h-3 w-24 animate-pulse rounded bg-zinc-800" />
                  <div className="mt-2.5 h-4 w-5/6 animate-pulse rounded bg-zinc-800" />
                  <div className="mt-2 h-4 w-3/5 animate-pulse rounded bg-zinc-800" />
                </div>
                <div className="grid gap-3 md:grid-cols-2">
                  <div className="rounded-xl border border-white/[0.06] bg-zinc-950/60 p-3.5">
                    <div className="h-3 w-28 animate-pulse rounded bg-zinc-800" />
                    <div className="mt-2.5 h-3.5 w-full animate-pulse rounded bg-zinc-800/70" />
                    <div className="mt-2 h-3.5 w-4/5 animate-pulse rounded bg-zinc-800/70" />
                  </div>
                  <div className="rounded-xl border border-white/[0.06] bg-zinc-950/60 p-3.5">
                    <div className="h-3 w-36 animate-pulse rounded bg-zinc-800" />
                    <div className="mt-2.5 h-3.5 w-full animate-pulse rounded bg-zinc-800/70" />
                    <div className="mt-2 h-3.5 w-3/4 animate-pulse rounded bg-zinc-800/70" />
                  </div>
                </div>
              </div>
            ) : result.explanation ? (
              <div className="mt-4 space-y-3 text-sm leading-relaxed text-zinc-300">
                <div className="rounded-xl border border-white/[0.06] bg-zinc-950/60 p-4">
                  <div className={MICRO_LABEL}>Summary</div>
                  <p className="mt-1.5 text-sm font-medium leading-relaxed text-zinc-50">
                    {result.explanation.summary}
                  </p>
                </div>

                <div className="grid gap-3 md:grid-cols-2">
                  <div className="rounded-xl border border-white/[0.06] bg-zinc-950/60 p-4">
                    <div className={MICRO_LABEL}>Barrier Rationale</div>
                    <p className="mt-1.5 text-sm leading-relaxed text-zinc-300">
                      {result.explanation.barrier_rationale}
                    </p>
                  </div>
                  <div className="rounded-xl border border-white/[0.06] bg-zinc-950/60 p-4">
                    <div className={MICRO_LABEL}>Atmosphere &amp; MAP Rationale</div>
                    <p className="mt-1.5 text-sm leading-relaxed text-zinc-300">
                      {result.explanation.map_rationale}
                    </p>
                  </div>
                </div>

                {result.explanation.safety_notes.length > 0 && (
                  <div className="rounded-xl border border-amber-500/25 bg-amber-500/10 p-4">
                    <div className="text-[11px] font-semibold uppercase tracking-wider text-amber-300">
                      Safety &amp; Regulatory Notes
                    </div>
                    <ul className="mt-1.5 list-disc space-y-1 pl-4 text-sm leading-relaxed text-amber-100/90">
                      {result.explanation.safety_notes.map((sn, i) => (
                        <li key={i}>{sn}</li>
                      ))}
                    </ul>
                  </div>
                )}

                {result.explanation.tradeoffs_vs_alternatives.length > 0 && (
                  <div className="rounded-xl border border-white/[0.06] bg-zinc-950/60 p-4">
                    <div className={MICRO_LABEL}>Trade-Offs vs. Alternatives</div>
                    <ul className="mt-1.5 list-disc space-y-1 pl-4 text-sm leading-relaxed text-zinc-300">
                      {result.explanation.tradeoffs_vs_alternatives.map((tr, i) => (
                        <li key={i}>{tr}</li>
                      ))}
                    </ul>
                  </div>
                )}
              </div>
            ) : (
              <p className="mt-3 text-sm leading-relaxed text-zinc-400">
                AI Grounded Explanation was disabled for this request (
                <code className="font-mono text-zinc-300">explain=false</code>). Deterministic engine scores and retrieved literature citations remain available below.
              </p>
            )}
          </section>

          {/* Literature & Regulatory Citations Panel */}
          <section className="rounded-2xl border border-white/[0.08] bg-zinc-900/75 p-5 shadow-card backdrop-blur-md">
            <button
              type="button"
              onClick={() => setCitationsOpen((o) => !o)}
              className="flex w-full items-center justify-between gap-2 text-left font-display text-sm font-semibold tracking-tight text-zinc-50 transition-all duration-150 ease-out hover:text-white"
            >
              <span className="flex flex-wrap items-center gap-2">
                <BookOpen className="h-4 w-4 text-teal-400" />
                <span>Literature &amp; Regulatory Citations ({result.citations.length})</span>
                <span className="rounded-md border border-teal-500/30 bg-teal-500/10 px-1.5 py-0.5 font-mono text-[10px] font-medium tabular-nums text-teal-300">
                  {result.citations.filter((c) => citedSet.has(c.chunk_id)).length} cited
                </span>
              </span>
              {citationsOpen ? (
                <ChevronDown className="h-4 w-4 text-zinc-500 transition-all duration-150 ease-out" />
              ) : (
                <ChevronRight className="h-4 w-4 text-zinc-500 transition-all duration-150 ease-out" />
              )}
            </button>

            {citationsOpen && (
              <div className="mt-3.5 space-y-2.5">
                {result.citations.length === 0 ? (
                  <p className="text-xs text-zinc-400">
                    No literature chunks returned (vector index unavailable or insufficient input data).
                  </p>
                ) : (
                  result.citations.map((cit: Citation) => {
                    const isReferenced = citedSet.has(cit.chunk_id);
                    const expanded = expandedChunks.has(cit.chunk_id);
                    return (
                      <div
                        key={cit.chunk_id}
                        data-testid={`citation-${cit.chunk_id}`}
                        className={`rounded-xl border p-3.5 text-xs transition-all duration-150 ease-out ${
                          isReferenced
                            ? "border-teal-500/35 border-l-2 border-l-teal-400 bg-teal-950/20 shadow-[0_0_20px_-12px_rgba(45,212,191,0.6)]"
                            : "border-white/[0.06] bg-zinc-950/55"
                        }`}
                      >
                        <div className="flex flex-wrap items-center justify-between gap-2">
                          <div className="flex flex-wrap items-center gap-1.5">
                            <FileText className="h-3.5 w-3.5 text-zinc-500" />
                            <span className="break-all font-mono text-xs font-semibold text-zinc-100">
                              {cit.source_file}
                            </span>
                            <span className="rounded-md border border-white/10 bg-zinc-900/80 px-1.5 py-0.5 font-mono text-[10px] tabular-nums text-zinc-300">
                              p. {cit.page_number}
                            </span>
                            <span className="rounded-md border border-white/[0.08] bg-zinc-900/60 px-1.5 py-0.5 text-[10px] font-medium text-zinc-300">
                              {formatCitationTopic(cit.topic)}
                            </span>
                            {isReferenced && (
                              <span className="rounded-md border border-teal-400/40 bg-teal-400 px-1.5 py-0.5 text-[10px] font-semibold text-zinc-950">
                                Cited · Referenced in Explanation
                              </span>
                            )}
                          </div>
                          <span className="font-mono text-[11px] tabular-nums text-zinc-400">
                            rel {(cit.relevance_score * 100).toFixed(0)}%
                          </span>
                        </div>
                        {cit.title && (
                          <div className="mt-1.5 text-[11px] font-medium text-zinc-300">{cit.title}</div>
                        )}
                        <p
                          className={`mt-1.5 text-[12px] leading-relaxed text-zinc-300 ${
                            expanded ? "" : "line-clamp-2"
                          }`}
                        >
                          {cit.excerpt}
                        </p>
                        <div className="mt-1.5 flex items-center justify-between gap-2">
                          <span className="truncate font-mono text-[10px] tabular-nums text-zinc-500">
                            {cit.chunk_id}
                          </span>
                          <button
                            type="button"
                            onClick={() => toggleChunk(cit.chunk_id)}
                            aria-expanded={expanded}
                            aria-label={`${expanded ? "Collapse" : "Expand"} excerpt ${cit.chunk_id}`}
                            className="no-print inline-flex items-center gap-1 rounded-md px-1.5 py-0.5 text-[10px] font-medium text-teal-400 transition-all duration-150 ease-out hover:bg-teal-500/10 hover:text-teal-300"
                          >
                            {expanded ? "Show less" : "Show more"}
                            <ChevronDown
                              className={`h-3 w-3 transition-transform duration-150 ease-out ${
                                expanded ? "rotate-180" : ""
                              }`}
                            />
                          </button>
                        </div>
                      </div>
                    );
                  })
                )}
              </div>
            )}
          </section>
        </div>
      )}

      {activeTab === "audit" && (
        <div key="panel-audit" className="animate-fade-in-up space-y-5">
          {/* Genuine-Contrast Alternative Candidates */}
          <section data-testid="alternatives-section" className="space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-2 px-1">
              <h3 className="font-display text-sm font-semibold tracking-tight text-zinc-50">
                Genuine-Contrast Alternatives{" "}
                <span className="font-mono tabular-nums text-zinc-400">({result.alternatives.length})</span>
              </h3>
              {result.alternatives_note && (
                <span className="flex items-center gap-1 text-[11px] text-zinc-400">
                  <Info className="h-3.5 w-3.5 text-zinc-500" />
                  {result.alternatives_note}
                </span>
              )}
            </div>

            {primary && result.alternatives.length > 0 ? (
              <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
                {result.alternatives.map((alt) => {
                  const scoreDelta = alt.score.total - primary.score.total;
                  const costDelta = alt.cost_tier - primary.cost_tier;
                  const sustDelta = alt.sustainability.score - primary.sustainability.score;
                  const fmt = (n: number, d = 0) => `${n > 0 ? "+" : n < 0 ? "−" : "±"}${Math.abs(n).toFixed(d)}`;
                  return (
                    <div
                      key={alt.code}
                      className="rounded-2xl border border-white/[0.08] bg-zinc-900/75 p-4 text-xs shadow-card backdrop-blur-md transition-all duration-150 ease-out hover:border-white/15 hover:shadow-card-hover"
                    >
                      <div className="flex items-start justify-between gap-2">
                        <div className="min-w-0">
                          <div className="flex flex-wrap items-center gap-1.5">
                            <span className="rounded-md border border-teal-500/30 bg-teal-500/10 px-1.5 py-0.5 text-[10px] font-semibold text-teal-300">
                              {contrastBadgeLabel(alt.contrast_reason)}
                            </span>
                            <span className="rounded-md border border-white/10 bg-zinc-800/80 px-1.5 py-0.5 text-[10px] font-medium text-zinc-300">
                              {formatFormatType(alt.format_type)}
                            </span>
                          </div>
                          <div className="mt-2 break-all font-mono text-sm font-semibold text-zinc-50">
                            {alt.code}
                          </div>
                          <div className="mt-0.5 text-[11px] text-zinc-400">{alt.name}</div>
                        </div>
                        <div className="shrink-0 text-right">
                          <div className="font-mono text-xl font-semibold tabular-nums text-zinc-50">
                            {alt.score.total.toFixed(1)}
                          </div>
                          <div className="text-[10px] uppercase tracking-wider text-zinc-500">score</div>
                        </div>
                      </div>

                      <div className="mt-3 grid grid-cols-3 gap-2">
                        <div className="rounded-lg border border-white/[0.06] bg-zinc-950/60 px-2.5 py-1.5">
                          <div className="text-[10px] uppercase tracking-wider text-zinc-500">OTR</div>
                          <div className="font-mono text-xs font-medium tabular-nums text-zinc-100">
                            {alt.achieved.otr_effective}
                          </div>
                        </div>
                        <div className="rounded-lg border border-white/[0.06] bg-zinc-950/60 px-2.5 py-1.5">
                          <div className="text-[10px] uppercase tracking-wider text-zinc-500">WVTR</div>
                          <div className="font-mono text-xs font-medium tabular-nums text-zinc-100">
                            {alt.achieved.wvtr}
                          </div>
                        </div>
                        <div className="rounded-lg border border-white/[0.06] bg-zinc-950/60 px-2.5 py-1.5">
                          <div className="text-[10px] uppercase tracking-wider text-zinc-500">Atmosphere</div>
                          <div className="truncate text-xs font-medium text-zinc-100">
                            {formatAtmosphereMode(alt.map.mode)}
                          </div>
                        </div>
                      </div>

                      <div className="mt-3 flex flex-wrap gap-1.5 font-mono text-[10px] tabular-nums text-zinc-300">
                        <span className="rounded-md border border-white/[0.08] bg-zinc-950/60 px-1.5 py-0.5">
                          Cost {alt.cost_tier}/5 ({fmt(costDelta)})
                        </span>
                        <span className="rounded-md border border-white/[0.08] bg-zinc-950/60 px-1.5 py-0.5">
                          Grade {alt.sustainability.grade} ({alt.sustainability.score}, {fmt(sustDelta)})
                        </span>
                      </div>

                      <p className="mt-3 border-t border-white/[0.07] pt-2.5 text-[11px] leading-relaxed text-zinc-400">
                        <span className="font-semibold text-zinc-300">vs. primary:</span>{" "}
                        <span className="font-mono tabular-nums">
                          score {fmt(scoreDelta, 1)} · cost tier {fmt(costDelta)} · sustainability {fmt(sustDelta)} pts
                        </span>
                      </p>
                    </div>
                  );
                })}
              </div>
            ) : (
              <div className="rounded-2xl border border-white/[0.08] bg-zinc-900/75 p-4 text-xs text-zinc-400 shadow-card">
                No contrasting feasible alternatives available beyond the primary pick.
              </div>
            )}
          </section>

          {renderRejectedAuditSection()}
        </div>
      )}
    </div>
  );
}
