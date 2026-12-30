"""Hard-constraint filtering pipeline R01 through R11 (architecture.md §5.1, §5.2, §5.3).

Gates execute in the exact §5.1 order:
R01_VETO -> R10_FORMAT -> R02_TEMP -> R03_REGULATORY -> R04_FOOD_CONTACT ->
R05_OTR -> R06_WVTR -> R07_LIGHT -> R08_MECHANICAL -> R09_RESPIRATION -> R11_CRUSH.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from app.engine.models import (
    AtmosphereMode, CompatibilityRecord, EffectiveProfile, RejectionRecord, StructureRecord,
)
from app.engine.permeability import effective_otr, humidity_adjusted_otr_23c


@dataclass
class FilterSurvivor:
    structure: StructureRecord
    valid_modes: list[AtmosphereMode]
    otr_effective: float
    otr_23c_humid: float
    used_mechanical_fallback: bool = False
    audit_notes: list[str] = field(default_factory=list)


def _food_respires(profile: EffectiveProfile, resp_cfg: dict[str, Any]) -> bool:
    min_rate = float(resp_cfg["min_respiration_rate_ml_co2_kg_h"])
    if profile.respiration_rate is not None and profile.respiration_rate >= min_rate:
        return True
    if profile.req_otr_min is not None and profile.req_otr_min > 0:
        return True
    return False


def _passes_null_puncture_fallback(structure: StructureRecord, fb_cfg: dict[str, Any]) -> bool:
    if not fb_cfg.get("enabled", False):
        return False
    if structure.format_type in fb_cfg["rigid_formats"]:
        return True
    if structure.total_thickness_um >= float(fb_cfg["min_flexible_thickness_um"]):
        return True
    tough_mats = set(fb_cfg["tough_layer_materials"])
    min_layers = int(fb_cfg["min_layers_with_tough_material"])
    if len(structure.layers) >= min_layers and any(l.material in tough_mats for l in structure.layers):
        return True
    return False


def run_filter_pipeline(
    profile: EffectiveProfile,
    structures: tuple[StructureRecord, ...],
    compatibility: tuple[CompatibilityRecord, ...],
    rules: dict[str, Any],
) -> tuple[list[FilterSurvivor], list[RejectionRecord], list[str]]:
    """Run all hard gates and return (survivors, rejections, warnings)."""
    survivors: list[FilterSurvivor] = []
    rejections: list[RejectionRecord] = []
    warnings_set: list[str] = []

    def add_warning(msg: str) -> None:
        if msg not in warnings_set:
            warnings_set.append(msg)

    perm_cfg = rules["permeability"]
    fc_cfg = rules["food_contact"]
    mech_cfg = rules["mechanical"]
    resp_cfg = rules["respiration"]

    respires = _food_respires(profile, resp_cfg)
    is_fatty = (
        profile.fat_pct is not None
        and profile.fat_pct >= float(fc_cfg["fatty_fat_pct_threshold"])
    )
    is_acidic = (
        profile.ph_min is not None
        and profile.ph_min < float(fc_cfg["acidic_ph_threshold"])
    )

    # Index compatibility rows for (food_slug, storage_type)
    compat_by_pack: dict[str, list[CompatibilityRecord]] = {}
    if profile.commodity_slug is not None and not profile.is_custom:
        for row in compatibility:
            if row.food_slug == profile.commodity_slug and row.storage_type == profile.storage_type:
                compat_by_pack.setdefault(row.packaging_code, []).append(row)

    for s in structures:
        modes: list[AtmosphereMode] = list(s.atmosphere_modes)
        audit_notes: list[str] = []
        pack_rows = compat_by_pack.get(s.code, [])

        # --- R01_VETO: explicit `unsuitable` compatibility rows (§5.1, §5.3) ----------------
        unsuitable_rows = [r for r in pack_rows if r.suitability_rating == "unsuitable"]
        positive_rows = [r for r in pack_rows if r.suitability_rating != "unsuitable"]
        if unsuitable_rows:
            # Check whether all unsuitable rows are mode-narrowed crush/vacuum vetoes while
            # non-vetoed modes remain available (§5.3: narrowed by R11_CRUSH or sibling positive mode)
            narrowed_modes: set[AtmosphereMode] = set()
            structure_wide_veto: CompatibilityRecord | None = None
            for u in unsuitable_rows:
                is_vacuum_crush_veto = (
                    u.atmosphere_mode == "vacuum"
                    and profile.sensitivities.crush_sensitive
                    and any("crush" in fm.lower() for fm in u.known_failure_modes)
                )
                has_positive_sibling = (
                    not profile.physical_state_overridden
                    and any(p.atmosphere_mode != u.atmosphere_mode for p in positive_rows)
                )
                if is_vacuum_crush_veto or has_positive_sibling:
                    narrowed_modes.add(u.atmosphere_mode)
                else:
                    structure_wide_veto = u
                    break

            if structure_wide_veto is not None:
                reasons = ", ".join(structure_wide_veto.known_failure_modes) or "explicit unsuitable pairing"
                rejections.append(RejectionRecord(
                    code=s.code,
                    rule_id="R01_VETO",
                    message=f"Explicit unsuitable veto for {profile.commodity_slug} ({profile.storage_type}): {reasons}",
                    measured="unsuitable",
                    limit="suitable",
                ))
                continue

            for m_veto in list(modes):
                if m_veto in narrowed_modes:
                    # Defer vacuum crush vetoes to R11_CRUSH so rejected trace records R11_CRUSH (§8.3)
                    if m_veto == "vacuum" and profile.sensitivities.crush_sensitive:
                        continue
                    modes.remove(m_veto)
                    u_row = next(u for u in unsuitable_rows if u.atmosphere_mode == m_veto)
                    reasons = ", ".join(u_row.known_failure_modes) or "mode vetoed"
                    rejections.append(RejectionRecord(
                        code=s.code,
                        mode=m_veto,
                        rule_id="R01_VETO",
                        message=f"Mode '{m_veto}' vetoed as unsuitable: {reasons}",
                        measured="unsuitable",
                        limit="suitable",
                    ))
            if not modes:
                rejections.append(RejectionRecord(
                    code=s.code,
                    rule_id="R01_VETO",
                    message="No valid atmosphere mode remains after R01_VETO",
                ))
                continue

        # --- R10_FORMAT: physical_state in compatible_states --------------------------------
        if profile.physical_state not in s.compatible_states:
            rejections.append(RejectionRecord(
                code=s.code,
                rule_id="R10_FORMAT",
                message=(
                    f"Format '{s.format_type}' compatible_states {list(s.compatible_states)} "
                    f"does not accept '{profile.physical_state}'"
                ),
                measured=profile.physical_state,
                limit=",".join(s.compatible_states),
            ))
            continue

        # --- R02_TEMP: storage & transit extremes within temp_min_c..temp_max_c --------------
        if profile.min_expected_temp_c < s.temp_min_c or profile.max_expected_temp_c > s.temp_max_c:
            rejections.append(RejectionRecord(
                code=s.code,
                rule_id="R02_TEMP",
                message=(
                    f"Expected temperature window [{profile.min_expected_temp_c:g}, "
                    f"{profile.max_expected_temp_c:g}] °C exceeds structure range "
                    f"[{s.temp_min_c:g}, {s.temp_max_c:g}] °C"
                ),
                measured=f"{profile.min_expected_temp_c:g}..{profile.max_expected_temp_c:g}",
                limit=f"{s.temp_min_c:g}..{s.temp_max_c:g}",
            ))
            continue

        # --- R03_REGULATORY: required jurisdiction in compliance ----------------------------
        if profile.jurisdiction is not None and profile.jurisdiction not in s.compliance:
            rejections.append(RejectionRecord(
                code=s.code,
                rule_id="R03_REGULATORY",
                message=f"Required jurisdiction '{profile.jurisdiction}' absent from compliance {list(s.compliance)}",
                measured=",".join(s.compliance) or "none",
                limit=profile.jurisdiction,
            ))
            continue

        # --- R04_FOOD_CONTACT: fatty or acidic food requires fat_acid_safe=true -------------
        if (is_fatty or is_acidic) and not s.fat_acid_safe:
            triggers = []
            if is_fatty:
                triggers.append(f"fat_pct={profile.fat_pct:g}%")
            if is_acidic:
                triggers.append(f"ph_min={profile.ph_min:g}")
            rejections.append(RejectionRecord(
                code=s.code,
                rule_id="R04_FOOD_CONTACT",
                message=f"Food is fatty/acidic ({', '.join(triggers)}) and structure fat_acid_safe=false",
                measured="fat_acid_safe=false",
                limit="fat_acid_safe=true",
            ))
            continue

        # --- R05_OTR: upper (conservative effective_otr) & lower (23 °C breathable floor) ---
        otr_23 = humidity_adjusted_otr_23c(s, profile.rh_eff_pct, perm_cfg)
        otr_eff = effective_otr(s, profile.rh_eff_pct, profile.max_expected_temp_c, perm_cfg)
        if s.humidity_sensitive and s.otr_wet is not None and profile.rh_eff_pct > float(perm_cfg["otr_dry_rh_pct"]):
            audit_notes.append(
                f"Humidity-sensitive OTR adjusted at RH_eff={profile.rh_eff_pct:.1f}% "
                f"(otr_dry={s.otr_dry:g}, otr_wet={s.otr_wet:g} -> otr_23c={otr_23:.3g})"
            )

        if profile.req_otr_max is not None and otr_eff > profile.req_otr_max:
            rejections.append(RejectionRecord(
                code=s.code,
                rule_id="R05_OTR",
                message=f"Effective OTR {otr_eff:.3g} exceeds req_otr_max {profile.req_otr_max:g} cm³/(m²·day·atm)",
                measured=round(otr_eff, 4),
                limit=profile.req_otr_max,
            ))
            continue

        if profile.req_otr_min is not None:
            # §5.2: Do NOT reuse heat-inflated effective_otr for breathable minimum check
            if otr_23 < profile.req_otr_min:
                rejections.append(RejectionRecord(
                    code=s.code,
                    rule_id="R05_OTR",
                    message=f"OTR {otr_23:.3g} is below breathable floor req_otr_min {profile.req_otr_min:g} cm³/(m²·day·atm)",
                    measured=round(otr_23, 4),
                    limit=profile.req_otr_min,
                ))
                continue
            if profile.min_expected_temp_c < float(perm_cfg["ref_temp_c"]):
                b_warn = (
                    "breathability_unverified: req_otr_min checked against 23°C datasheet OTR; "
                    f"verify permeation at {profile.min_expected_temp_c:g}°C storage"
                )
                add_warning(b_warn)
                audit_notes.append(b_warn)

        # --- R06_WVTR: wvtr <= req_wvtr_max -------------------------------------------------
        if profile.req_wvtr_max is not None and s.wvtr > profile.req_wvtr_max:
            rejections.append(RejectionRecord(
                code=s.code,
                rule_id="R06_WVTR",
                message=f"WVTR {s.wvtr:g} exceeds req_wvtr_max {profile.req_wvtr_max:g} g/(m²·day)",
                measured=s.wvtr,
                limit=profile.req_wvtr_max,
            ))
            continue

        # --- R07_LIGHT: high light sensitivity requires partial/full light barrier ----------
        if profile.sensitivities.light == "high" and s.light_barrier == "none":
            rejections.append(RejectionRecord(
                code=s.code,
                rule_id="R07_LIGHT",
                message="Food light sensitivity is 'high' and structure light_barrier='none'",
                measured="none",
                limit="partial|full",
            ))
            continue

        # --- R08_MECHANICAL: sealability + high-stress puncture or structural fallback ------
        seal_order = mech_cfg["sealability_order"]
        min_seal = mech_cfg["min_sealability"]
        if seal_order[s.sealability] < seal_order[min_seal]:
            rejections.append(RejectionRecord(
                code=s.code,
                rule_id="R08_MECHANICAL",
                message=f"Sealability '{s.sealability}' is below minimum '{min_seal}'",
                measured=s.sealability,
                limit=min_seal,
            ))
            continue

        used_mech_fallback = False
        if profile.handling_stress == "high":
            min_punc = float(mech_cfg["min_puncture_strength_n_high_stress"])
            if s.puncture_strength_n is not None:
                if s.puncture_strength_n < min_punc:
                    rejections.append(RejectionRecord(
                        code=s.code,
                        rule_id="R08_MECHANICAL",
                        message=f"Puncture strength {s.puncture_strength_n:g} N below high-stress minimum {min_punc:g} N",
                        measured=s.puncture_strength_n,
                        limit=min_punc,
                    ))
                    continue
            else:
                fb_cfg = mech_cfg["null_puncture_fallback"]
                if _passes_null_puncture_fallback(s, fb_cfg):
                    used_mech_fallback = True
                    fb_msg = str(fb_cfg["warning_message"])
                    add_warning(fb_msg)
                    audit_notes.append(fb_msg)
                else:
                    rejections.append(RejectionRecord(
                        code=s.code,
                        rule_id="R08_MECHANICAL",
                        message=(
                            "High handling stress: puncture_strength_n unavailable and structure did not meet "
                            f"structural fallback (rigid format, >= {fb_cfg['min_flexible_thickness_um']:g} µm, "
                            "or tough PA/PET/Al laminate)"
                        ),
                        measured=f"{s.total_thickness_um:g} µm ({s.format_type})",
                        limit=f">={fb_cfg['min_flexible_thickness_um']:g} µm or tough laminate/rigid",
                    ))
                    continue

        # --- R09_RESPIRATION: respiring produce rejects high barrier & vacuum/aseptic modes -
        if respires:
            hb_cutoff = float(resp_cfg["high_barrier_otr_cutoff"])
            if otr_23 < hb_cutoff:
                rejections.append(RejectionRecord(
                    code=s.code,
                    rule_id="R09_RESPIRATION",
                    message=(
                        f"Respiring food requires breathable packaging; OTR {otr_23:.3g} is below "
                        f"high-barrier cutoff {hb_cutoff:g} cm³/(m²·day·atm)"
                    ),
                    measured=round(otr_23, 4),
                    limit=hb_cutoff,
                ))
                continue
            for fmode in resp_cfg["forbidden_modes"]:
                if fmode in modes:
                    modes.remove(fmode)
                    rejections.append(RejectionRecord(
                        code=s.code,
                        mode=fmode,
                        rule_id="R09_RESPIRATION",
                        message=f"Mode '{fmode}' vetoed for respiring produce (anaerobic spoilage risk)",
                        measured=fmode,
                        limit="breathable_atmosphere",
                    ))
            if not modes:
                rejections.append(RejectionRecord(
                    code=s.code,
                    rule_id="R09_RESPIRATION",
                    message="No breathable atmosphere mode remains for respiring food",
                ))
                continue

        # --- R11_CRUSH: mode-level removal of `vacuum` when crush_sensitive=true ------------
        if profile.sensitivities.crush_sensitive:
            # Check for conflicting positive compatibility rows on vacuum (§5.3 curation warning)
            if any(r.atmosphere_mode == "vacuum" and r.suitability_rating != "unsuitable" for r in positive_rows):
                add_warning(
                    f"Curation conflict on {s.code}: compatibility row rates 'vacuum' as suitable "
                    "for crush_sensitive food; overridden by R11_CRUSH"
                )
            if "vacuum" in modes:
                modes.remove("vacuum")
                rejections.append(RejectionRecord(
                    code=s.code,
                    mode="vacuum",
                    rule_id="R11_CRUSH",
                    message="Vacuum would crush crush-sensitive product",
                    measured="vacuum",
                    limit="non_vacuum",
                ))
            if not modes:
                rejections.append(RejectionRecord(
                    code=s.code,
                    rule_id="R11_CRUSH",
                    message="Rejected structure: 'vacuum' was the only mode and product is crush_sensitive",
                    measured="vacuum_only",
                    limit="non_vacuum",
                ))
                continue

        survivors.append(FilterSurvivor(
            structure=s,
            valid_modes=modes,
            otr_effective=otr_eff,
            otr_23c_humid=otr_23,
            used_mechanical_fallback=used_mech_fallback,
            audit_notes=audit_notes,
        ))

    return survivors, rejections, warnings_set
