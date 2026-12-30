"""Pydantic validators for seed rows (architecture.md §4.2, §4.5)."""
from __future__ import annotations

import json
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

PhysicalState = Literal["solid", "liquid", "powder", "semi_solid"]
FormatType = Literal["flexible_pouch", "lidding_film", "rigid_bottle", "rigid_tray", "aseptic_carton"]
StorageType = Literal["ambient", "chilled", "frozen"]
Suitability = Literal["optimal", "acceptable", "conditional", "unsuitable"]
Atmosphere = Literal["ambient_air", "vacuum", "map_gas_flush", "emap_breathable", "aseptic"]
Level = Literal["low", "medium", "high"]

LAYER_SUM_TOLERANCE = 0.05  # stated tolerance: layers must sum to total within 5 % (adhesives/coatings
                            # should be listed explicitly as layers)


class Sensitivities(BaseModel):
    model_config = ConfigDict(extra="forbid")
    oxygen: Level
    moisture: Level
    light: Level
    crush_sensitive: bool  # strict: no coercion of "yes"/"1" etc.

    @field_validator("crush_sensitive", mode="before")
    @classmethod
    def _strict_bool(cls, v: Any) -> bool:
        if not isinstance(v, bool):
            raise ValueError("crush_sensitive must be a JSON boolean")
        return v


class DefaultStorage(BaseModel):
    model_config = ConfigDict(extra="forbid")
    type: StorageType
    temp_c: float | None = None  # NULL when the source gives only a range / nothing
    rh_pct: float | None = Field(None, ge=0, le=100)
    shelf_life_days: int | None = Field(None, gt=0)


class Layer(BaseModel):
    model_config = ConfigDict(extra="forbid")
    position: int
    material: str
    thickness_um: float = Field(gt=0)
    function: str


def validate_layers(layers: list[Layer], total_thickness_um: float) -> None:
    if not layers:
        raise ValueError("layers must not be empty")
    positions = [layer.position for layer in layers]
    if positions != list(range(1, len(layers) + 1)):
        raise ValueError(f"layer positions must be contiguous 1..N outer-to-inner, got {positions}")
    if "food_contact" not in layers[-1].function:
        raise ValueError("final (innermost) layer function must contain 'food_contact'")
    if any("food_contact" in layer.function for layer in layers[:-1]):
        raise ValueError("only the final layer may be food-contact")
    s = sum(layer.thickness_um for layer in layers)
    if abs(s - total_thickness_um) > LAYER_SUM_TOLERANCE * total_thickness_um:
        raise ValueError(f"layer thicknesses sum to {s} um, total_thickness_um is {total_thickness_um}")


def validate_map_sum(o2: float | None, co2: float | None, n2: float | None) -> None:
    vals = (o2, co2, n2)
    n_null = sum(v is None for v in vals)
    if n_null == 3:
        return
    if n_null != 0:
        raise ValueError("o2_pct, co2_pct, n2_pct must be all set or all empty")
    if abs(o2 + co2 + n2 - 100) > 1e-9:  # type: ignore[operator]
        raise ValueError(f"MAP gas must sum to 100, got {o2 + co2 + n2}")  # type: ignore[operator]


class FoodCommodityIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    slug: str
    name: str
    category: str
    physical_state: PhysicalState
    moisture_pct: float | None = Field(None, ge=0, le=100)
    water_activity: float | None = Field(None, ge=0, le=1)
    fat_pct: float | None = Field(None, ge=0, le=100)
    ph_min: float | None = Field(None, ge=0, le=14)
    ph_max: float | None = Field(None, ge=0, le=14)
    respiration_rate: float | None = None
    respiration_ref_temp_c: float | None = None
    sensitivities: Sensitivities
    default_storage: DefaultStorage
    spoilage_modes: list[str] = Field(default_factory=list)
    req_otr_min: float | None = Field(None, ge=0)
    req_otr_max: float | None = Field(None, ge=0)
    req_wvtr_max: float | None = Field(None, ge=0)
    source: str = Field(min_length=1)

    @model_validator(mode="after")
    def _checks(self):
        if self.ph_min is not None and self.ph_max is not None and self.ph_min > self.ph_max:
            raise ValueError("ph_min must be <= ph_max")
        if (self.req_otr_min is not None and self.req_otr_max is not None
                and self.req_otr_min > self.req_otr_max):
            raise ValueError("req_otr_min must be <= req_otr_max")
        return self


class PackagingStructureIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    code: str
    name: str
    format_type: FormatType
    compatible_states: list[PhysicalState] = Field(min_length=1)
    layers: list[Layer]
    total_thickness_um: float = Field(gt=0)
    otr_dry: float = Field(ge=0)   # cm3/(m2.day.atm) @ 23C/50%RH
    otr_wet: float | None = Field(None, ge=0)  # @ 23C/85-90%RH
    humidity_sensitive: bool = False
    wvtr: float = Field(ge=0)      # g/(m2.day) @ 38C/90%RH
    temp_min_c: float
    temp_max_c: float
    fat_acid_safe: bool
    light_barrier: Literal["none", "partial", "full"]
    sealability: Literal["poor", "fair", "good", "excellent"]
    puncture_strength_n: float | None = Field(None, ge=0)
    compliance: list[str] = Field(default_factory=list)
    atmosphere_modes: list[Atmosphere] = Field(min_length=1)
    cost_tier: int = Field(ge=1, le=5)
    sustainability_score: int = Field(ge=0, le=100)
    recyclability_note: str | None = None
    source: str = Field(min_length=1)

    @model_validator(mode="after")
    def _checks(self):
        if self.temp_min_c >= self.temp_max_c:
            raise ValueError("temp_min_c must be < temp_max_c")
        if self.format_type == "rigid_bottle" and "solid" in self.compatible_states:
            raise ValueError("rigid_bottle must not accept solid")
        if self.humidity_sensitive and self.otr_wet is None:
            raise ValueError("humidity_sensitive=true requires otr_wet")
        validate_layers(self.layers, self.total_thickness_um)
        return self


class CompatibilityIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    food_slug: str
    packaging_code: str
    storage_type: StorageType
    suitability_rating: Suitability
    atmosphere_mode: Atmosphere
    o2_pct: float | None = Field(None, ge=0, le=100)
    co2_pct: float | None = Field(None, ge=0, le=100)
    n2_pct: float | None = Field(None, ge=0, le=100)
    reference_temp_c: float | None = None
    expected_shelf_life_days: int | None = Field(None, gt=0)
    known_failure_modes: list[str] = Field(default_factory=list)
    literature_source: str = Field(min_length=1)

    @model_validator(mode="after")
    def _checks(self):
        validate_map_sum(self.o2_pct, self.co2_pct, self.n2_pct)
        if (self.suitability_rating != "unsuitable" and self.atmosphere_mode == "map_gas_flush"
                and self.o2_pct is None):
            raise ValueError("map_gas_flush requires o2/co2/n2 unless unsuitable")
        return self


# ---- CSV cell parsing ---------------------------------------------------------------------
def _cell(v: str | None) -> str | None:
    if v is None:
        return None
    v = v.strip()
    return v if v != "" else None


def parse_row(row: dict[str, str], json_cols: set[str], array_cols: set[str],
              bool_cols: set[str]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for k, raw in row.items():
        v = _cell(raw)
        if v is None:
            if k in array_cols or k in {"spoilage_modes", "known_failure_modes"}:
                continue  # defaults
            out[k] = None
            continue
        if k in json_cols:
            out[k] = json.loads(v)
        elif k in array_cols:
            out[k] = [x.strip() for x in v.split("|") if x.strip()]
        elif k in bool_cols:
            if v.lower() not in ("true", "false"):
                raise ValueError(f"{k} must be 'true' or 'false', got {v!r}")
            out[k] = v.lower() == "true"
        else:
            out[k] = v
    return {k: v for k, v in out.items() if not (v is None and k in {"spoilage_modes", "known_failure_modes"})}


COMMODITY_JSON = {"sensitivities", "default_storage"}
COMMODITY_ARRAY = {"spoilage_modes"}
STRUCTURE_JSON = {"layers"}
STRUCTURE_ARRAY = {"compatible_states", "compliance", "atmosphere_modes"}
STRUCTURE_BOOL = {"humidity_sensitive", "fat_acid_safe"}
COMPAT_ARRAY = {"known_failure_modes"}
