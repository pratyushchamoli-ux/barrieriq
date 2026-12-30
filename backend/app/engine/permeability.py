"""Humidity- & temperature-aware OTR selection (architecture.md §5.2)."""
from __future__ import annotations

from typing import Any

from app.engine.models import StructureRecord


def compute_rh_eff(
    storage_rh_pct: float,
    transit_rh_pct: float | None,
    water_activity: float | None,
) -> float:
    """RH_eff = max(storage_RH, transit_RH if given, 100 * a_w)."""
    candidates = [storage_rh_pct]
    if transit_rh_pct is not None:
        candidates.append(transit_rh_pct)
    if water_activity is not None:
        candidates.append(100.0 * water_activity)
    return max(candidates)


def humidity_adjusted_otr_23c(
    structure: StructureRecord,
    rh_eff: float,
    perm_cfg: dict[str, Any],
) -> float:
    """Effective OTR at 23 °C after wet/dry selection or log-linear RH interpolation (§5.2).

    Does NOT apply Q10 heat inflation above 23 °C, so breathable minimum checks (`req_otr_min`)
    never receive artificial heat credit.
    """
    rh_dry = float(perm_cfg["otr_dry_rh_pct"])
    rh_wet = float(perm_cfg["otr_wet_rh_pct"])
    floor = float(perm_cfg["min_log_floor"])

    otr = float(structure.otr_dry)
    if structure.humidity_sensitive and structure.otr_wet is not None:
        if rh_eff >= rh_wet:
            otr = float(structure.otr_wet)
        elif rh_eff > rh_dry:
            f = (rh_eff - rh_dry) / (rh_wet - rh_dry)
            dry = max(float(structure.otr_dry), floor)
            wet = max(float(structure.otr_wet), floor)
            otr = dry * ((wet / dry) ** f)
    return otr


def effective_otr(
    structure: StructureRecord,
    rh_eff: float,
    temp_c: float,
    perm_cfg: dict[str, Any],
) -> float:
    """Conservative upper-bound effective OTR (§5.2): penalizes heat above 23 °C, no cold credit."""
    ref_temp_c = float(perm_cfg["ref_temp_c"])
    q10 = float(perm_cfg["q10"])
    otr_23 = humidity_adjusted_otr_23c(structure, rh_eff, perm_cfg)
    return otr_23 * (q10 ** (max(temp_c - ref_temp_c, 0.0) / 10.0))
