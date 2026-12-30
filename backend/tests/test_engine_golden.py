"""Golden-case integration tests on the seeded dataset (TEST_DATABASE_URL, else CSV fallback)."""
from __future__ import annotations

import os
import pathlib

import pytest

from app.db.repositories import load_catalog_from_csv, load_catalog_from_db
from app.engine import EngineRequest, run_engine

try:  # optional .env support
    from dotenv import load_dotenv
    load_dotenv(pathlib.Path(__file__).resolve().parents[2] / ".env")
except Exception:  # noqa: BLE001
    pass

TEST_DB = os.environ.get("TEST_DATABASE_URL")


@pytest.fixture(scope="module")
def csv_catalog():
    return load_catalog_from_csv()


@pytest.fixture(scope="module")
def cat(csv_catalog):
    if TEST_DB:
        return load_catalog_from_db(TEST_DB)
    return csv_catalog


@pytest.fixture(scope="module")
def run(cat):
    cache = {}

    def _run(slug, **kw):
        key = (slug, repr(sorted(kw.items())))
        if key not in cache:
            cache[key] = run_engine(EngineRequest(commodity_slug=slug, **kw), cat)
        return cache[key]
    return _run


def rej(res):
    return {(r.code, r.rule_id, r.mode) for r in res.rejected}


def codes(res):
    return [c.code for c in res.ranked_candidates]


@pytest.mark.skipif(not TEST_DB, reason="TEST_DATABASE_URL not set")
def test_db_catalog_matches_csv(cat, csv_catalog):
    assert cat.commodities == csv_catalog.commodities
    assert cat.structures == csv_catalog.structures
    assert cat.compatibility == csv_catalog.compatibility


def test_catalog_sizes(csv_catalog):
    assert len(csv_catalog.commodities) == 12
    assert len(csv_catalog.structures) == 19
    assert len(csv_catalog.compatibility) == 46


def test_potato_chips(run):
    r = run("potato-chips")
    assert r.status == "ok"
    p = r.recommendation
    assert p.code == "BOPP/MetPET/LDPE" and p.map.mode == "map_gas_flush"
    assert (p.map.o2_pct, p.map.co2_pct, p.map.n2_pct) == (0.0, 0.0, 100.0)
    assert ("BOPP/MetPET/LDPE", "R11_CRUSH", "vacuum") in rej(r)
    assert ("LDPE-MONO-30", "R01_VETO", None) in rej(r)
    assert all(c.map.mode != "vacuum" for c in r.ranked_candidates)
    assert r.safety_flags == []


def test_baby_spinach(run):
    r = run("baby-spinach")
    assert r.status == "ok"
    assert set(codes(r)) >= {"OPP/LDPE-LID", "BOPP-OPP-25"}
    for c in r.ranked_candidates:
        if c.code in ("OPP/LDPE-LID", "BOPP-OPP-25"):
            assert c.map.mode == "emap_breathable"
            assert (c.map.o2_pct, c.map.co2_pct, c.map.n2_pct) == (5.0, 10.0, 85.0)
            assert c.map.gas_label == "equilibrium_target"
    assert not {"PET/Al/CPP", "BOPP/MetPET/LDPE"} & set(codes(r))
    assert r.effective_profile.req_otr_min == 1500
    assert any(w.startswith("breathability_unverified") for w in r.warnings)
    assert all(c.map.mode not in ("vacuum", "aseptic") for c in r.ranked_candidates)


def test_whole_milk_uht(run):
    r = run("whole-milk-uht")
    assert r.status == "ok"
    p = r.recommendation
    assert p.code == "LDPE/BOARD/LDPE/AL/LDPE-CARTON" and p.format_type == "aseptic_carton"
    assert p.map.mode == "aseptic"
    for dry in ("BOPP-OPP-25", "BOPP-HST1-PL-35", "BOPP/MetPET/LDPE", "LDPE-MONO-30"):
        assert dry not in codes(r)
        assert {x[1] for x in rej(r) if x[0] == dry} & {"R10_FORMAT", "R01_VETO"}
    f = {f.flag: f for f in r.safety_flags}
    assert f["LOW_ACID_AMBIENT"].ph_unverified is True


def test_fresh_beef_map_no_false_anaerobic(run):
    r = run("fresh-beef")
    assert r.status == "ok"
    p = r.recommendation
    assert p.code in ("PP/PVDC/PP-TRAY", "PVDC-PET/LDPE-LID") and p.map.mode == "map_gas_flush"
    assert (p.map.o2_pct, p.map.co2_pct, p.map.n2_pct) == (70.0, 30.0, 0.0)
    assert "ANAEROBIC_PATHOGEN_RISK" not in {f.flag for f in r.safety_flags}
    assert "published range" in p.map.literature_source


def test_fresh_beef_anaerobic_flag_on_long_vacuum(run):
    r = run("fresh-beef", storage={"shelf_life_days": 14})
    vac = [c for c in r.ranked_candidates if c.map.mode == "vacuum"]
    assert vac, "expected a vacuum-mode candidate for chilled beef"
    for c in vac:
        flag = {f.flag: f for f in c.safety_flags}.get("ANAEROBIC_PATHOGEN_RISK")
        assert flag is not None
        assert flag.ph_unverified == (r.effective_profile.ph_max is None)


def test_milk_powder(run):
    r = run("milk-powder")
    assert r.status == "ok"
    p = r.recommendation
    assert p.code == "PET/Al/CPP" and (p.map.o2_pct, p.map.n2_pct) == (0.0, 100.0)
    assert r.effective_profile.req_otr_max == 1.0 and r.effective_profile.req_wvtr_max == 1.7
    assert codes(r) == ["PET/Al/CPP"]
    assert r.effective_profile.sensitivities.light == "high"


def test_orange_juice(run):
    r = run("orange-juice")
    assert r.status == "ok"
    assert r.recommendation.code == "LDPE/BOARD/LDPE/AL/LDPE-CARTON"
    assert "LOW_ACID_AMBIENT" not in {f.flag for f in r.safety_flags}
    assert r.effective_profile.ph_max is not None and r.effective_profile.ph_max <= 4.6


@pytest.mark.parametrize("slug", [
    "potato-chips", "baby-spinach", "whole-milk-uht", "fresh-beef", "milk-powder", "orange-juice",
])
def test_golden_results_are_deterministic_and_clean(run, cat, slug):
    r = run(slug)
    assert r.model_dump_json() == run_engine(EngineRequest(commodity_slug=slug), cat).model_dump_json()
    for c in r.ranked_candidates:
        assert 0 <= c.score.total <= 100
    assert len(r.alternatives) <= 3
    assert r.recommendation is None or r.recommendation.code not in {a.code for a in r.alternatives}


def test_potato_chips_120_day_regression_keeps_documented_n2_flush(run):
    """Documented 20 d (Linde MAPAX) < requested 120 d must not fall back to inferred ambient_air."""
    r = run("potato-chips", storage={"shelf_life_days": 120})
    p = r.recommendation
    assert r.status == "ok" and p.code == "BOPP/MetPET/LDPE"
    assert p.map.mode == "map_gas_flush" and (p.map.o2_pct, p.map.co2_pct, p.map.n2_pct) == (0.0, 0.0, 100.0)
    assert p.evidence_level == "optimal" and p.shelf_life.status == "below_target"
    assert any("accelerated shelf-life validation required" in w for w in r.warnings)
    assert all(c.map.mode != "vacuum" for c in r.ranked_candidates)


def test_override_physical_state_drops_pairings(run):
    r = run("potato-chips", overrides={"physical_state": "powder"})
    assert r.effective_profile.physical_state_overridden
    for c in r.ranked_candidates:
        assert c.evidence_level == "inferred" and c.map.o2_pct is None
    assert ("LDPE-MONO-30", "R01_VETO", None) in rej(r) or "LDPE-MONO-30" not in codes(r)
