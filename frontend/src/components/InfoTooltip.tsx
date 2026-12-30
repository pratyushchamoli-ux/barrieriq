import { useId, useState } from "react";

export const GLOSSARY = {
  OTR: "Oxygen Transmission Rate (cc/m²·day·atm) — how much oxygen passes through the film; lower is a tighter barrier.",
  WVTR: "Water Vapor Transmission Rate (g/m²·day) — how much moisture passes through the film; lower keeps dry foods crisp.",
  AW: "Water Activity (0.00–1.00) — available unbound moisture governing microbial growth and crispness loss.",
  MAP: "Modified Atmosphere Packaging — replaces air with a controlled O₂ / CO₂ / N₂ gas mix to extend shelf life.",
  PH_UNVERIFIED:
    "Exact pH was not provided; the engine conservatively applies low-acid botulism safeguards (pH > 4.6).",
  COMPOSITE_SCORE:
    "Weighted 0–100 ranking combining barrier protection, cost tier, and sustainability priority weights.",
} as const;

interface InfoTooltipProps {
  term: string;
  definition: string;
  align?: "left" | "center" | "right";
}

export function InfoTooltip({ term, definition, align = "center" }: InfoTooltipProps) {
  const [open, setOpen] = useState(false);
  const tooltipId = useId();

  const alignClass =
    align === "left"
      ? "left-0"
      : align === "right"
        ? "right-0"
        : "left-1/2 -translate-x-1/2";

  return (
    <span
      className="no-print relative inline-flex items-center"
      onMouseEnter={() => setOpen(true)}
      onMouseLeave={() => setOpen(false)}
    >
      <button
        type="button"
        aria-label={`What is ${term}?`}
        aria-expanded={open}
        aria-describedby={open ? tooltipId : undefined}
        onFocus={() => setOpen(true)}
        onBlur={() => setOpen(false)}
        onClick={(e) => {
          e.preventDefault();
          e.stopPropagation();
          setOpen((v) => !v);
        }}
        onKeyDown={(e) => {
          if (e.key === "Escape") {
            e.stopPropagation();
            setOpen(false);
          }
        }}
        className="inline-flex h-4 w-4 shrink-0 items-center justify-center rounded-full border border-white/15 bg-zinc-900/90 font-mono text-[10px] font-semibold leading-none text-zinc-400 transition-colors duration-150 ease-out hover:border-teal-400/50 hover:text-teal-300 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-teal-400/40"
      >
        ?
      </button>

      {open && (
        <span
          id={tooltipId}
          role="tooltip"
          className={`pointer-events-none absolute bottom-full z-50 mb-2 w-64 rounded-xl border border-white/15 bg-zinc-950 p-2.5 text-left font-sans text-xs font-normal normal-case tracking-normal text-zinc-200 shadow-card ${alignClass}`}
        >
          <strong className="mb-0.5 block font-semibold text-teal-300">{term}</strong>
          <span className="block leading-relaxed text-zinc-300">{definition}</span>
        </span>
      )}
    </span>
  );
}
