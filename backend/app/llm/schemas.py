"""Pydantic v2 contracts for the Phase 5 LLM explanation & free-text parser layer (§7, §8)."""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.engine.models import (
    CustomFoodInput, FoodOverrides, HandlingStress, PhysicalState,
    SensitivityLevel, StorageInput, StorageType, TransportInput,
)

ExplanationMode = Literal["llm_grounded", "template_fallback", "none"]


class ExplanationOutput(BaseModel):
    """Structured grounded explanation returned on `POST /api/v1/recommendations` (§7.2, §8.3)."""
    model_config = ConfigDict(extra="forbid")

    summary: str
    barrier_rationale: str
    map_rationale: str
    safety_notes: list[str] = Field(default_factory=list)
    tradeoffs_vs_alternatives: list[str] = Field(default_factory=list)
    cited_chunk_ids: list[str] = Field(default_factory=list)


# ---- Raw LLM extraction schema for free-text parser (strictly bounded) --------------------
class LLMExtractedParse(BaseModel):
    """Schema passed to Gemini structured output for `POST /api/v1/parse`."""
    model_config = ConfigDict(extra="forbid")

    matched_commodity_slug: str | None = None
    food_name: str | None = None
    category: str | None = None
    physical_state: PhysicalState | None = None
    crush_sensitive: bool | None = None
    oxygen_sensitivity: SensitivityLevel | None = None
    moisture_sensitivity: SensitivityLevel | None = None
    light_sensitivity: SensitivityLevel | None = None
    moisture_pct: float | None = Field(None, ge=0, le=100)
    water_activity: float | None = Field(None, ge=0, le=1)
    fat_pct: float | None = Field(None, ge=0, le=100)
    ph_min: float | None = Field(None, ge=0, le=14)
    ph_max: float | None = Field(None, ge=0, le=14)
    req_otr_min: float | None = Field(None, ge=0)
    req_otr_max: float | None = Field(None, ge=0)
    req_wvtr_max: float | None = Field(None, ge=0)
    storage_type: StorageType | None = None
    storage_temp_c: float | None = None
    storage_rh_pct: float | None = Field(None, ge=0, le=100)
    shelf_life_days: int | None = Field(None, gt=0)
    handling_stress: HandlingStress | None = None
    transport_refrigerated: bool | None = None
    transport_duration_hours: float | None = Field(None, ge=0)
    transport_temp_min_c: float | None = None
    transport_temp_max_c: float | None = None
    jurisdiction: Literal["FSSAI", "FDA"] | None = None
    assumptions: list[str] = Field(default_factory=list)
    missing_fields: list[str] = Field(default_factory=list)
    unmapped_notes: list[str] = Field(default_factory=list)


# ---- Public API schemas for POST /api/v1/parse --------------------------------------------
class ParseRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    text: str = Field(..., min_length=3, max_length=2000)
    commodity_id: int | None = Field(None, ge=1)
    commodity_slug: str | None = None


class ParseResponse(BaseModel):
    """Validated structured payload ready to feed into `POST /api/v1/recommendations` (§8.2)."""
    model_config = ConfigDict(extra="forbid")

    matched_preset: bool
    commodity_slug: str | None = None
    overrides: FoodOverrides = Field(default_factory=FoodOverrides)
    custom_food: CustomFoodInput | None = None
    storage: StorageInput = Field(default_factory=StorageInput)
    transport: TransportInput = Field(default_factory=TransportInput)
    jurisdiction: Literal["FSSAI", "FDA"] | None = None
    assumptions: list[str] = Field(default_factory=list)
    missing_fields: list[str] = Field(default_factory=list)
    unmapped_notes: list[str] = Field(default_factory=list)
    requires_confirmation: bool = True
