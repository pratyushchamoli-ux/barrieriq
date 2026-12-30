import { Activity, Database, Layers, Sparkles } from "lucide-react";
import type { HealthResponse } from "../types/api";

export type ActiveTab = "recommender" | "catalog";

interface NavbarProps {
  activeTab: ActiveTab;
  onTabChange: (tab: ActiveTab) => void;
  health: HealthResponse | null;
  healthError: boolean;
}

function dotClass(status: string | undefined, error: boolean): string {
  if (error || !status || status === "unavailable") return "bg-red-500";
  if (status === "not_configured" || status === "degraded") return "bg-amber-500";
  return "bg-emerald-500";
}

export function Navbar({ activeTab, onTabChange, health, healthError }: NavbarProps) {
  const overallLabel = healthError
    ? "API Offline"
    : health
      ? health.status === "ok"
        ? "System Ready"
        : "Degraded"
      : "Checking…";

  return (
    <header className="sticky top-0 z-30 border-b border-slate-200 bg-white/95 backdrop-blur">
      <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-4 px-4 py-3 sm:px-6">
        <div className="flex items-center gap-3">
          <div className="flex h-9 w-9 items-center justify-center rounded-lg border border-teal-700/20 bg-teal-700 text-white shadow-sm">
            <Layers className="h-5 w-5" aria-hidden="true" />
          </div>
          <div>
            <div className="flex items-center gap-2">
              <span className="text-lg font-bold tracking-tight text-slate-900">BarrierIQ</span>
              <span className="rounded border border-slate-200 bg-slate-100 px-1.5 py-0.5 font-mono text-[11px] font-medium text-slate-600">
                {health?.versions?.engine ? `v${health.versions.engine} · ${health.versions.ruleset}` : "Engineering Workbench"}
              </span>
            </div>
            <p className="text-xs text-slate-500">
              Deterministic Barrier, MAP &amp; Food-Safety Recommendation System
            </p>
          </div>
        </div>

        <nav className="flex items-center gap-1 rounded-lg border border-slate-200 bg-slate-100 p-1" aria-label="Primary sections">
          <button
            type="button"
            onClick={() => onTabChange("recommender")}
            className={`rounded-md px-3.5 py-1.5 text-sm font-medium transition ${
              activeTab === "recommender"
                ? "bg-white text-slate-900 shadow-sm"
                : "text-slate-600 hover:text-slate-900"
            }`}
          >
            Packaging Recommender
          </button>
          <button
            type="button"
            onClick={() => onTabChange("catalog")}
            className={`rounded-md px-3.5 py-1.5 text-sm font-medium transition ${
              activeTab === "catalog"
                ? "bg-white text-slate-900 shadow-sm"
                : "text-slate-600 hover:text-slate-900"
            }`}
          >
            Material &amp; Commodity Catalog
          </button>
        </nav>

        <div
          className="flex items-center gap-3 rounded-lg border border-slate-200 bg-slate-50 px-3 py-1.5 text-xs"
          data-testid="health-indicator"
        >
          <span className="flex items-center gap-1.5 font-medium text-slate-800">
            <span className={`h-2 w-2 rounded-full ${dotClass(health?.status, healthError)}`} />
            {overallLabel}
          </span>
          {health && !healthError && (
            <div className="hidden items-center gap-2.5 border-l border-slate-200 pl-3 text-[11px] text-slate-600 md:flex">
              <span className="flex items-center gap-1" title={health.database.detail ?? "PostgreSQL"}>
                <Database className="h-3 w-3 text-slate-400" />
                DB: <strong className="font-mono">{health.database.status}</strong>
              </span>
              <span className="flex items-center gap-1" title={health.vector_store.detail ?? "ChromaDB"}>
                <Activity className="h-3 w-3 text-slate-400" />
                RAG: <strong className="font-mono">{health.vector_store.status}</strong>
              </span>
              <span className="flex items-center gap-1" title={health.llm.detail ?? "LLM"}>
                <Sparkles className="h-3 w-3 text-slate-400" />
                LLM: <strong className="font-mono">{health.llm.status}</strong>
              </span>
            </div>
          )}
        </div>
      </div>
    </header>
  );
}
