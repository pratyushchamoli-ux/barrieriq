"""Unit tests for the deterministic rule engine R01-R11, permeability, safety and scoring."""
from __future__ import annotations

import pytest

from app.engine import load_rules, run_engine
from app.engine.models import CustomFoodInput
from app.engine.permeability import effective_otr, humidity_adjusted_otr_23c
from app.engine.scoring import compute_weighted_score
from tests.helpers import catalog, compat, food, req, struct

RULES = load_rules()
PERM = RULES["permeability"]


def rej(res):
    return {(r.code, r.rule_id, r.mode) for r in res.rejected}


def rej_ids(res, code):
    return {r.rule_id for r in res.rejected if r.code == code}


def survivors(res):
    return [c.code for c in res.ranked_candidates]


# ---------------------------------------------------------------- hard gates
def test_baseline_survivor_ok():
    res = run_engine(req(), catalog([food()], [struct()]))
    assert res.status == "ok" and res.recommendation.code == "S"


def test_r01_structure_wide_veto():
    cat = catalog([food()], [struct()], [compat(rating="unsuitable", mode="ambient_air", gas=None)])
    res = run_engine(req(), cat)
    assert "R01_VETO" in rej_ids(res, "S") and res.status == "no_feasible_solution"


def test_r01_mode_narrowed_when_positive_sibling():
    cat = catalog([food()], [struct()], [
        compat(rating="unsuitable", mode="ambient_air", gas=None),
        compat(rating="optimal", mode="map_gas_flush"),
    ])
    res = run_engine(req(), cat)
    assert ("S", "R01_VETO", "ambient_air") in rej(res)
    assert res.recommendation.map.mode == "map_gas_flush"


def test_r10_format():
    res = run_engine(req(), catalog([food()], [struct(compatible_states=("liquid",))]))
    assert "R10_FORMAT" in rej_ids(res, "S")


def test_r02_temp():
    cat = catalog([food()], [struct(temp_min_c=10.0, temp_max_c=30.0)])
    res = run_engine(req(storage={"type": "chilled"}), cat)
    assert "R02_TEMP" in rej_ids(res, "S")


def test_r03_regulatory_and_jurisdiction_disable():
    cat = catalog([food()], [struct(compliance=())])
    assert "R03_REGULATORY" in rej_ids(run_engine(req(), cat), "S")
    assert run_engine(req(jurisdiction=""), cat).status == "ok"
    assert run_engine(req(jurisdiction="FSSAI"), catalog([food()], [struct()])).status == "ok"


def test_r04_food_contact_fatty_and_acidic():
    cat = catalog([food(fat_pct=20.0)], [struct(fat_acid_safe=False)])
    assert "R04_FOOD_CONTACT" in rej_ids(run_engine(req(), cat), "S")
    cat = catalog([food(ph_min=3.5, ph_max=3.9)], [struct(fat_acid_safe=False)])
    assert "R04_FOOD_CONTACT" in rej_ids(run_engine(req(), cat), "S")


def test_r05_otr_upper_and_breathable_floor():
    res = run_engine(req(), catalog([food()], [struct(otr_dry=50.0)]))
    assert "R05_OTR" in rej_ids(res, "S")
    br = food(req_otr_min=1500.0, req_otr_max=10000.0, respiration_rate=20.0, req_wvtr_max=None)
    res = run_engine(req(), catalog([br], [struct(otr_dry=100.0)]))
    assert "R05_OTR" in rej_ids(res, "S")


def test_r05_breathability_unverified_warning_when_cold():
    br = food(req_otr_min=1500.0, req_otr_max=10000.0, respiration_rate=20.0, req_wvtr_max=None,
              storage=dict(type="chilled", temp_c=4.0, rh_pct=90.0, shelf_life_days=10))
    res = run_engine(req(), catalog([br], [struct(otr_dry=2500.0)]))
    assert res.status == "ok"
    assert any(w.startswith("breathability_unverified") for w in res.warnings)


def test_r06_wvtr():
    res = run_engine(req(), catalog([food()], [struct(wvtr=50.0)]))
    assert "R06_WVTR" in rej_ids(res, "S")


def test_r07_light():
    cat = catalog([food(sens=dict(light="high"))], [struct(light_barrier="none")])
    assert "R07_LIGHT" in rej_ids(run_engine(req(), cat), "S")


def test_r08_poor_sealability():
    res = run_engine(req(), catalog([food()], [struct(sealability="poor")]))
    assert "R08_MECHANICAL" in rej_ids(res, "S")


def test_r08_measured_puncture_high_stress():
    cat = catalog([food()], [struct(puncture_strength_n=5.0)])
    assert "R08_MECHANICAL" in rej_ids(run_engine(req(transport={"handling_stress": "high"}), cat), "S")
    assert run_engine(req(transport={"handling_stress": "medium"}), cat).status == "ok"


def test_r08_null_puncture_fallback_pass_with_warning():
    cat = catalog([food()], [struct(puncture_strength_n=None, total_thickness_um=80.0)])
    res = run_engine(req(transport={"handling_stress": "high"}), cat)
    assert res.status == "ok"
    assert "puncture_strength_n unavailable; evaluated via structural thickness/format fallback" in res.warnings


def test_r08_null_puncture_thin_flexible_rejected():
    cat = catalog([food()], [struct(puncture_strength_n=None, total_thickness_um=30.0)])
    res = run_engine(req(transport={"handling_stress": "high"}), cat)
    assert "R08_MECHANICAL" in rej_ids(res, "S")


def test_r09_respiration_rejects_high_barrier_and_vacuum_mode():
    f = food(respiration_rate=5.0)
    res = run_engine(req(), catalog([f], [struct(otr_dry=5.0)]))
    assert "R09_RESPIRATION" in rej_ids(res, "S")
    f2 = food(respiration_rate=5.0, req_otr_max=None)
    cat = catalog([f2], [struct(otr_dry=2000.0, atmosphere_modes=("vacuum", "ambient_air"))])
    res = run_engine(req(), cat)
    assert ("S", "R09_RESPIRATION", "vacuum") in rej(res)
    assert res.status == "ok" and "vacuum" not in res.ranked_candidates[0].map.mode
    cat = catalog([f2], [struct(otr_dry=2000.0, atmosphere_modes=("vacuum",))])
    assert run_engine(req(), cat).status == "no_feasible_solution"


def test_r11_crush_vetoes_vacuum_mode_only():
    f = food(sens=dict(crush_sensitive=True))
    cat = catalog([f], [struct(atmosphere_modes=("vacuum", "ambient_air"))])
    res = run_engine(req(), cat)
    assert ("S", "R11_CRUSH", "vacuum") in rej(res)
    assert res.status == "ok" and res.recommendation.map.mode == "ambient_air"


def test_r11_crush_vacuum_only_structure_rejected():
    f = food(sens=dict(crush_sensitive=True))
    res = run_engine(req(), catalog([f], [struct(atmosphere_modes=("vacuum",))]))
    assert ("S", "R11_CRUSH", None) in rej(res) and res.status == "no_feasible_solution"


def test_r11_curation_conflict_warning():
    f = food(sens=dict(crush_sensitive=True))
    cat = catalog([f], [struct()], [compat(mode="vacuum", gas=None)])
    res = run_engine(req(), cat)
    assert any("Curation conflict" in w for w in res.warnings)
    assert res.recommendation.map.mode != "vacuum"


def test_r11_override_crush_flag():
    cat = catalog([food()], [struct(atmosphere_modes=("vacuum",))])
    assert run_engine(req(), cat).status == "ok"
    res = run_engine(req(overrides={"crush_sensitive": True}), cat)
    assert res.status == "no_feasible_solution"


# ---------------------------------------------------------------- permeability
def test_otr_humidity_switching():
    s = struct(humidity_sensitive=True, otr_dry=1.0, otr_wet=11.0)
    assert humidity_adjusted_otr_23c(s, 40.0, PERM) == 1.0
    assert humidity_adjusted_otr_23c(s, 50.0, PERM) == 1.0
    assert humidity_adjusted_otr_23c(s, 85.0, PERM) == 11.0
    assert humidity_adjusted_otr_23c(s, 95.0, PERM) == 11.0
    assert humidity_adjusted_otr_23c(s, 67.5, PERM) == pytest.approx(11.0 ** 0.5)


def test_non_humidity_sensitive_ignores_wet():
    s = struct(humidity_sensitive=False, otr_wet=99.0)
    assert humidity_adjusted_otr_23c(s, 95.0, PERM) == 1.0


def test_otr_q10_heat_only():
    s = struct(otr_dry=4.0)
    assert effective_otr(s, 50.0, 33.0, PERM) == pytest.approx(8.0)
    assert effective_otr(s, 50.0, 4.0, PERM) == 4.0


def test_engine_uses_otr_wet_for_high_aw():
    s = struct(humidity_sensitive=True, otr_dry=1.0, otr_wet=100.0)
    dry_food = catalog([food(water_activity=0.3)], [s])
    wet_food = catalog([food(water_activity=0.95)], [s])
    assert run_engine(req(), dry_food).status == "ok"
    assert "R05_OTR" in rej_ids(run_engine(req(), wet_food), "S")


# ---------------------------------------------------------------- physical_state override
def _override_catalog():
    pos = compat(code="S", rating="optimal", mode="map_gas_flush", gas=(0.0, 0.0, 100.0))
    veto = compat(code="V", rating="unsuitable", mode="ambient_air", gas=None)
    return catalog([food()], [struct(), struct(code="V")], [pos, veto])


def test_override_same_state_keeps_pairings():
    res = run_engine(req(overrides={"physical_state": "solid"}), _override_catalog())
    c = res.recommendation
    assert c.code == "S" and c.evidence_level == "optimal" and c.map.n2_pct == 100.0
    assert not res.effective_profile.physical_state_overridden


def test_override_state_drops_positive_keeps_veto():
    res = run_engine(req(overrides={"physical_state": "powder"}), _override_catalog())
    assert res.effective_profile.physical_state_overridden
    c = res.recommendation
    assert c.code == "S" and c.evidence_level == "inferred"
    assert c.map.n2_pct is None and c.map.o2_pct is None
    assert "R01_VETO" in rej_ids(res, "V")


# ---------------------------------------------------------------- safety flags
def _flags(res):
    return {f.flag: f for f in res.safety_flags}


def test_low_acid_ambient_null_ph_conservative():
    f = food(water_activity=0.95, ph_min=None, ph_max=None, req_wvtr_max=None)
    res = run_engine(req(), catalog([f], [struct()]))
    fl = _flags(res)["LOW_ACID_AMBIENT"]
    assert fl.ph_unverified is True and "unverified" in fl.message


def test_low_acid_ambient_suppressed_by_acidic_ph():
    f = food(water_activity=0.95, ph_min=3.3, ph_max=4.2)
    assert "LOW_ACID_AMBIENT" not in _flags(run_engine(req(), catalog([f], [struct()])))


def test_low_acid_ambient_known_high_ph_not_unverified():
    f = food(water_activity=0.95, ph_min=6.5, ph_max=6.8)
    fl = _flags(run_engine(req(), catalog([f], [struct()])))["LOW_ACID_AMBIENT"]
    assert fl.ph_unverified is False


def test_null_ph_low_aw_no_flag():
    f = food(water_activity=0.60, ph_min=None, ph_max=None)
    assert not run_engine(req(), catalog([f], [struct()])).safety_flags


def test_anaerobic_pathogen_risk_chilled_vacuum_long():
    f = food(water_activity=0.98, ph_min=None, ph_max=None,
             storage=dict(type="chilled", temp_c=2.0, rh_pct=90.0, shelf_life_days=20))
    cat = catalog([f], [struct()], [compat(mode="vacuum", gas=None, days=25, storage="chilled")])
    res = run_engine(req(), cat)
    fl = _flags(res)["ANAEROBIC_PATHOGEN_RISK"]
    assert fl.ph_unverified is True


def test_no_anaerobic_flag_for_high_o2_map_or_short_life():
    f = food(water_activity=0.98, ph_min=None, ph_max=None,
             storage=dict(type="chilled", temp_c=2.0, rh_pct=90.0, shelf_life_days=5))
    cat = catalog([f], [struct()], [compat(mode="map_gas_flush", gas=(70.0, 30.0, 0.0), days=7, storage="chilled")])
    assert "ANAEROBIC_PATHOGEN_RISK" not in _flags(run_engine(req(), cat))
    f2 = food(water_activity=0.98, storage=dict(type="chilled", temp_c=2.0, rh_pct=90.0, shelf_life_days=20))
    cat2 = catalog([f2], [struct()], [compat(mode="map_gas_flush", gas=(70.0, 30.0, 0.0), days=25, storage="chilled")])
    assert "ANAEROBIC_PATHOGEN_RISK" not in _flags(run_engine(req(), cat2))


def test_cold_chain_break_marks_shelf_life_unverified():
    f = food(storage=dict(type="chilled", temp_c=4.0, rh_pct=85.0, shelf_life_days=10))
    cat = catalog([f], [struct()], [compat(days=30, storage="chilled")])
    res = run_engine(req(transport={"refrigerated": False}), cat)
    assert "COLD_CHAIN_BREAK" in _flags(res)
    assert res.recommendation.shelf_life.status == "unverified"
    res2 = run_engine(req(transport={"refrigerated": True}), cat)
    assert "COLD_CHAIN_BREAK" not in _flags(res2)
    assert res2.recommendation.shelf_life.status == "supported"


def test_safety_flags_kept_when_no_feasible_solution():
    f = food(water_activity=0.95)
    res = run_engine(req(), catalog([f], [struct(compatible_states=("liquid",))]))
    assert res.status == "no_feasible_solution"
    assert "LOW_ACID_AMBIENT" in _flags(res)


# ---------------------------------------------------------------- scoring
def test_architecture_8_3_score_72_5():
    b = compute_weighted_score(
        protection=0.88, cost_tier=2, sustainability_score=30, evidence_level="optimal",
        weights=(0.5, 0.3, 0.2), evidence_factors=RULES["scoring"]["evidence_factors"],
    )
    assert b.total == 72.5


def test_scores_bounded_and_weights_normalised():
    res = run_engine(req(priorities={"protection": 5, "cost": 3, "sustainability": 2}),
                     catalog([food()], [struct()], [compat()]))
    assert res.recommendation.score.weights == (0.5, 0.3, 0.2)
    assert 0 <= res.recommendation.score.total <= 100


def test_priority_weights_do_not_change_survivors():
    cat = catalog([food()], [struct(), struct(code="T", cost_tier=4, otr_dry=50.0)])
    a = run_engine(req(priorities={"protection": 1, "cost": 0, "sustainability": 0}), cat)
    b = run_engine(req(priorities={"protection": 0, "cost": 1, "sustainability": 0}), cat)
    assert survivors(a) == survivors(b) == ["S"]


def test_tiebreak_cost_then_code():
    cat = catalog([food()], [struct(code="B"), struct(code="A")])
    assert survivors(run_engine(req(), cat)) == ["A", "B"]


def test_shelf_life_below_target_stays_eligible_with_warning_and_bounded_penalty():
    f = food(storage=dict(shelf_life_days=200))
    cat = catalog([f], [struct()], [compat(days=100)])
    res = run_engine(req(), cat)
    assert res.status == "ok" and res.recommendation.code == "S"
    sl = res.recommendation.shelf_life
    assert sl.status == "below_target" and sl.documented_days == 100 and sl.target_days == 200
    msg = ("Documented shelf life (100 days) is below requested 200 days; "
           "accelerated shelf-life validation required")
    assert msg in res.warnings and msg in res.recommendation.audit_notes
    assert res.recommendation.map.n2_pct == 100.0  # documented MAP gas mix retained
    ok = run_engine(req(storage={"shelf_life_days": 50}), cat).recommendation
    assert ok.shelf_life.status == "supported"
    assert 0.25 < res.recommendation.score.shelf_life_margin < ok.score.shelf_life_margin


def test_unverified_inferred_never_displaces_documented_pairing_for_missing_shelf_life():
    f = food(storage=dict(shelf_life_days=120))
    cat = catalog([f], [struct(code="DOC"), struct(code="INF")], [compat(code="DOC", days=20)])
    res = run_engine(req(), cat)
    assert res.recommendation.code == "DOC" and res.recommendation.map.mode == "map_gas_flush"
    inf = next(c for c in res.ranked_candidates if c.code == "INF")
    assert inf.evidence_level == "inferred" and inf.shelf_life.status == "unverified"
    assert res.recommendation.score.shelf_life_margin > inf.score.shelf_life_margin


def test_evidence_beats_inferred():
    cat = catalog([food()], [struct(code="A"), struct(code="B")], [compat(code="B")])
    res = run_engine(req(), cat)
    assert res.recommendation.code == "B"


def test_genuine_contrast_alternatives():
    cat = catalog([food()], [
        struct(code="P", cost_tier=3, sustainability_score=20, otr_dry=0.5, wvtr=0.5),
        struct(code="CHEAP", cost_tier=1, sustainability_score=20, otr_dry=5.0, wvtr=5.0),
        struct(code="GREEN", cost_tier=3, sustainability_score=90, otr_dry=5.0, wvtr=5.0),
    ], [compat(code="P"), compat(code="CHEAP"), compat(code="GREEN")])
    res = run_engine(req(priorities={"protection": 1, "cost": 0, "sustainability": 0}), cat)
    assert res.recommendation.code == "P"
    reasons = {a.contrast_reason: a.code for a in res.alternatives}
    assert reasons["lowest_cost"] == "CHEAP" and reasons["most_sustainable"] == "GREEN"
    assert all(a.code != "P" for a in res.alternatives)


def test_single_survivor_has_no_fake_alternatives():
    res = run_engine(req(), catalog([food()], [struct()]))
    assert res.alternatives == [] and res.alternatives_note


def test_map_mix_is_grounded_never_invented():
    cat = catalog([food()], [struct()], [compat(gas=(70.0, 30.0, 0.0))])
    m = run_engine(req(), cat).recommendation.map
    assert (m.o2_pct, m.co2_pct, m.n2_pct) == (70.0, 30.0, 0.0)
    assert m.literature_source == "test source" and m.gas_label == "flush_gas"
    inferred = run_engine(req(), catalog([food()], [struct()])).recommendation.map
    assert inferred.o2_pct is None and inferred.n2_pct is None


# ---------------------------------------------------------------- custom food / presets
def test_custom_food_insufficient_data():
    r = req(commodity_slug=None, custom_food=CustomFoodInput(physical_state="solid", crush_sensitive=False))
    res = run_engine(r, catalog([food()], [struct()]))
    assert res.status == "insufficient_data" and res.recommendation is None


def test_custom_food_derives_requirements():
    cf = CustomFoodInput(physical_state="solid", crush_sensitive=False,
                         oxygen_sensitivity="high", moisture_sensitivity="high")
    res = run_engine(req(commodity_slug=None, custom_food=cf), catalog([food()], [struct()]))
    p = res.effective_profile
    assert p.req_otr_max == 10.0 and p.req_wvtr_max == 3.0
    assert p.field_origins["req_otr_max"] == "derived" and res.status == "ok"


def test_custom_food_requires_state_and_crush_flag():
    with pytest.raises(Exception):
        CustomFoodInput.model_validate({"physical_state": "solid"})


def test_request_requires_exactly_one_source():
    with pytest.raises(Exception):
        req(commodity_slug="f", custom_food={"physical_state": "solid", "crush_sensitive": False})
    with pytest.raises(Exception):
        req(commodity_slug=None)


def test_unknown_commodity():
    from app.engine import UnknownCommodityError
    with pytest.raises(UnknownCommodityError):
        run_engine(req(commodity_slug="nope"), catalog([food()], [struct()]))


def test_overrides_tighten_preset():
    cat = catalog([food()], [struct(otr_dry=5.0)])
    assert run_engine(req(), cat).status == "ok"
    res = run_engine(req(overrides={"req_otr_max": 1.0}), cat)
    assert res.status == "no_feasible_solution"
    assert res.effective_profile.field_origins["req_otr_max"] == "override"


def test_engine_is_deterministic_bytewise():
    cat = catalog([food()], [struct(code="A"), struct(code="B", cost_tier=3)], [compat(code="A")])
    assert run_engine(req(), cat).model_dump_json() == run_engine(req(), cat).model_dump_json()
