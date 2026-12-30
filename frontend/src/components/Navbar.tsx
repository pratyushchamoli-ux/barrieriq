import type { HealthResponse } from "../types/api";

export type ActiveTab = "recommender" | "catalog";

interface NavbarProps {
  activeTab: ActiveTab;
  onTabChange: (tab: ActiveTab) => void;
  health: HealthResponse | null;
  healthError: boolean;
}

type SignalTone = "healthy" | "degraded" | "unavailable" | "loading";

function resolveTone(status: string | undefined, error: boolean): SignalTone {
  if (error || status === "unavailable") return "unavailable";
  if (!status) return "loading";
  if (status === "not_configured" || status === "degraded") return "degraded";
  return "healthy";
}

function dotToneClass(tone: SignalTone): string {
  switch (tone) {
    case "healthy":
      return "bg-emerald-400 shadow-[0_0_8px_rgba(52,211,153,0.65)]";
    case "degraded":
      return "bg-amber-400 shadow-[0_0_8px_rgba(251,191,36,0.55)]";
    case "unavailable":
      return "bg-rose-400 shadow-[0_0_8px_rgba(251,113,133,0.6)]";
    case "loading":
      return "bg-zinc-500 animate-pulse";
  }
}

function pillBorderClass(tone: SignalTone): string {
  switch (tone) {
    case "healthy":
      return "border-white/[0.08] bg-zinc-900/80 text-zinc-200";
    case "degraded":
      return "border-amber-500/25 bg-amber-500/10 text-amber-200";
    case "unavailable":
      return "border-rose-500/25 bg-rose-500/10 text-rose-200";
    case "loading":
      return "border-white/[0.08] bg-zinc-900/60 text-zinc-400";
  }
}

function BarrierLogoMark() {
  return (
    <div
      className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl border border-white/10 bg-zinc-900 text-zinc-50 shadow-pill"
      aria-hidden="true"
    >
      <svg
        viewBox="0 0 24 24"
        fill="none"
        className="h-5 w-5"
        xmlns="http://www.w3.org/2000/svg"
      >
        {/* Outer structural polymer layer */}
        <path
          d="M4 7.25L12 3.5L20 7.25L12 11L4 7.25Z"
          stroke="#F4F4F5"
          strokeWidth="1.6"
          strokeLinejoin="round"
        />
        {/* Active high-barrier core stratum (luminous teal-400) */}
        <path
          d="M4 12L12 15.75L20 12"
          stroke="#2DD4BF"
          strokeWidth="1.9"
          strokeLinecap="round"
          strokeLinejoin="round"
        />
        {/* Inner food-contact sealant layer */}
        <path
          d="M4 16.75L12 20.5L20 16.75"
          stroke="#A1A1AA"
          strokeWidth="1.6"
          strokeLinecap="round"
          strokeLinejoin="round"
        />
      </svg>
    </div>
  );
}

export function Navbar({ activeTab, onTabChange, health, healthError }: NavbarProps) {
  const overallTone = resolveTone(health?.status, healthError);
  const overallLabel = healthError
    ? "API Offline"
    : health
      ? health.status === "ok"
        ? "System Ready"
        : "Degraded"
      : "Checking…";

  const subSystems = [
    {
      key: "DB",
      status: health?.database.status,
      detail: health?.database.detail ?? "Neon PostgreSQL",
    },
    {
      key: "RAG",
      status: health?.vector_store.status,
      detail: health?.vector_store.detail ?? "ChromaDB Vector Index",
    },
    {
      key: "LLM",
      status: health?.llm.status,
      detail: health?.llm.detail ?? "Gemini Explainer & Parser",
    },
  ] as const;

  return (
    <header className="no-print sticky top-0 z-30 border-b border-white/[0.07] bg-zinc-950/80 shadow-nav backdrop-blur-xl">
      <div className="mx-auto flex min-h-16 max-w-[1440px] flex-wrap items-center justify-between gap-x-4 gap-y-2.5 px-4 py-2.5 sm:px-6 lg:h-16 lg:flex-nowrap lg:px-8 lg:py-0">
        {/* Left Zone: Geometric Barrier Mark + Wordmark + Version Pill */}
        <div className="flex min-w-0 items-center gap-3">
          <BarrierLogoMark />
          <div className="min-w-0">
            <div className="flex items-center gap-2">
              <span className="font-display text-lg font-semibold tracking-tight text-zinc-50">
                BarrierIQ
              </span>
              <span className="whitespace-nowrap rounded-md border border-white/[0.08] bg-zinc-900/80 px-2 py-0.5 font-mono text-[11px] font-medium tabular-nums text-zinc-400">
                {health?.versions?.engine
                  ? `v${health.versions.engine} / ${health.versions.ruleset}`
                  : "v1.0 / console"}
              </span>
            </div>
            <p className="hidden truncate text-[11px] text-zinc-400 xl:block">
              Deterministic Barrier, MAP &amp; Food-Safety Engineering Console
            </p>
          </div>
        </div>

        {/* Center Zone: Segmented Pill Tab Switcher */}
        <nav
          className="order-3 flex w-full items-center justify-center gap-1 rounded-xl border border-white/[0.07] bg-zinc-900/90 p-1 sm:w-auto lg:order-2"
          aria-label="Primary sections"
        >
          <button
            type="button"
            onClick={() => onTabChange("recommender")}
            className={`flex-1 whitespace-nowrap rounded-lg px-3.5 py-1.5 text-xs font-medium transition-all duration-200 ease-out focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-teal-400/40 sm:flex-initial sm:text-sm ${
              activeTab === "recommender"
                ? "border border-white/10 bg-zinc-800 text-zinc-50 shadow-pill"
                : "border border-transparent text-zinc-400 hover:bg-white/[0.03] hover:text-zinc-200"
            }`}
          >
            Packaging Recommender
          </button>
          <button
            type="button"
            onClick={() => onTabChange("catalog")}
            className={`flex-1 whitespace-nowrap rounded-lg px-3.5 py-1.5 text-xs font-medium transition-all duration-200 ease-out focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-teal-400/40 sm:flex-initial sm:text-sm ${
              activeTab === "catalog"
                ? "border border-white/10 bg-zinc-800 text-zinc-50 shadow-pill"
                : "border border-transparent text-zinc-400 hover:bg-white/[0.03] hover:text-zinc-200"
            }`}
          >
            Material &amp; Commodity Catalog
          </button>
        </nav>

        {/* Right Zone: Compact Inline Health Cluster */}
        <div
          className="order-2 flex flex-wrap items-center justify-end gap-1.5 lg:order-3"
          data-testid="health-indicator"
        >
          <span
            className={`inline-flex items-center gap-1.5 whitespace-nowrap rounded-lg border px-2.5 py-1 text-xs font-medium transition-all duration-200 ease-out ${pillBorderClass(overallTone)}`}
          >
            <span className={`h-2 w-2 rounded-full ${dotToneClass(overallTone)}`} />
            <span>{overallLabel}</span>
          </span>

          <div className="hidden items-center gap-1.5 sm:flex">
            {subSystems.map((item) => {
              const tone = resolveTone(item.status, healthError);
              const label = healthError ? "err" : (item.status ?? "…");
              return (
                <span
                  key={item.key}
                  title={`${item.detail}: ${label}`}
                  className="inline-flex items-center gap-1.5 whitespace-nowrap rounded-lg border border-white/[0.08] bg-zinc-900/80 px-2 py-1 font-mono text-[11px] tabular-nums text-zinc-300 transition-all duration-200 ease-out hover:border-white/15 hover:bg-zinc-800/80"
                >
                  <span className={`h-1.5 w-1.5 rounded-full ${dotToneClass(tone)}`} />
                  <span className="font-medium text-zinc-400">{item.key}</span>
                  <span className="font-semibold text-zinc-100">{label}</span>
                </span>
              );
            })}
          </div>
        </div>
      </div>
    </header>
  );
}
