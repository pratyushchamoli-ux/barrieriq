"""Food-safety flag evaluation (§5.3 + conservative NULL pH handling)."""
from __future__ import annotations

from typing import Any

from app.engine.models import EffectiveProfile, MapConfiguration, SafetyFlag, ShelfLifeResult


def _resolve_low_acid_status(
    profile: EffectiveProfile,
    sf_cfg: dict[str, Any],
) -> tuple[bool, bool]:
    """Return (is_potentially_low_acid, ph_unverified).

    Conservative NULL pH rule: when a_w > conservative_null_ph_aw_threshold (0.85) and both
    ph_min and ph_max are NULL, treat the food conservatively as low-acid (pH > 4.6) and mark
    `ph_unverified = True` so safety flags fire with an explicit unverified-pH notice.
    """
    ph_thresh = float(sf_cfg["low_acid_ph_threshold"])
    null_ph_aw = float(sf_cfg["conservative_null_ph_aw_threshold"])

    ph_effective = profile.ph_max if profile.ph_max is not None else profile.ph_min
    if ph_effective is not None:
        return (ph_effective > ph_thresh, False)

    if profile.water_activity is not None and profile.water_activity > null_ph_aw:
        return (True, True)
    return (False, False)


def is_cold_chain_broken(profile: EffectiveProfile, sf_cfg: dict[str, Any]) -> bool:
    cc_cfg = sf_cfg["cold_chain_break"]
    return (
        profile.storage_type in cc_cfg["refrigerated_storage_types"]
        and profile.transport_refrigerated is False
    )


def evaluate_candidate_safety_flags(
    profile: EffectiveProfile,
    map_cfg: MapConfiguration,
    shelf_life: ShelfLifeResult,
    rules: dict[str, Any],
) -> list[SafetyFlag]:
    """Evaluate ANAEROBIC_PATHOGEN_RISK, LOW_ACID_AMBIENT, and COLD_CHAIN_BREAK (§5.3)."""
    sf_cfg = rules["safety_flags"]
    flags: list[SafetyFlag] = []

    low_acid, ph_unverified = _resolve_low_acid_status(profile, sf_cfg)
    ph_note = (
        " [pH unverified (NULL); treated conservatively as low-acid pH > 4.6]"
        if ph_unverified
        else f" [pH_max={profile.ph_max if profile.ph_max is not None else profile.ph_min:g} > 4.6]"
        if low_acid
        else ""
    )

    # 1. ANAEROBIC_PATHOGEN_RISK (psychrotrophic Clostridium botulinum)
    an_cfg = sf_cfg["anaerobic_pathogen"]
    low_o2_cut = float(an_cfg["low_o2_threshold_pct"])
    is_anoxic_or_low_o2 = (
        map_cfg.mode == "vacuum"
        or (
            map_cfg.mode in ("map_gas_flush", "emap_breathable")
            and (map_cfg.o2_pct is None or map_cfg.o2_pct < low_o2_cut)
        )
    )
    eff_days = (
        shelf_life.target_days
        if shelf_life.target_days is not None
        else shelf_life.documented_days
    )
    if (
        profile.storage_type in an_cfg["storage_types"]
        and is_anoxic_or_low_o2
        and low_acid
        and profile.water_activity is not None
        and profile.water_activity > float(an_cfg["min_aw"])
        and eff_days is not None
        and eff_days > int(an_cfg["max_safe_shelf_life_days"])
    ):
        flags.append(SafetyFlag(
            flag="ANAEROBIC_PATHOGEN_RISK",
            message=(
                f"Chilled {map_cfg.mode} (O2={map_cfg.o2_pct if map_cfg.o2_pct is not None else 0:g}%) "
                f"with a_w={profile.water_activity:g} (>{an_cfg['min_aw']:g}) and shelf life "
                f"{eff_days}d (>{an_cfg['max_safe_shelf_life_days']}d){ph_note}: psychrotrophic "
                "C. botulinum risk — requires strict <=3°C temperature control or additional hurdles"
            ),
            ph_unverified=ph_unverified,
        ))

    # 2. LOW_ACID_AMBIENT
    la_cfg = sf_cfg["low_acid_ambient"]
    if (
        profile.storage_type in la_cfg["storage_types"]
        and low_acid
        and profile.water_activity is not None
        and profile.water_activity > float(la_cfg["min_aw"])
    ):
        flags.append(SafetyFlag(
            flag="LOW_ACID_AMBIENT",
            message=(
                f"Ambient storage with a_w={profile.water_activity:g} (>{la_cfg['min_aw']:g})"
                f"{ph_note}: requires a validated thermal (retort/UHT), aseptic, or formulation/hurdle process"
            ),
            ph_unverified=ph_unverified,
        ))

    # 3. COLD_CHAIN_BREAK
    if is_cold_chain_broken(profile, sf_cfg):
        flags.append(SafetyFlag(
            flag="COLD_CHAIN_BREAK",
            message=(
                f"Storage is '{profile.storage_type}' but transport.refrigerated=false: "
                "cold-chain break risk; shelf life marked 'unverified'"
            ),
            ph_unverified=False,
        ))

    return flags
