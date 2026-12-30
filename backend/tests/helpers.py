"""Shared synthetic-catalogue helpers for engine unit/property tests (pure, no DB)."""
from __future__ import annotations

from typing import Any

from app.engine.models import (
    Catalog, CommodityRecord, CompatibilityRecord, EngineRequest, StructureRecord,
)

BASE_STRUCT: dict[str, Any] = dict(
    code="S", name="Struct", format_type="flexible_pouch",
    compatible_states=("solid", "powder"),
    layers=(), total_thickness_um=40.0, otr_dry=1.0, otr_wet=None,
    humidity_sensitive=False, wvtr=1.0, temp_min_c=-20.0, temp_max_c=80.0,
    fat_acid_safe=True, light_barrier="full", sealability="good",
    puncture_strength_n=20.0, compliance=("FSSAI", "FDA"),
    atmosphere_modes=("ambient_air", "vacuum", "map_gas_flush"),
    cost_tier=2, sustainability_score=30, recyclability_note=None, source="test",
)

BASE_FOOD: dict[str, Any] = dict(
    slug="f", name="Food", category="dry_snack", physical_state="solid",
    moisture_pct=3.0, water_activity=0.3, fat_pct=5.0, ph_min=None, ph_max=None,
    respiration_rate=None, respiration_ref_temp_c=None,
    sensitivities=dict(oxygen="low", moisture="low", light="low", crush_sensitive=False),
    default_storage=dict(type="ambient", temp_c=25.0, rh_pct=50.0, shelf_life_days=100),
    spoilage_modes=(), req_otr_min=None, req_otr_max=10.0, req_wvtr_max=10.0, source="test",
)


def struct(**kw: Any) -> StructureRecord:
    return StructureRecord.model_validate({**BASE_STRUCT, **kw})


def food(**kw: Any) -> CommodityRecord:
    d = {**BASE_FOOD, **kw}
    if "sens" in d:
        d["sensitivities"] = {**BASE_FOOD["sensitivities"], **d.pop("sens")}
    if "storage" in d:
        d["default_storage"] = {**BASE_FOOD["default_storage"], **d.pop("storage")}
    return CommodityRecord.model_validate(d)


def compat(code: str = "S", rating: str = "optimal", mode: str = "map_gas_flush",
           gas: tuple[float, float, float] | None = (0.0, 0.0, 100.0), days: int | None = 120,
           storage: str = "ambient", fails: tuple[str, ...] = (), slug: str = "f") -> CompatibilityRecord:
    o2, co2, n2 = gas if gas is not None else (None, None, None)
    return CompatibilityRecord(
        food_slug=slug, packaging_code=code, storage_type=storage, suitability_rating=rating,
        atmosphere_mode=mode, o2_pct=o2, co2_pct=co2, n2_pct=n2,
        expected_shelf_life_days=days, known_failure_modes=fails, literature_source="test source",
    )


def catalog(foods: list[CommodityRecord], structs: list[StructureRecord],
            compats: list[CompatibilityRecord] | None = None) -> Catalog:
    return Catalog(commodities=tuple(foods), structures=tuple(structs), compatibility=tuple(compats or ()))


def req(**kw: Any) -> EngineRequest:
    kw.setdefault("commodity_slug", "f")
    return EngineRequest.model_validate(kw)
