"""Seed validation tests.

Pure-Pydantic tests need no database. Tests marked `db` run raw-DDL constraint checks against
TEST_DATABASE_URL (a SEPARATE Neon branch) and are skipped when it is unset.
"""
import os
import pathlib

import pytest
from pydantic import ValidationError

from ingest import units
from ingest.schemas import (
    CompatibilityIn, FoodCommodityIn, PackagingStructureIn, validate_map_sum,
)
from ingest.seed_db import load_and_validate

# ---- synthetic TEST FIXTURES (never written to data/seed) ----------------------------------
LAYERS = [
    {"position": 1, "material": "A", "thickness_um": 20, "function": "outer"},
    {"position": 2, "material": "B", "thickness_um": 40, "function": "sealant_food_contact"},
]


def pack(**kw):
    d = dict(code="T", name="T", format_type="flexible_pouch", compatible_states=["solid"],
             layers=LAYERS, total_thickness_um=60, otr_dry=1, otr_wet=None, humidity_sensitive=False,
             wvtr=1, temp_min_c=-20, temp_max_c=60, fat_acid_safe=True, light_barrier="none",
             sealability="good", compliance=[], atmosphere_modes=["ambient_air"], cost_tier=1,
             sustainability_score=10, source="fixture")
    d.update(kw)
    return d


def food(**kw):
    d = dict(slug="t", name="t", category="t", physical_state="solid",
             sensitivities=dict(oxygen="low", moisture="low", light="low", crush_sensitive=False),
             default_storage=dict(type="ambient", temp_c=20), source="fixture")
    d.update(kw)
    return d


def compat(**kw):
    d = dict(food_slug="t", packaging_code="T", storage_type="ambient", suitability_rating="optimal",
             atmosphere_mode="map_gas_flush", o2_pct=0, co2_pct=0, n2_pct=100, literature_source="fixture")
    d.update(kw)
    return d


def test_valid_fixtures_pass():
    PackagingStructureIn(**pack()); FoodCommodityIn(**food()); CompatibilityIn(**compat())


def test_rejects_missing_crush_sensitive():
    s = dict(oxygen="low", moisture="low", light="low")
    with pytest.raises(ValidationError):
        FoodCommodityIn(**food(sensitivities=s))


def test_rejects_non_boolean_crush_sensitive():
    s = dict(oxygen="low", moisture="low", light="low", crush_sensitive="yes")
    with pytest.raises(ValidationError):
        FoodCommodityIn(**food(sensitivities=s))


def test_rejects_bottle_accepting_solids():
    with pytest.raises(ValidationError, match="rigid_bottle"):
        PackagingStructureIn(**pack(format_type="rigid_bottle", compatible_states=["liquid", "solid"]))


def test_accepts_bottle_liquid_only():
    PackagingStructureIn(**pack(format_type="rigid_bottle", compatible_states=["liquid"]))


@pytest.mark.parametrize("o2,co2,n2", [(5, 30, 60), (0, 0, 99), (21, 0, 80)])
def test_rejects_invalid_map_sum(o2, co2, n2):
    with pytest.raises(ValidationError):
        CompatibilityIn(**compat(o2_pct=o2, co2_pct=co2, n2_pct=n2))


def test_rejects_partial_gas_triplet():
    with pytest.raises(ValueError):
        validate_map_sum(5, None, 95)


def test_map_flush_requires_gases_unless_unsuitable():
    with pytest.raises(ValidationError):
        CompatibilityIn(**compat(o2_pct=None, co2_pct=None, n2_pct=None))
    CompatibilityIn(**compat(suitability_rating="unsuitable", o2_pct=None, co2_pct=None, n2_pct=None))


def test_rejects_humidity_sensitive_without_otr_wet():
    with pytest.raises(ValidationError, match="otr_wet"):
        PackagingStructureIn(**pack(humidity_sensitive=True, otr_wet=None))
    PackagingStructureIn(**pack(humidity_sensitive=True, otr_wet=5))


def test_layers_must_be_contiguous():
    bad = [dict(LAYERS[0], position=1), dict(LAYERS[1], position=3)]
    with pytest.raises(ValidationError, match="contiguous"):
        PackagingStructureIn(**pack(layers=bad))


def test_last_layer_must_be_food_contact():
    bad = [dict(LAYERS[1], position=1, function="outer"), dict(LAYERS[0], position=2, function="core")]
    with pytest.raises(ValidationError, match="food_contact"):
        PackagingStructureIn(**pack(layers=bad))


def test_layer_thickness_sum_check():
    with pytest.raises(ValidationError, match="sum"):
        PackagingStructureIn(**pack(total_thickness_um=100))


def test_temp_order_and_ph_order():
    with pytest.raises(ValidationError):
        PackagingStructureIn(**pack(temp_min_c=10, temp_max_c=10))
    with pytest.raises(ValidationError):
        FoodCommodityIn(**food(ph_min=7, ph_max=5))


# ---- units ----------------------------------------------------------------------------------
M = units.Measurement


def test_units_canonical_passthrough_and_factor():
    assert units.normalize_otr_dry(M(5, "cm3/m2/day/atm", 23, 50)) == 5
    assert units.normalize_wvtr(M(2, "g/m2/day", 38, 90)) == 2
    assert units.normalize_otr_dry(M(10, "cc/100in2/day/atm", 23, 50)) == pytest.approx(155.0, rel=1e-4)
    assert units.normalize_thickness_um(1, "mil") == pytest.approx(25.4)


def test_units_reject_nonstandard_conditions():
    with pytest.raises(units.NonStandardCondition):
        units.normalize_otr_dry(M(5, "cm3/m2/day/atm", 25, 50))
    with pytest.raises(units.NonStandardCondition):
        units.normalize_otr_dry(M(5, "cm3/m2/day/atm", 23, 0))
    with pytest.raises(units.NonStandardCondition):
        units.normalize_wvtr(M(2, "g/m2/day", 23, 85))
    with pytest.raises(units.NonStandardCondition):
        units.normalize_wvtr(M(2, "g/m2/day", 45, 90))
    assert units.normalize_wvtr(M(1.5, "g/m2/day", 40, 90)) == 1.5  # JIS Z 0208 accepted
    assert "JIS" in units.wvtr_condition_note(M(1.5, "g/m2/day", 40, 90))
    with pytest.raises(units.NonStandardCondition):
        units.normalize_otr_wet(M(5, "cm3/m2/day/atm", 23, 50))
    with pytest.raises(units.NonStandardCondition):
        units.normalize_wvtr(M(2, "g/m2/day"))  # conditions unstated
    assert units.normalize_otr_wet(M(5, "cm3/m2/day/atm", 23, 85)) == 5


def test_units_hold_per_package_and_unknown():
    with pytest.raises(units.ManualReviewRequired):
        units.normalize_otr_dry(M(0.01, "cm3/package/day", 23, 50))
    with pytest.raises(units.ManualReviewRequired):
        units.normalize_puncture_n(5, "N", None)


# ---- real seed files ------------------------------------------------------------------------
def test_all_seed_rows_load_cleanly():
    foods, packs, compats, errors = load_and_validate()
    assert not errors, "\n".join(errors)


def test_seed_row_counts_meet_phase1_targets():
    foods, packs, compats, errors = load_and_validate()
    assert 10 <= len(foods) <= 15, f"commodities: {len(foods)} (target 10-15)"
    assert 15 <= len(packs) <= 20, f"structures: {len(packs)} (target 15-20)"
    assert len(compats) > 0


def test_required_commodities_and_vetoes_present():
    foods, packs, compats, _ = load_and_validate()
    slugs = {f.slug for f in foods}
    for need in ("potato-chips", "baby-spinach", "whole-milk-uht", "sliced-bread", "fresh-beef", "orange-juice"):
        assert need in slugs, f"missing required commodity {need}"
    assert {f.physical_state for f in foods} == {"solid", "liquid", "powder", "semi_solid"}
    assert {p.format_type for p in packs} == {
        "flexible_pouch", "lidding_film", "rigid_bottle", "rigid_tray", "aseptic_carton",
    }
    assert any(c.suitability_rating == "unsuitable" for c in compats)


def test_wet_only_fallback_and_implied_atm():
    val, tag = units.otr_dry_from_wet_fallback(M(0.6, "cc/m2/day", 23, 90))
    assert val == pytest.approx(0.6)
    assert "wet-only conservative fallback" in tag


def test_every_seed_row_has_provenance():
    foods, packs, compats, _ = load_and_validate()
    assert all(f.source.strip() for f in foods)
    assert all(p.source.strip() for p in packs)
    assert all(c.literature_source.strip() for c in compats)


def test_barrier_requirements_aw_and_compliance_populated():
    foods, packs, _, _ = load_and_validate()
    for f in foods:
        assert f.moisture_pct is not None and f.fat_pct is not None, f.slug
        assert f.water_activity is not None, f.slug
        assert f.req_otr_max is not None and f.req_wvtr_max is not None, f.slug
        if f.slug in ("baby-spinach", "romaine-lettuce"):
            assert f.req_otr_min is not None and f.req_otr_min > 0, f.slug
    assert all("FSSAI" in p.compliance and "FDA" in p.compliance for p in packs)


# ---- DB constraint tests (separate Neon branch) -----------------------------------------------
from dotenv import load_dotenv  # noqa: E402

load_dotenv(pathlib.Path(__file__).resolve().parents[2] / ".env")
TEST_URL = os.environ.get("TEST_DATABASE_URL")
dbonly = pytest.mark.skipif(not TEST_URL, reason="TEST_DATABASE_URL not set")


@pytest.fixture(scope="session")
def migrated_test_db():
    from alembic import command
    from alembic.config import Config
    from sqlalchemy import inspect
    from app.db.session import make_engine, normalize_url

    eng = make_engine(TEST_URL, null_pool=True)
    if "food_commodities" not in inspect(eng).get_table_names():
        cfg = Config(str(pathlib.Path(__file__).resolve().parents[1] / "alembic.ini"))
        old = os.environ.get("DATABASE_URL")
        os.environ["DATABASE_URL"] = normalize_url(TEST_URL)
        try:
            command.upgrade(cfg, "head")
        finally:
            if old is not None:
                os.environ["DATABASE_URL"] = old
    eng.dispose()


@pytest.fixture()
def conn(migrated_test_db):
    from app.db.session import make_engine
    eng = make_engine(TEST_URL, null_pool=True)
    with eng.connect() as c:
        tx = c.begin()
        yield c
        tx.rollback()
    eng.dispose()


@dbonly
def test_db_rejects_bottle_with_solid(conn):
    from sqlalchemy import text
    from sqlalchemy.exc import DBAPIError
    with pytest.raises(DBAPIError):
        conn.execute(text(
            "INSERT INTO packaging_structures (code,name,format_type,compatible_states,layers,total_thickness_um,"
            "otr_dry,wvtr,temp_min_c,temp_max_c,fat_acid_safe,light_barrier,sealability,atmosphere_modes,"
            "cost_tier,sustainability_score,source) VALUES ('__test_b','x','rigid_bottle','{solid}','[]',1,1,1,0,1,true,"
            "'none','good','{ambient_air}',1,1,'t')"))


@dbonly
def test_db_rejects_missing_crush_sensitive(conn):
    from sqlalchemy import text
    from sqlalchemy.exc import DBAPIError
    with pytest.raises(DBAPIError):
        conn.execute(text(
            "INSERT INTO food_commodities (slug,name,category,physical_state,sensitivities,default_storage,source)"
            " VALUES ('__test_f','x','x','solid','{}','{}','t')"))


@dbonly
def test_db_rejects_humidity_sensitive_without_otr_wet(conn):
    from sqlalchemy import text
    from sqlalchemy.exc import DBAPIError
    with pytest.raises(DBAPIError):
        conn.execute(text(
            "INSERT INTO packaging_structures (code,name,format_type,compatible_states,layers,total_thickness_um,"
            "otr_dry,otr_wet,humidity_sensitive,wvtr,temp_min_c,temp_max_c,fat_acid_safe,light_barrier,sealability,"
            "atmosphere_modes,cost_tier,sustainability_score,source) VALUES ('__test_h','x','flexible_pouch','{solid}',"
            "'[]',1,1,NULL,true,1,0,1,true,'none','good','{ambient_air}',1,1,'t')"))


@dbonly
def test_db_rejects_invalid_map_sum(conn):
    from sqlalchemy import text
    from sqlalchemy.exc import DBAPIError
    fid = conn.execute(text(
        "INSERT INTO food_commodities (slug,name,category,physical_state,sensitivities,default_storage,source)"
        " VALUES ('__test_mf','x','x','solid',jsonb_build_object('crush_sensitive', false),'{}','t') RETURNING id")).scalar_one()
    pid = conn.execute(text(
        "INSERT INTO packaging_structures (code,name,format_type,compatible_states,layers,total_thickness_um,"
        "otr_dry,wvtr,temp_min_c,temp_max_c,fat_acid_safe,light_barrier,sealability,atmosphere_modes,"
        "cost_tier,sustainability_score,source) VALUES ('__test_mp','x','flexible_pouch','{solid}','[]',1,1,1,0,1,"
        "true,'none','good','{map_gas_flush}',1,1,'t') RETURNING id")).scalar_one()
    with pytest.raises(DBAPIError):
        conn.execute(text(
            "INSERT INTO food_packaging_compatibility (food_id,packaging_id,storage_type,suitability_rating,"
            "atmosphere_mode,o2_pct,co2_pct,n2_pct,literature_source) VALUES "
            "(:f,:p,'ambient','optimal','map_gas_flush',10,20,60,'t')"), {"f": fid, "p": pid})


@dbonly
def test_db_seed_idempotent(migrated_test_db):
    from ingest.seed_db import seed
    counts_first = seed(TEST_URL)
    counts_second = seed(TEST_URL)
    assert counts_first == counts_second
    assert 10 <= counts_first["food_commodities"] <= 15
    assert 15 <= counts_first["packaging_structures"] <= 20
    assert counts_first["food_packaging_compatibility"] > 0
