"""Post-generation anti-hallucination verifier for `ExplanationOutput` (§7.4)."""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from app.engine.models import EngineResult
from app.llm.schemas import ExplanationOutput
from app.rag.models import Citation

_GAS_PCT_PATTERNS: dict[str, list[re.Pattern[str]]] = {
    "o2": [
        re.compile(r"(\d+(?:\.\d+)?)\s*%\s*(?:O2|O₂|oxygen)\b", re.I),
        re.compile(r"\b(?:O2|O₂|oxygen)\s*(?:of|:|=|\bat\b)?\s*(\d+(?:\.\d+)?)\s*%", re.I),
    ],
    "co2": [
        re.compile(r"(\d+(?:\.\d+)?)\s*%\s*(?:CO2|CO₂|carbon\s+dioxide)\b", re.I),
        re.compile(r"\b(?:CO2|CO₂|carbon\s+dioxide)\s*(?:of|:|=|\bat\b)?\s*(\d+(?:\.\d+)?)\s*%", re.I),
    ],
    "n2": [
        re.compile(r"(\d+(?:\.\d+)?)\s*%\s*(?:N2|N₂|nitrogen)\b", re.I),
        re.compile(r"\b(?:N2|N₂|nitrogen)\s*(?:of|:|=|\bat\b)?\s*(\d+(?:\.\d+)?)\s*%", re.I),
    ],
}

_NEGATION_WORDS = re.compile(
    r"\b(?:reject\w*|veto\w*|exclud\w*|avoid\w*|cannot|not\s+suit\w*|unsuitable|fail\w*|crush\w*|"
    r"eliminat\w*|disqualif\w*|insufficient)\b",
    re.I,
)


@dataclass(frozen=True)
class VerificationResult:
    ok: bool
    errors: list[str] = field(default_factory=list)


def _extract_gas_mentions(text: str, gas_key: str) -> list[tuple[float, str]]:
    """Return `(pct_value, surrounding_window)` for explicit `<pct>% <gas>` mentions."""
    found: list[tuple[float, str]] = []
    for pat in _GAS_PCT_PATTERNS[gas_key]:
        for m in pat.finditer(text):
            val = float(m.group(1))
            lo = max(0, m.start() - 35)
            hi = min(len(text), m.end() + 35)
            found.append((val, text[lo:hi]))
    return found


def verify_explanation(
    explanation: ExplanationOutput,
    result: EngineResult,
    citations: list[Citation],
) -> VerificationResult:
    """Verify `explanation` against locked `EngineResult` and retrieved `citations` (§7.4)."""
    errors: list[str] = []

    if not explanation.summary.strip():
        errors.append("summary is empty")
    if not explanation.barrier_rationale.strip():
        errors.append("barrier_rationale is empty")
    if not explanation.map_rationale.strip():
        errors.append("map_rationale is empty")

    # 1. Verify every cited_chunk_id exists in the supplied retrieved citations
    valid_ids = {c.chunk_id for c in citations}
    bad_ids = [cid for cid in explanation.cited_chunk_ids if cid not in valid_ids]
    if bad_ids:
        errors.append(f"Fabricated or unknown cited_chunk_ids: {bad_ids}")

    rec = result.recommendation
    surviving_codes = {c.code for c in result.ranked_candidates}
    if rec is not None:
        surviving_codes.add(rec.code)
    rejected_only_codes = {r.code for r in result.rejected if r.code not in surviving_codes}

    def _code_matches(text: str, code: str) -> list[re.Match[str]]:
        pat = re.compile(rf"(?<![A-Za-z0-9/_-]){re.escape(code)}(?![A-Za-z0-9/_-])")
        return list(pat.finditer(text))

    # 2. Verify primary structure consistency (never contradict locked recommendation)
    if rec is not None:
        core_text = f"{explanation.summary} {explanation.barrier_rationale}"
        if not _code_matches(core_text, rec.code):
            errors.append(
                f"Primary structure {rec.code!r} is missing from summary/barrier_rationale"
            )
        # Check that summary does not present a rejected-only structure without rejection context
        for rcode in sorted(rejected_only_codes):
            for m in _code_matches(explanation.summary, rcode):
                window = explanation.summary[max(0, m.start() - 50) : min(len(explanation.summary), m.end() + 50)]
                if not _NEGATION_WORDS.search(window):
                    errors.append(
                        f"Summary mentions rejected structure {rcode!r} without rejection context"
                    )
                    break
    else:
        # status == 'no_feasible_solution' / 'insufficient_data': must not claim a structure passed
        for rcode in sorted(rejected_only_codes):
            if _code_matches(explanation.summary, rcode) and not _NEGATION_WORDS.search(explanation.summary):
                errors.append(
                    f"No feasible solution exists, but summary claims {rcode!r} without rejection context"
                )

    # 3. Verify MAP mode & gas percentages do not contradict locked MAP tuple
    if rec is not None:
        map_text = f"{explanation.summary} {explanation.map_rationale}"
        expected = {
            "o2": rec.map.o2_pct,
            "co2": rec.map.co2_pct,
            "n2": rec.map.n2_pct,
        }
        for gkey, exp_val in expected.items():
            for mentioned_val, window in _extract_gas_mentions(map_text, gkey):
                # Allow natural atmospheric composition reference only if explicitly labelled "air"
                is_air_ref = bool(re.search(r"\b(?:normal\s+air|ambient\s+air|air\s+contains)\b", window, re.I)) and (
                    (gkey == "n2" and 77.5 <= mentioned_val <= 79.0)
                    or (gkey == "o2" and 20.5 <= mentioned_val <= 21.5)
                )
                if is_air_ref:
                    continue
                if exp_val is None:
                    errors.append(
                        f"Fabricated {gkey.upper()} percentage ({mentioned_val:g}%) when resolved MAP has no gas mix"
                    )
                elif abs(mentioned_val - exp_val) > 0.5:
                    errors.append(
                        f"Contradicted {gkey.upper()} percentage: stated {mentioned_val:g}% vs locked {exp_val:g}%"
                    )

        # If crush_sensitive vetoed vacuum, forbid endorsing vacuum positively
        if result.effective_profile.sensitivities.crush_sensitive and rec.map.mode != "vacuum":
            for m in re.finditer(r"\bvacuum\b", map_text, re.I):
                win = map_text[max(0, m.start() - 45) : min(len(map_text), m.end() + 45)]
                if not _NEGATION_WORDS.search(win):
                    errors.append("Endorsed 'vacuum' on a crush_sensitive product without veto context")
                    break

    # 4. Active safety flags must be surfaced in safety_notes
    if result.safety_flags and not any(s.strip() for s in explanation.safety_notes):
        errors.append("Active safety_flags exist on EngineResult, but safety_notes is empty")

    return VerificationResult(ok=len(errors) == 0, errors=errors)
