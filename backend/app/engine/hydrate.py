"""Preset hydration, sparse user overrides, and custom-food requirement derivation (§3, §5.6)."""
from __future__ import annotations

from typing import Any, Literal

from app.engine.models import (
    Catalog, CommodityRecord, EffectiveProfile, EngineRequest, SensitivitiesModel,
)
from app.engine.permeability import compute_rh_eff


class UnknownCommodityError(KeyError):
    """Raised when `commodity_slug` does not exist in the catalogue."""


Origin = Literal["preset", "override", "custom", "default", "derived"]


def _find_commodity(catalog: Catalog, slug: str) -> CommodityRecord:
    for item in catalog.commodities:
        if item.slug == slug:
            return item
    raise UnknownCommodityError(f"Unknown commodity_slug: {slug!r}")


def hydrate_profile(
    request: EngineRequest,
    catalog: Catalog,
    rules: dict[str, Any],
) -> EffectiveProfile:
    defaults = rules["defaults"]
    origins: dict[str, Origin] = {}

    if request.commodity_slug is not None:
        preset = _find_commodity(catalog, request.commodity_slug)
        ov = request.overrides
        is_custom = False

        def pick(field: str, ov_val: Any, preset_val: Any) -> Any:
            if ov_val is not None:
                origins[field] = "override"
                return ov_val
            origins[field] = "preset"
            return preset_val

        physical_state = pick("physical_state", ov.physical_state, preset.physical_state)
        physical_state_overridden = (
            ov.physical_state is not None and ov.physical_state != preset.physical_state
        )
        moisture_pct = pick("moisture_pct", ov.moisture_pct, preset.moisture_pct)
        water_activity = pick("water_activity", ov.water_activity, preset.water_activity)
        fat_pct = pick("fat_pct", ov.fat_pct, preset.fat_pct)
        ph_min = pick("ph_min", ov.ph_min, preset.ph_min)
        ph_max = pick("ph_max", ov.ph_max, preset.ph_max)
        respiration_rate = pick("respiration_rate", ov.respiration_rate, preset.respiration_rate)

        ox = pick("oxygen_sensitivity", ov.oxygen_sensitivity, preset.sensitivities.oxygen)
        mo = pick("moisture_sensitivity", ov.moisture_sensitivity, preset.sensitivities.moisture)
        li = pick("light_sensitivity", ov.light_sensitivity, preset.sensitivities.light)
        cr = pick("crush_sensitive", ov.crush_sensitive, preset.sensitivities.crush_sensitive)
        sensitivities = SensitivitiesModel(oxygen=ox, moisture=mo, light=li, crush_sensitive=cr)

        req_otr_min = pick("req_otr_min", ov.req_otr_min, preset.req_otr_min)
        req_otr_max = pick("req_otr_max", ov.req_otr_max, preset.req_otr_max)
        req_wvtr_max = pick("req_wvtr_max", ov.req_wvtr_max, preset.req_wvtr_max)

        storage_type = request.storage.type or preset.default_storage.type
        origins["storage_type"] = "override" if request.storage.type is not None else "preset"

        if request.storage.temp_c is not None:
            storage_temp_c = request.storage.temp_c
            origins["storage_temp_c"] = "override"
        elif (preset.default_storage.temp_c is not None
              and storage_type == preset.default_storage.type):
            storage_temp_c = preset.default_storage.temp_c
            origins["storage_temp_c"] = "preset"
        else:
            storage_temp_c = float(defaults["storage_temp_c"][storage_type])
            origins["storage_temp_c"] = "default"

        if request.storage.rh_pct is not None:
            storage_rh_pct = request.storage.rh_pct
            origins["storage_rh_pct"] = "override"
        elif (preset.default_storage.rh_pct is not None
              and storage_type == preset.default_storage.type):
            storage_rh_pct = preset.default_storage.rh_pct
            origins["storage_rh_pct"] = "preset"
        else:
            storage_rh_pct = float(defaults["storage_rh_pct"][storage_type])
            origins["storage_rh_pct"] = "default"

        if request.storage.shelf_life_days is not None:
            target_days = request.storage.shelf_life_days
            origins["target_shelf_life_days"] = "override"
        else:
            target_days = preset.default_storage.shelf_life_days
            origins["target_shelf_life_days"] = "preset"

        commodity_slug: str | None = preset.slug
        name = preset.name
        category: str | None = preset.category
    else:
        assert request.custom_food is not None
        cf = request.custom_food
        is_custom = True
        commodity_slug = None
        name = cf.name
        category = cf.category
        physical_state = cf.physical_state
        physical_state_overridden = False
        moisture_pct = cf.moisture_pct
        water_activity = cf.water_activity
        fat_pct = cf.fat_pct
        ph_min = cf.ph_min
        ph_max = cf.ph_max
        respiration_rate = cf.respiration_rate

        for fname in (
            "physical_state", "moisture_pct", "water_activity", "fat_pct",
            "ph_min", "ph_max", "respiration_rate", "crush_sensitive",
        ):
            origins[fname] = "custom"

        ox = cf.oxygen_sensitivity or "medium"
        mo = cf.moisture_sensitivity or "medium"
        origins["oxygen_sensitivity"] = "custom" if cf.oxygen_sensitivity else "default"
        origins["moisture_sensitivity"] = "custom" if cf.moisture_sensitivity else "default"
        origins["light_sensitivity"] = "custom"
        sensitivities = SensitivitiesModel(
            oxygen=ox, moisture=mo, light=cf.light_sensitivity, crush_sensitive=cf.crush_sensitive,
        )

        # Derive class-level barrier requirements when omitted (§5.6)
        deriv = rules["custom_food_derivation"]
        req_otr_min = cf.req_otr_min
        req_otr_max = cf.req_otr_max
        req_wvtr_max = cf.req_wvtr_max

        is_breathable_custom = (
            (category in deriv["breathable_categories"])
            or (respiration_rate is not None and respiration_rate > 0)
        )
        if req_otr_min is None and req_otr_max is None:
            if is_breathable_custom:
                req_otr_min = float(deriv["breathable_otr_window"]["min"])
                req_otr_max = float(deriv["breathable_otr_window"]["max"])
                origins["req_otr_min"] = "derived"
                origins["req_otr_max"] = "derived"
            elif cf.oxygen_sensitivity is not None:
                req_otr_max = float(deriv["otr_max_by_oxygen_sensitivity"][cf.oxygen_sensitivity])
                origins["req_otr_max"] = "derived"
        else:
            if req_otr_min is not None:
                origins["req_otr_min"] = "custom"
            if req_otr_max is not None:
                origins["req_otr_max"] = "custom"

        if req_wvtr_max is None:
            if cf.moisture_sensitivity is not None or is_breathable_custom:
                ms = cf.moisture_sensitivity or "low"
                req_wvtr_max = float(deriv["wvtr_max_by_moisture_sensitivity"][ms])
                origins["req_wvtr_max"] = "derived"
        else:
            origins["req_wvtr_max"] = "custom"

        storage_type = request.storage.type or "ambient"
        origins["storage_type"] = "custom" if request.storage.type else "default"
        storage_temp_c = (
            request.storage.temp_c
            if request.storage.temp_c is not None
            else float(defaults["storage_temp_c"][storage_type])
        )
        origins["storage_temp_c"] = "custom" if request.storage.temp_c is not None else "default"
        storage_rh_pct = (
            request.storage.rh_pct
            if request.storage.rh_pct is not None
            else float(defaults["storage_rh_pct"][storage_type])
        )
        origins["storage_rh_pct"] = "custom" if request.storage.rh_pct is not None else "default"
        target_days = request.storage.shelf_life_days
        origins["target_shelf_life_days"] = "custom" if target_days is not None else "default"

    if ph_min is not None and ph_max is not None and ph_min > ph_max:
        raise ValueError(f"Effective ph_min ({ph_min}) > ph_max ({ph_max})")
    if req_otr_min is not None and req_otr_max is not None and req_otr_min > req_otr_max:
        raise ValueError(f"Effective req_otr_min ({req_otr_min}) > req_otr_max ({req_otr_max})")

    t_temps = [storage_temp_c]
    if request.transport.temp_min_c is not None:
        t_temps.append(request.transport.temp_min_c)
    if request.transport.temp_max_c is not None:
        t_temps.append(request.transport.temp_max_c)
    min_expected_temp_c = min(t_temps)
    max_expected_temp_c = max(t_temps)

    rh_eff_pct = compute_rh_eff(storage_rh_pct, request.transport.rh_pct, water_activity)
    handling_stress = request.transport.handling_stress or defaults["handling_stress"]
    origins["handling_stress"] = "override" if request.transport.handling_stress else "default"

    if request.jurisdiction is None:
        jurisdiction: str | None = defaults["jurisdiction"]
        origins["jurisdiction"] = "default"
    elif request.jurisdiction.strip() == "":
        jurisdiction = None
        origins["jurisdiction"] = "override"
    else:
        jurisdiction = request.jurisdiction.strip()
        origins["jurisdiction"] = "override"

    return EffectiveProfile(
        commodity_slug=commodity_slug,
        name=name,
        category=category,
        is_custom=is_custom,
        physical_state=physical_state,
        physical_state_overridden=physical_state_overridden,
        moisture_pct=moisture_pct,
        water_activity=water_activity,
        fat_pct=fat_pct,
        ph_min=ph_min,
        ph_max=ph_max,
        respiration_rate=respiration_rate,
        sensitivities=sensitivities,
        storage_type=storage_type,
        storage_temp_c=storage_temp_c,
        storage_rh_pct=storage_rh_pct,
        target_shelf_life_days=target_days,
        min_expected_temp_c=min_expected_temp_c,
        max_expected_temp_c=max_expected_temp_c,
        rh_eff_pct=rh_eff_pct,
        handling_stress=handling_stress,
        transport_refrigerated=request.transport.refrigerated,
        jurisdiction=jurisdiction,
        req_otr_min=req_otr_min,
        req_otr_max=req_otr_max,
        req_wvtr_max=req_wvtr_max,
        field_origins=origins,
    )
