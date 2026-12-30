"""API contracts (architecture.md §8). Pure Pydantic v2."""
from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.engine.models import (
    CommodityRecord, CustomFoodInput, EngineRequest, EngineResult, FoodOverrides,
    PriorityWeights, StorageInput, StructureRecord, TransportInput,
)
from app.llm.schemas import ExplanationMode, ExplanationOutput, ParseRequest, ParseResponse
from app.rag.models import Citation


# ---- health -------------------------------------------------------------------------------
class ComponentStatus(BaseModel):
    status: Literal["ok", "unavailable", "not_configured"]
    detail: str | None = None


class HealthResponse(BaseModel):
    status: Literal["ok", "degraded"]
    database: ComponentStatus
    vector_store: ComponentStatus
    llm: ComponentStatus
    versions: dict[str, str]


# ---- commodities / structures -------------------------------------------------------------
class CommodityListItem(BaseModel):
    id: int
    slug: str
    name: str
    category: str
    physical_state: Literal["solid", "liquid", "powder", "semi_solid"]


class CommodityList(BaseModel):
    items: list[CommodityListItem]


class CommodityDetail(CommodityRecord):
    id: int


class StructureListItem(BaseModel):
    id: int
    code: str
    name: str
    format_type: str
    compatible_states: list[str]
    total_thickness_um: float
    otr_dry: float
    otr_wet: float | None
    wvtr: float
    light_barrier: str
    sealability: str
    cost_tier: int
    sustainability_score: int
    compliance: list[str]
    atmosphere_modes: list[str]


class StructureList(BaseModel):
    items: list[StructureListItem]


class StructureDetail(StructureRecord):
    id: int


# ---- recommendations ----------------------------------------------------------------------
class RecommendationRequest(BaseModel):
    """§8.3 request. Provide exactly one of commodity_id / commodity_slug / custom_food."""
    model_config = ConfigDict(extra="forbid")

    commodity_id: int | None = Field(None, ge=1)
    commodity_slug: str | None = None
    custom_food: CustomFoodInput | None = None
    overrides: FoodOverrides = Field(default_factory=FoodOverrides)
    storage: StorageInput = Field(default_factory=StorageInput)
    transport: TransportInput = Field(default_factory=TransportInput)
    priorities: PriorityWeights | None = None
    jurisdiction: Literal["FSSAI", "FDA"] | None = None
    explain: bool = True

    @model_validator(mode="after")
    def _one_source(self) -> RecommendationRequest:
        given = sum(x is not None for x in (self.commodity_id, self.commodity_slug, self.custom_food))
        if given != 1:
            raise ValueError("Provide exactly one of commodity_id, commodity_slug, or custom_food")
        if self.custom_food is not None and self.overrides.model_dump(exclude_none=True):
            raise ValueError("overrides apply to presets only; put properties inside custom_food")
        if self.priorities is not None and (
            self.priorities.protection + self.priorities.cost + self.priorities.sustainability <= 0
        ):
            raise ValueError("priorities must not all be zero")
        return self

    def to_engine_request(self, slug: str | None) -> EngineRequest:
        return EngineRequest(
            commodity_slug=slug,
            overrides=self.overrides,
            custom_food=self.custom_food,
            storage=self.storage,
            transport=self.transport,
            priorities=self.priorities,
            jurisdiction=self.jurisdiction,
        )


class RecommendationResponse(EngineResult):
    """Deterministic engine output + grounded RAG citations + verified LLM/template explanation."""
    explanation_mode: ExplanationMode = "none"
    explanation: ExplanationOutput | None = None
    citations: list[Citation] = Field(default_factory=list)


# ---- errors -------------------------------------------------------------------------------
class ErrorBody(BaseModel):
    code: str
    message: str
    details: list[dict[str, Any]] | None = None


class ErrorResponse(BaseModel):
    error: ErrorBody


__all__ = [
    "CommodityDetail",
    "CommodityList",
    "CommodityListItem",
    "ComponentStatus",
    "ErrorBody",
    "ErrorResponse",
    "HealthResponse",
    "ParseRequest",
    "ParseResponse",
    "RecommendationRequest",
    "RecommendationResponse",
    "StructureDetail",
    "StructureList",
    "StructureListItem",
]
