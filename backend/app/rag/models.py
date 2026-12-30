"""Pydantic contracts for the Phase 4 RAG ingestion & citation retrieval layer."""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

CitationTopic = Literal[
    "map_atmosphere",
    "material_barrier",
    "food_safety",
    "regulation",
    "respiration_produce",
    "shelf_life_compatibility",
]


class ChunkRecord(BaseModel):
    """Validated document chunk with mandatory provenance metadata (§6.3, §6.4)."""
    model_config = ConfigDict(extra="forbid", frozen=True)

    chunk_id: str
    text: str
    source_file: str
    page_number: int = Field(ge=1)
    doc_type: str
    title: str
    jurisdiction: Literal["FSSAI", "FDA", "BOTH", "none"] = "none"
    tags: dict[str, bool] = Field(default_factory=dict)

    @field_validator("chunk_id", "source_file", "doc_type", "title")
    @classmethod
    def _non_empty_meta(cls, v: str) -> str:
        s = v.strip()
        if not s:
            raise ValueError("Mandatory chunk metadata string must not be empty")
        return s

    @field_validator("text")
    @classmethod
    def _non_empty_text(cls, v: str) -> str:
        s = v.strip()
        if not s:
            raise ValueError("Chunk text must not be empty")
        return s

    def to_chroma_metadata(self) -> dict[str, str | int | bool]:
        meta: dict[str, str | int | bool] = {
            "chunk_id": self.chunk_id,
            "source_file": self.source_file,
            "page_number": self.page_number,
            "doc_type": self.doc_type,
            "title": self.title,
            "jurisdiction": self.jurisdiction,
        }
        for k, flag in sorted(self.tags.items()):
            meta[k] = bool(flag)
        return meta


class Citation(BaseModel):
    """Grounded literature/regulatory citation returned by retriever and API (§6.5, §8.3)."""
    model_config = ConfigDict(extra="forbid")

    chunk_id: str
    source_file: str
    page_number: int = Field(ge=1)
    doc_type: str
    title: str
    excerpt: str
    relevance_score: float = Field(ge=0.0, le=1.0)
    topic: CitationTopic


class IngestionSummary(BaseModel):
    model_config = ConfigDict(extra="forbid")

    collection_name: str
    persist_dir: str
    total_chunks: int
    per_source: dict[str, int]
    skipped_sources: dict[str, str] = Field(default_factory=dict)
