"""Compatibility lookup, atmosphere/MAP resolution, and shelf-life status (§5.3)."""
from __future__ import annotations

from dataclasses import dataclass

from app.engine.filters import FilterSurvivor
from app.engine.models import (
    AtmosphereMode, CompatibilityRecord, EffectiveProfile, EvidenceLevel,
    MapConfiguration, ShelfLifeResult, ShelfLifeStatus,
)

_RATING_RANK = {"optimal": 3, "acceptable": 2, "conditional": 1}
_MODE_PREFERENCE: dict[AtmosphereMode, int] = {
    "aseptic": 5,
    "map_gas_flush": 4,
    "emap_breathable": 4,
    "vacuum": 3,
    "ambient_air": 2,
}


@dataclass
class ResolvedCandidate:
    survivor: FilterSurvivor
    evidence_level: EvidenceLevel
    map_config: MapConfiguration
    shelf_life: ShelfLifeResult
    known_failure_modes: list[str]
    conditional_warning: str | None = None
    shelf_life_warning: str | None = None


def _compute_shelf_life_status(
    target_days: int | None,
    documented_days: int | None,
    cold_chain_broken: bool,
) -> ShelfLifeStatus:
    if cold_chain_broken:
        return "unverified"
    if documented_days is None:
        return "unverified"
    if target_days is not None and target_days > documented_days:
        return "below_target"
    return "supported"


def _pick_inferred_mode(profile: EffectiveProfile, valid_modes: list[AtmosphereMode]) -> AtmosphereMode:
    """Choose a valid mode when no positive compatibility row applies (§5.3: no gas mix issued)."""
    respires = (
        (profile.respiration_rate is not None and profile.respiration_rate > 0)
        or (profile.req_otr_min is not None and profile.req_otr_min > 0)
    )
    if respires and "emap_breathable" in valid_modes:
        return "emap_breathable"
    if profile.physical_state == "liquid" and profile.storage_type == "ambient" and "aseptic" in valid_modes:
        return "aseptic"
    if "ambient_air" in valid_modes:
        return "ambient_air"
    if "vacuum" in valid_modes:
        return "vacuum"
    return valid_modes[0]


def resolve_atmosphere_and_compatibility(
    profile: EffectiveProfile,
    survivors: list[FilterSurvivor],
    compatibility: tuple[CompatibilityRecord, ...],
    cold_chain_broken: bool,
) -> tuple[list[ResolvedCandidate], list[str]]:
    """Attach compatibility rating, validated MAP gas mix (when matched), and shelf-life status."""
    warnings: list[str] = []
    positive_applicable = (
        not profile.is_custom
        and profile.commodity_slug is not None
        and not profile.physical_state_overridden
    )
    if profile.physical_state_overridden:
        warnings.append(
            f"physical_state overridden to '{profile.physical_state}': preset positive pairings "
            "dropped (candidates evaluated as 'inferred'); unsuitable vetoes remain active"
        )

    compat_by_pack: dict[str, list[CompatibilityRecord]] = {}
    if positive_applicable:
        for row in compatibility:
            if (
                row.food_slug == profile.commodity_slug
                and row.storage_type == profile.storage_type
                and row.suitability_rating != "unsuitable"
            ):
                compat_by_pack.setdefault(row.packaging_code, []).append(row)

    resolved: list[ResolvedCandidate] = []
    for surv in survivors:
        s = surv.structure
        valid_set = set(surv.valid_modes)
        matching = [r for r in compat_by_pack.get(s.code, []) if r.atmosphere_mode in valid_set]

        if matching:
            def _row_sort_key(r: CompatibilityRecord) -> tuple[int, int, int, int]:
                st = _compute_shelf_life_status(
                    profile.target_shelf_life_days, r.expected_shelf_life_days, cold_chain_broken,
                )
                st_rank = 2 if st == "supported" else (1 if st == "unverified" else 0)  # below_target = 0
                return (
                    st_rank,
                    _RATING_RANK[r.suitability_rating],
                    r.expected_shelf_life_days or 0,
                    _MODE_PREFERENCE[r.atmosphere_mode],
                )

            best = max(matching, key=_row_sort_key)
            ev: EvidenceLevel = best.suitability_rating  # type: ignore[assignment]
            mode = best.atmosphere_mode

            if mode == "vacuum" or best.o2_pct is None:
                map_cfg = MapConfiguration(
                    mode=mode,
                    gas_label="none",
                    o2_pct=None,
                    co2_pct=None,
                    n2_pct=None,
                    literature_source=best.literature_source,
                )
            else:
                glabel = "equilibrium_target" if mode == "emap_breathable" else "flush_gas"
                map_cfg = MapConfiguration(
                    mode=mode,
                    gas_label=glabel,
                    o2_pct=best.o2_pct,
                    co2_pct=best.co2_pct,
                    n2_pct=best.n2_pct,
                    literature_source=best.literature_source,
                )

            sl_status = _compute_shelf_life_status(
                profile.target_shelf_life_days, best.expected_shelf_life_days, cold_chain_broken,
            )
            cond_warn = None
            if ev == "conditional":
                cond_detail = "; ".join(best.known_failure_modes) or "conditional suitability"
                cond_warn = f"Conditional pairing {s.code} ({mode}): {cond_detail}"
                if cond_warn not in warnings:
                    warnings.append(cond_warn)

            sl_warn = None
            if sl_status == "below_target":
                sl_warn = (
                    f"Documented shelf life ({best.expected_shelf_life_days} days) is below requested "
                    f"{profile.target_shelf_life_days} days; accelerated shelf-life validation required"
                )
                if sl_warn not in warnings:
                    warnings.append(sl_warn)

            resolved.append(ResolvedCandidate(
                survivor=surv,
                shelf_life_warning=sl_warn,
                evidence_level=ev,
                map_config=map_cfg,
                shelf_life=ShelfLifeResult(
                    documented_days=best.expected_shelf_life_days,
                    target_days=profile.target_shelf_life_days,
                    status=sl_status,
                ),
                known_failure_modes=list(best.known_failure_modes),
                conditional_warning=cond_warn,
            ))
        else:
            # Inferred candidate: no gas mix may be issued (§5.3)
            mode = _pick_inferred_mode(profile, surv.valid_modes)
            sl_status = _compute_shelf_life_status(profile.target_shelf_life_days, None, cold_chain_broken)
            resolved.append(ResolvedCandidate(
                survivor=surv,
                evidence_level="inferred",
                map_config=MapConfiguration(mode=mode, gas_label="none"),
                shelf_life=ShelfLifeResult(
                    documented_days=None,
                    target_days=profile.target_shelf_life_days,
                    status=sl_status,
                ),
                known_failure_modes=[],
            ))

    return resolved, warnings
