"""Pure domain models & schemas for the deterministic Rule Engine (architecture.md §5, §8.3).

Zero FastAPI, SQLAlchemy, LLM, or vector-store imports.
"""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

PhysicalState = Literal["solid", "liquid", "powder", "semi_solid"]
FormatType = Literal["flexible_pouch", "lidding_film", "rigid_bottle", "rigid_tray", "aseptic_carton"]
StorageType = Literal["ambient", "chilled", "frozen"]
Suitability = Literal["optimal", "acceptable", "conditional", "unsuitable"]
EvidenceLevel = Literal["optimal", "acceptable", "conditional", "inferred"]
AtmosphereMode = Literal["ambient_air", "vacuum", "map_gas_flush", "emap_breathable", "aseptic"]
SensitivityLevel = Literal["low", "medium", "high"]
HandlingStress = Literal["low", "medium", "high"]
LightBarrier = Literal["none", "partial", "full"]
Sealability = Literal["poor", "fair", "good", "excellent"]
ShelfLifeStatus = Literal["supported", "below_target", "unverified"]
SustainabilityGrade = Literal["A", "B", "C", "D", "E"]
EngineStatus = Literal["ok", "no_feasible_solution", "insufficient_data"]


# ---- Catalogue domain records (injected into engine) --------------------------------------
class SensitivitiesModel(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    oxygen: SensitivityLevel
    moisture: SensitivityLevel
    light: SensitivityLevel
    crush_sensitive: bool

    @field_validator("crush_sensitive", mode="before")
    @classmethod
    def _strict_bool(cls, v: object) -> bool:
        if not isinstance(v, bool):
            raise ValueError("crush_sensitive must be a boolean")
        return v


class DefaultStorageModel(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    type: StorageType
    temp_c: float | None = None
    rh_pct: float | None = Field(None, ge=0, le=100)
    shelf_life_days: int | None = Field(None, gt=0)


class LayerSpec(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    position: int
    material: str
    thickness_um: float = Field(gt=0)
    function: str


class CommodityRecord(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    slug: str
    name: str
    category: str
    physical_state: PhysicalState
    moisture_pct: float | None = None
    water_activity: float | None = None
    fat_pct: float | None = None
    ph_min: float | None = None
    ph_max: float | None = None
    respiration_rate: float | None = None
    respiration_ref_temp_c: float | None = None
    sensitivities: SensitivitiesModel
    default_storage: DefaultStorageModel
    spoilage_modes: tuple[str, ...] = ()
    req_otr_min: float | None = None
    req_otr_max: float | None = None
    req_wvtr_max: float | None = None
    source: str


class StructureRecord(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    code: str
    name: str
    format_type: FormatType
    compatible_states: tuple[PhysicalState, ...]
    layers: tuple[LayerSpec, ...]
    total_thickness_um: float
    otr_dry: float
    otr_wet: float | None = None
    humidity_sensitive: bool = False
    wvtr: float
    temp_min_c: float
    temp_max_c: float
    fat_acid_safe: bool
    light_barrier: LightBarrier
    sealability: Sealability
    puncture_strength_n: float | None = None
    compliance: tuple[str, ...] = ()
    atmosphere_modes: tuple[AtmosphereMode, ...]
    cost_tier: int = Field(ge=1, le=5)
    sustainability_score: int = Field(ge=0, le=100)
    recyclability_note: str | None = None
    source: str


class CompatibilityRecord(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    food_slug: str
    packaging_code: str
    storage_type: StorageType
    suitability_rating: Suitability
    atmosphere_mode: AtmosphereMode
    o2_pct: float | None = None
    co2_pct: float | None = None
    n2_pct: float | None = None
    reference_temp_c: float | None = None
    expected_shelf_life_days: int | None = None
    known_failure_modes: tuple[str, ...] = ()
    literature_source: str


class Catalog(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    commodities: tuple[CommodityRecord, ...]
    structures: tuple[StructureRecord, ...]
    compatibility: tuple[CompatibilityRecord, ...]


# ---- Request contracts --------------------------------------------------------------------
class FoodOverrides(BaseModel):
    """Sparse user overrides on top of a commodity preset (§3, §9.2)."""
    model_config = ConfigDict(extra="forbid")
    physical_state: PhysicalState | None = None
    moisture_pct: float | None = Field(None, ge=0, le=100)
    water_activity: float | None = Field(None, ge=0, le=1)
    fat_pct: float | None = Field(None, ge=0, le=100)
    ph_min: float | None = Field(None, ge=0, le=14)
    ph_max: float | None = Field(None, ge=0, le=14)
    respiration_rate: float | None = Field(None, ge=0)
    oxygen_sensitivity: SensitivityLevel | None = None
    moisture_sensitivity: SensitivityLevel | None = None
    light_sensitivity: SensitivityLevel | None = None
    crush_sensitive: bool | None = None
    req_otr_min: float | None = Field(None, ge=0)
    req_otr_max: float | None = Field(None, ge=0)
    req_wvtr_max: float | None = Field(None, ge=0)

    @field_validator("crush_sensitive", mode="before")
    @classmethod
    def _strict_optional_bool(cls, v: object) -> bool | None:
        if v is None:
            return None
        if not isinstance(v, bool):
            raise ValueError("crush_sensitive must be a boolean")
        return v


class CustomFoodInput(BaseModel):
    """Custom food without a preset: physical_state and crush_sensitive are mandatory (§5.6)."""
    model_config = ConfigDict(extra="forbid")
    name: str = "Custom food"
    category: str | None = None
    physical_state: PhysicalState
    crush_sensitive: bool
    moisture_pct: float | None = Field(None, ge=0, le=100)
    water_activity: float | None = Field(None, ge=0, le=1)
    fat_pct: float | None = Field(None, ge=0, le=100)
    ph_min: float | None = Field(None, ge=0, le=14)
    ph_max: float | None = Field(None, ge=0, le=14)
    respiration_rate: float | None = Field(None, ge=0)
    oxygen_sensitivity: SensitivityLevel | None = None
    moisture_sensitivity: SensitivityLevel | None = None
    light_sensitivity: SensitivityLevel = "low"
    req_otr_min: float | None = Field(None, ge=0)
    req_otr_max: float | None = Field(None, ge=0)
    req_wvtr_max: float | None = Field(None, ge=0)

    @field_validator("crush_sensitive", mode="before")
    @classmethod
    def _strict_bool(cls, v: object) -> bool:
        if not isinstance(v, bool):
            raise ValueError("crush_sensitive must be a boolean")
        return v


class StorageInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    type: StorageType | None = None
    temp_c: float | None = None
    rh_pct: float | None = Field(None, ge=0, le=100)
    shelf_life_days: int | None = Field(None, gt=0)


class TransportInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    duration_hours: float | None = Field(None, ge=0)
    refrigerated: bool | None = None
    handling_stress: HandlingStress | None = None
    temp_min_c: float | None = None
    temp_max_c: float | None = None
    rh_pct: float | None = Field(None, ge=0, le=100)

    @model_validator(mode="after")
    def _check_temps(self) -> TransportInput:
        if (self.temp_min_c is not None and self.temp_max_c is not None
                and self.temp_min_c > self.temp_max_c):
            raise ValueError("transport.temp_min_c must be <= transport.temp_max_c")
        return self


class PriorityWeights(BaseModel):
    model_config = ConfigDict(extra="forbid")
    protection: float = Field(ge=0)
    cost: float = Field(ge=0)
    sustainability: float = Field(ge=0)

    def normalized(self) -> tuple[float, float, float]:
        total = self.protection + self.cost + self.sustainability
        if total <= 0:
            raise ValueError("priority weights sum must be > 0")
        return (self.protection / total, self.cost / total, self.sustainability / total)


class EngineRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    commodity_slug: str | None = None
    overrides: FoodOverrides = Field(default_factory=FoodOverrides)
    custom_food: CustomFoodInput | None = None
    storage: StorageInput = Field(default_factory=StorageInput)
    transport: TransportInput = Field(default_factory=TransportInput)
    priorities: PriorityWeights | None = None
    jurisdiction: str | None = None  # None -> rules.yaml default ("FSSAI"); "" disables filter

    @model_validator(mode="after")
    def _xor_preset_or_custom(self) -> EngineRequest:
        if bool(self.commodity_slug) == bool(self.custom_food):
            raise ValueError("Provide exactly one of commodity_slug or custom_food")
        return self


# ---- Hydrated effective profile & outputs -------------------------------------------------
class EffectiveProfile(BaseModel):
    model_config = ConfigDict(extra="forbid")
    commodity_slug: str | None
    name: str
    category: str | None
    is_custom: bool
    physical_state: PhysicalState
    physical_state_overridden: bool
    moisture_pct: float | None
    water_activity: float | None
    fat_pct: float | None
    ph_min: float | None
    ph_max: float | None
    respiration_rate: float | None
    sensitivities: SensitivitiesModel
    storage_type: StorageType
    storage_temp_c: float
    storage_rh_pct: float
    target_shelf_life_days: int | None
    min_expected_temp_c: float
    max_expected_temp_c: float
    rh_eff_pct: float
    handling_stress: HandlingStress
    transport_refrigerated: bool | None
    jurisdiction: str | None
    req_otr_min: float | None
    req_otr_max: float | None
    req_wvtr_max: float | None
    field_origins: dict[str, Literal["preset", "override", "custom", "default", "derived"]]


class RejectionRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")
    code: str
    rule_id: str
    message: str
    mode: AtmosphereMode | None = None
    measured: float | str | None = None
    limit: float | str | None = None


class SafetyFlag(BaseModel):
    model_config = ConfigDict(extra="forbid")
    flag: Literal["ANAEROBIC_PATHOGEN_RISK", "LOW_ACID_AMBIENT", "COLD_CHAIN_BREAK"]
    message: str
    ph_unverified: bool = False


class MapConfiguration(BaseModel):
    model_config = ConfigDict(extra="forbid")
    mode: AtmosphereMode
    gas_label: Literal["flush_gas", "equilibrium_target", "none"] = "none"
    o2_pct: float | None = None
    co2_pct: float | None = None
    n2_pct: float | None = None
    literature_source: str | None = None


class ShelfLifeResult(BaseModel):
    model_config = ConfigDict(extra="forbid")
    documented_days: int | None = None
    target_days: int | None = None
    status: ShelfLifeStatus


class ScoreBreakdown(BaseModel):
    model_config = ConfigDict(extra="forbid")
    total: float
    protection: float
    cost: float
    sustainability: float
    evidence_factor: float
    barrier_margin: float
    compatibility_subscore: float
    shelf_life_margin: float
    mechanical_subscore: float
    weights: tuple[float, float, float]


class SustainabilitySummary(BaseModel):
    model_config = ConfigDict(extra="forbid")
    score: int
    grade: SustainabilityGrade
    recyclability_note: str | None = None


class CandidateEvaluation(BaseModel):
    model_config = ConfigDict(extra="forbid")
    code: str
    name: str
    format_type: FormatType
    layers: list[LayerSpec]
    total_thickness_um: float
    targets: dict[str, float | None]
    achieved: dict[str, float]
    sealability: Sealability
    light_barrier: LightBarrier
    puncture_strength_n: float | None
    map: MapConfiguration
    shelf_life: ShelfLifeResult
    cost_tier: int
    sustainability: SustainabilitySummary
    evidence_level: EvidenceLevel
    score: ScoreBreakdown
    safety_flags: list[SafetyFlag] = Field(default_factory=list)
    known_failure_modes: list[str] = Field(default_factory=list)
    audit_notes: list[str] = Field(default_factory=list)
    contrast_reason: Literal["lowest_cost", "most_sustainable", "maximum_protection"] | None = None


class EngineResult(BaseModel):
    model_config = ConfigDict(extra="forbid")
    request_id: str
    status: EngineStatus
    versions: dict[str, str]
    effective_profile: EffectiveProfile
    recommendation: CandidateEvaluation | None = None
    alternatives: list[CandidateEvaluation] = Field(default_factory=list)
    ranked_candidates: list[CandidateEvaluation] = Field(default_factory=list)
    rejected: list[RejectionRecord] = Field(default_factory=list)
    safety_flags: list[SafetyFlag] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    alternatives_note: str | None = None
