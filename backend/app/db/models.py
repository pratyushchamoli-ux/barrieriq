"""SQLAlchemy 2.x models matching architecture.md §4.2 / §4.4."""
from __future__ import annotations

from typing import Any

from sqlalchemy import (
    ARRAY, Boolean, CheckConstraint, Enum, ForeignKey, Index, Integer, Numeric,
    SmallInteger, Text, UniqueConstraint, text,
)
from sqlalchemy.dialects.postgresql import ENUM, JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


def _enum(name: str, *values: str) -> ENUM:
    return ENUM(*values, name=name, create_type=False)


storage_type_enum = _enum("storage_type", "ambient", "chilled", "frozen")
suitability_enum = _enum("suitability", "optimal", "acceptable", "conditional", "unsuitable")
atmosphere_enum = _enum("atmosphere", "ambient_air", "vacuum", "map_gas_flush", "emap_breathable", "aseptic")
physical_state_enum = _enum("physical_state", "solid", "liquid", "powder", "semi_solid")
format_type_enum = _enum(
    "format_type", "flexible_pouch", "lidding_film", "rigid_bottle", "rigid_tray", "aseptic_carton"
)


class FoodCommodity(Base):
    __tablename__ = "food_commodities"
    __table_args__ = (
        CheckConstraint("moisture_pct BETWEEN 0 AND 100"),
        CheckConstraint("water_activity BETWEEN 0 AND 1"),
        CheckConstraint("fat_pct BETWEEN 0 AND 100"),
        CheckConstraint("ph_min BETWEEN 0 AND 14"),
        CheckConstraint("ph_max BETWEEN 0 AND 14"),
        CheckConstraint("ph_min <= ph_max"),
        CheckConstraint("COALESCE(jsonb_typeof(sensitivities->'crush_sensitive') = 'boolean', FALSE)"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    slug: Mapped[str] = mapped_column(Text, nullable=False, unique=True)
    name: Mapped[str] = mapped_column(Text, nullable=False)
    category: Mapped[str] = mapped_column(Text, nullable=False)
    physical_state: Mapped[str] = mapped_column(physical_state_enum, nullable=False)
    moisture_pct = mapped_column(Numeric)
    water_activity = mapped_column(Numeric)
    fat_pct = mapped_column(Numeric)
    ph_min = mapped_column(Numeric)
    ph_max = mapped_column(Numeric)
    respiration_rate = mapped_column(Numeric)
    respiration_ref_temp_c = mapped_column(Numeric)
    sensitivities: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    default_storage: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    spoilage_modes: Mapped[list[Any]] = mapped_column(
        JSONB, nullable=False, server_default=text("'[]'::jsonb")
    )
    req_otr_min = mapped_column(Numeric)
    req_otr_max = mapped_column(Numeric)
    req_wvtr_max = mapped_column(Numeric)
    source: Mapped[str] = mapped_column(Text, nullable=False)


class PackagingStructure(Base):
    __tablename__ = "packaging_structures"
    __table_args__ = (
        CheckConstraint("jsonb_typeof(layers) = 'array'"),
        CheckConstraint("total_thickness_um > 0"),
        CheckConstraint("otr_dry >= 0"),
        CheckConstraint("otr_wet >= 0"),
        CheckConstraint("wvtr >= 0"),
        CheckConstraint("light_barrier IN ('none','partial','full')"),
        CheckConstraint("sealability IN ('poor','fair','good','excellent')"),
        CheckConstraint("cost_tier BETWEEN 1 AND 5"),
        CheckConstraint("sustainability_score BETWEEN 0 AND 100"),
        CheckConstraint("temp_min_c < temp_max_c"),
        CheckConstraint("cardinality(compatible_states) > 0"),
        CheckConstraint("format_type <> 'rigid_bottle' OR NOT ('solid' = ANY (compatible_states))"),
        CheckConstraint("NOT humidity_sensitive OR otr_wet IS NOT NULL"),
        Index("ix_pack_temp", "temp_min_c", "temp_max_c"),
        Index("ix_pack_comp", "compliance", postgresql_using="gin"),
        Index("ix_pack_layers", "layers", postgresql_using="gin", postgresql_ops={"layers": "jsonb_path_ops"}),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    code: Mapped[str] = mapped_column(Text, nullable=False, unique=True)
    name: Mapped[str] = mapped_column(Text, nullable=False)
    format_type: Mapped[str] = mapped_column(format_type_enum, nullable=False)
    compatible_states: Mapped[list[str]] = mapped_column(ARRAY(physical_state_enum), nullable=False)
    layers: Mapped[list[Any]] = mapped_column(JSONB, nullable=False)
    total_thickness_um = mapped_column(Numeric, nullable=False)
    otr_dry = mapped_column(Numeric, nullable=False)
    otr_wet = mapped_column(Numeric)
    humidity_sensitive: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("FALSE"))
    wvtr = mapped_column(Numeric, nullable=False)
    temp_min_c = mapped_column(Numeric, nullable=False)
    temp_max_c = mapped_column(Numeric, nullable=False)
    fat_acid_safe: Mapped[bool] = mapped_column(Boolean, nullable=False)
    light_barrier: Mapped[str] = mapped_column(Text, nullable=False)
    sealability: Mapped[str] = mapped_column(Text, nullable=False)
    puncture_strength_n = mapped_column(Numeric)
    compliance: Mapped[list[str]] = mapped_column(
        ARRAY(Text), nullable=False, server_default=text("'{}'")
    )
    atmosphere_modes: Mapped[list[str]] = mapped_column(ARRAY(atmosphere_enum), nullable=False)
    cost_tier: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    sustainability_score: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    recyclability_note: Mapped[str | None] = mapped_column(Text)
    source: Mapped[str] = mapped_column(Text, nullable=False)


class FoodPackagingCompatibility(Base):
    __tablename__ = "food_packaging_compatibility"
    __table_args__ = (
        UniqueConstraint("food_id", "packaging_id", "storage_type", "atmosphere_mode"),
        CheckConstraint("o2_pct BETWEEN 0 AND 100"),
        CheckConstraint("co2_pct BETWEEN 0 AND 100"),
        CheckConstraint("n2_pct BETWEEN 0 AND 100"),
        CheckConstraint("expected_shelf_life_days > 0"),
        CheckConstraint(
            "suitability_rating = 'unsuitable' OR atmosphere_mode <> 'map_gas_flush' "
            "OR (o2_pct IS NOT NULL AND co2_pct IS NOT NULL AND n2_pct IS NOT NULL)"
        ),
        CheckConstraint(
            "num_nulls(o2_pct, co2_pct, n2_pct) = 3 OR (num_nulls(o2_pct, co2_pct, n2_pct) = 0 "
            "AND o2_pct + co2_pct + n2_pct = 100)"
        ),
        Index("ix_compat_lookup", "food_id", "storage_type"),
        Index("ix_compat_pack", "packaging_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    food_id: Mapped[int] = mapped_column(ForeignKey("food_commodities.id"), nullable=False)
    packaging_id: Mapped[int] = mapped_column(ForeignKey("packaging_structures.id"), nullable=False)
    storage_type: Mapped[str] = mapped_column(storage_type_enum, nullable=False)
    suitability_rating: Mapped[str] = mapped_column(suitability_enum, nullable=False)
    atmosphere_mode: Mapped[str] = mapped_column(atmosphere_enum, nullable=False)
    o2_pct = mapped_column(Numeric)
    co2_pct = mapped_column(Numeric)
    n2_pct = mapped_column(Numeric)
    reference_temp_c = mapped_column(Numeric)
    expected_shelf_life_days = mapped_column(Integer)
    known_failure_modes: Mapped[list[Any]] = mapped_column(
        JSONB, nullable=False, server_default=text("'[]'::jsonb")
    )
    literature_source: Mapped[str] = mapped_column(Text, nullable=False)
