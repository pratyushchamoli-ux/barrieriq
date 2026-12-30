"""Deterministic weighted scoring, tie-breaking, and genuine-contrast alternatives (§5.4, §5.5)."""
from __future__ import annotations

import math
from typing import Any

from app.engine.map_resolver import ResolvedCandidate
from app.engine.models import (
    CandidateEvaluation, EffectiveProfile, EvidenceLevel, PriorityWeights,
    ScoreBreakdown, ShelfLifeResult, StructureRecord, SustainabilityGrade,
    SustainabilitySummary,
)
from app.engine.safety import evaluate_candidate_safety_flags

_EVIDENCE_TIE_ORDER: dict[EvidenceLevel, int] = {
    "optimal": 4,
    "acceptable": 3,
    "conditional": 2,
    "inferred": 1,
}


def _clamp(val: float, lo: float = 0.0, hi: float = 1.0) -> float:
    return max(lo, min(hi, val))


def sustainability_grade(score: int, grades_cfg: dict[str, int]) -> SustainabilityGrade:
    if score >= int(grades_cfg["A"]):
        return "A"
    if score >= int(grades_cfg["B"]):
        return "B"
    if score >= int(grades_cfg["C"]):
        return "C"
    if score >= int(grades_cfg["D"]):
        return "D"
    return "E"


def compute_barrier_margin(
    profile: EffectiveProfile,
    otr_actual_for_window: float,
    otr_effective: float,
    wvtr_actual: float,
) -> float:
    """§5.4: clamp(log10(limit / actual), 0, 1) averaged over OTR and WVTR.

    For breathable packs (`req_otr_min` and `req_otr_max` both set), use closeness to the middle
    of the OTR window (`1 - |actual - mid| / half_width`).
    """
    margins: list[float] = []

    if profile.req_otr_min is not None and profile.req_otr_max is not None:
        mid = (profile.req_otr_min + profile.req_otr_max) / 2.0
        half = (profile.req_otr_max - profile.req_otr_min) / 2.0
        if half <= 0:
            otr_m = 1.0 if abs(otr_actual_for_window - mid) < 1e-9 else 0.0
        else:
            otr_m = _clamp(1.0 - abs(otr_actual_for_window - mid) / half)
        margins.append(otr_m)
    elif profile.req_otr_max is not None:
        if otr_effective <= 0:
            margins.append(1.0)
        else:
            margins.append(_clamp(math.log10(profile.req_otr_max / otr_effective)))

    if profile.req_wvtr_max is not None:
        if wvtr_actual <= 0:
            margins.append(1.0)
        else:
            margins.append(_clamp(math.log10(profile.req_wvtr_max / wvtr_actual)))

    if not margins:
        return 0.5
    return sum(margins) / len(margins)


def compute_shelf_life_margin(shelf_life: ShelfLifeResult, sl_cfg: dict[str, Any]) -> float:
    if shelf_life.status == "below_target":
        assert shelf_life.documented_days is not None and shelf_life.target_days is not None
        base = float(sl_cfg["exact_match_base"])
        floor = float(sl_cfg["below_target_floor"])
        ratio = shelf_life.documented_days / max(shelf_life.target_days, 1)
        return _clamp(floor + (base - floor) * ratio, floor, base)
    if shelf_life.documented_days is None or shelf_life.status == "unverified":
        return float(sl_cfg["unverified"])
    if shelf_life.target_days is None:
        return float(sl_cfg["no_target_documented"])
    base = float(sl_cfg["exact_match_base"])
    extra = (shelf_life.documented_days - shelf_life.target_days) / max(shelf_life.target_days, 1)
    return _clamp(base + (1.0 - base) * extra, 0.0, 1.0)


def compute_mechanical_subscore(structure: StructureRecord, mech_cfg: dict[str, Any]) -> float:
    if structure.puncture_strength_n is not None:
        full_n = float(mech_cfg["full_credit_puncture_strength_n"])
        return _clamp(structure.puncture_strength_n / full_n)

    fb_scores = mech_cfg["fallback_scores"]
    fb_cfg = mech_cfg["null_puncture_fallback"]
    if structure.format_type in fb_cfg["rigid_formats"]:
        return float(fb_scores["rigid"])
    tough_mats = set(fb_cfg["tough_layer_materials"])
    if (
        structure.total_thickness_um >= float(fb_cfg["min_flexible_thickness_um"])
        or (
            len(structure.layers) >= int(fb_cfg["min_layers_with_tough_material"])
            and any(l.material in tough_mats for l in structure.layers)
        )
    ):
        return float(fb_scores["tough_flexible"])
    return float(fb_scores["thin_flexible"])


def compute_weighted_score(
    *,
    protection: float,
    cost_tier: int,
    sustainability_score: int,
    evidence_level: EvidenceLevel,
    weights: tuple[float, float, float],
    evidence_factors: dict[str, float],
    barrier_margin: float = 0.0,
    compatibility_subscore: float = 0.0,
    shelf_life_margin: float = 0.0,
    mechanical_subscore: float = 0.0,
) -> ScoreBreakdown:
    """Exact §5.4 formula: score = 100 * (w_p*P + w_c*C + w_s*S) * E."""
    w_p, w_c, w_s = weights
    c_term = (5.0 - float(cost_tier)) / 4.0
    s_term = float(sustainability_score) / 100.0
    e_factor = float(evidence_factors[evidence_level])
    total = 100.0 * (w_p * protection + w_c * c_term + w_s * s_term) * e_factor
    return ScoreBreakdown(
        total=round(total, 4),
        protection=round(protection, 4),
        cost=round(c_term, 4),
        sustainability=round(s_term, 4),
        evidence_factor=e_factor,
        barrier_margin=round(barrier_margin, 4),
        compatibility_subscore=round(compatibility_subscore, 4),
        shelf_life_margin=round(shelf_life_margin, 4),
        mechanical_subscore=round(mechanical_subscore, 4),
        weights=(round(w_p, 6), round(w_c, 6), round(w_s, 6)),
    )


def score_and_rank_candidates(
    profile: EffectiveProfile,
    resolved: list[ResolvedCandidate],
    priorities: PriorityWeights,
    rules: dict[str, Any],
) -> list[CandidateEvaluation]:
    sc_cfg = rules["scoring"]
    p_weights = sc_cfg["protection_weights"]
    comp_scores = sc_cfg["compatibility_subscores"]
    sl_cfg = sc_cfg["shelf_life_subscores"]
    ev_factors = sc_cfg["evidence_factors"]
    grades_cfg = sc_cfg["sustainability_grades"]
    mech_cfg = rules["mechanical"]

    norm_weights = priorities.normalized()
    evaluated: list[CandidateEvaluation] = []

    for rc in resolved:
        s = rc.survivor.structure
        b_margin = compute_barrier_margin(
            profile,
            otr_actual_for_window=rc.survivor.otr_23c_humid,
            otr_effective=rc.survivor.otr_effective,
            wvtr_actual=s.wvtr,
        )
        c_sub = float(comp_scores[rc.evidence_level])
        sl_margin = compute_shelf_life_margin(rc.shelf_life, sl_cfg)
        m_sub = compute_mechanical_subscore(s, mech_cfg)

        p_score = _clamp(
            float(p_weights["barrier_margin"]) * b_margin
            + float(p_weights["compatibility"]) * c_sub
            + float(p_weights["shelf_life_margin"]) * sl_margin
            + float(p_weights["mechanical"]) * m_sub
        )
        breakdown = compute_weighted_score(
            protection=p_score,
            cost_tier=s.cost_tier,
            sustainability_score=s.sustainability_score,
            evidence_level=rc.evidence_level,
            weights=norm_weights,
            evidence_factors=ev_factors,
            barrier_margin=b_margin,
            compatibility_subscore=c_sub,
            shelf_life_margin=sl_margin,
            mechanical_subscore=m_sub,
        )
        s_flags = evaluate_candidate_safety_flags(profile, rc.map_config, rc.shelf_life, rules)

        notes = list(rc.survivor.audit_notes)
        if rc.conditional_warning:
            notes.append(rc.conditional_warning)
        if rc.shelf_life_warning:
            notes.append(rc.shelf_life_warning)

        evaluated.append(CandidateEvaluation(
            code=s.code,
            name=s.name,
            format_type=s.format_type,
            layers=list(s.layers),
            total_thickness_um=s.total_thickness_um,
            targets={
                "otr_min": profile.req_otr_min,
                "otr_max": profile.req_otr_max,
                "wvtr_max": profile.req_wvtr_max,
            },
            achieved={
                "otr_effective": round(rc.survivor.otr_effective, 4),
                "otr_23c_humid": round(rc.survivor.otr_23c_humid, 4),
                "wvtr": s.wvtr,
            },
            sealability=s.sealability,
            light_barrier=s.light_barrier,
            puncture_strength_n=s.puncture_strength_n,
            map=rc.map_config,
            shelf_life=rc.shelf_life,
            cost_tier=s.cost_tier,
            sustainability=SustainabilitySummary(
                score=s.sustainability_score,
                grade=sustainability_grade(s.sustainability_score, grades_cfg),
                recyclability_note=s.recyclability_note,
            ),
            evidence_level=rc.evidence_level,
            score=breakdown,
            safety_flags=s_flags,
            known_failure_modes=rc.known_failure_modes,
            audit_notes=notes,
        ))

    # §5.4 Tie-breaking: score descending, then evidence level descending, cost_tier ascending, code ascending
    evaluated.sort(key=_candidate_rank_key)
    return evaluated


def _candidate_rank_key(c: CandidateEvaluation) -> tuple[float, int, int, str]:
    return (
        -round(c.score.total, 6),
        -_EVIDENCE_TIE_ORDER[c.evidence_level],
        c.cost_tier,
        c.code,
    )


def select_primary_and_alternatives(
    ranked: list[CandidateEvaluation],
) -> tuple[CandidateEvaluation | None, list[CandidateEvaluation], str | None]:
    """Select primary pick and genuine contrasts (§5.3, §5.5). `below_target` stays eligible."""
    eligible = list(ranked)
    if not eligible:
        if ranked:
            return (
                None,
                [],
                "No eligible structure remained",
            )
        return None, [], None

    primary = eligible[0]
    pool = eligible[1:]
    if not pool:
        return primary, [], "Only 1 structure passed all hard constraints and shelf-life checks"

    alternatives: list[CandidateEvaluation] = []
    chosen_codes: set[str] = {primary.code}
    missing_reasons: list[str] = []

    # 1. Lowest cost (strictly cheaper than primary)
    cheaper = [c for c in pool if c.code not in chosen_codes and c.cost_tier < primary.cost_tier]
    if cheaper:
        best_cost = min(cheaper, key=lambda c: (c.cost_tier, *_candidate_rank_key(c)))
        alternatives.append(best_cost.model_copy(update={"contrast_reason": "lowest_cost"}))
        chosen_codes.add(best_cost.code)
    else:
        missing_reasons.append("no lower cost_tier than primary")

    # 2. Most sustainable (strictly higher sustainability_score than primary)
    greener = [
        c for c in pool
        if c.code not in chosen_codes and c.sustainability.score > primary.sustainability.score
    ]
    if greener:
        best_sus = max(greener, key=lambda c: (c.sustainability.score, -c.cost_tier, -round(c.score.total, 6)))
        alternatives.append(best_sus.model_copy(update={"contrast_reason": "most_sustainable"}))
        chosen_codes.add(best_sus.code)
    else:
        missing_reasons.append("no higher sustainability_score than primary")

    # 3. Maximum protection (strictly higher P than primary)
    stronger = [
        c for c in pool
        if c.code not in chosen_codes and c.score.protection > primary.score.protection + 1e-6
    ]
    if stronger:
        best_prot = max(stronger, key=lambda c: (round(c.score.protection, 6), -c.cost_tier))
        alternatives.append(best_prot.model_copy(update={"contrast_reason": "maximum_protection"}))
        chosen_codes.add(best_prot.code)
    else:
        missing_reasons.append("no higher protection score than primary")

    note = None
    if len(alternatives) < 2 and missing_reasons:
        note = "Fewer than two genuine contrast alternatives: " + "; ".join(missing_reasons)

    return primary, alternatives, note
