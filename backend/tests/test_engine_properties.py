"""Hypothesis property tests: determinism, bounds, zero violations, monotonicity."""
from __future__ import annotations

from hypothesis import HealthCheck, given, settings, strategies as st

from app.engine import load_rules, run_engine
from app.engine.permeability import effective_otr
from tests.helpers import catalog, compat, food, req, struct

RULES = load_rules()
SETTINGS = settings(max_examples=60, deadline=None, suppress_health_check=[HealthCheck.too_slow])

STATES = ["solid", "liquid", "powder", "semi_solid"]
MODES = ["ambient_air", "vacuum", "map_gas_flush", "emap_breathable", "aseptic"]


@st.composite
def structs(draw, idx=0):
    tmin = draw(st.floats(-40, 10))
    return struct(
        code=f"S{idx}",
        compatible_states=tuple(draw(st.lists(st.sampled_from(STATES), min_size=1, max_size=4, unique=True))),
        otr_dry=draw(st.floats(0, 5000)), humidity_sensitive=(hs := draw(st.booleans())),
        otr_wet=draw(st.floats(0, 8000)) if hs else None,
        wvtr=draw(st.floats(0, 100)), temp_min_c=tmin, temp_max_c=tmin + draw(st.floats(10, 150)),
        fat_acid_safe=draw(st.booleans()),
        light_barrier=draw(st.sampled_from(["none", "partial", "full"])),
        sealability=draw(st.sampled_from(["poor", "fair", "good", "excellent"])),
        puncture_strength_n=draw(st.one_of(st.none(), st.floats(0, 40))),
        compliance=tuple(draw(st.lists(st.sampled_from(["FSSAI", "FDA"]), unique=True))),
        atmosphere_modes=tuple(draw(st.lists(st.sampled_from(MODES), min_size=1, max_size=5, unique=True))),
        cost_tier=draw(st.integers(1, 5)), sustainability_score=draw(st.integers(0, 100)),
        total_thickness_um=draw(st.floats(5, 300)),
    )


@st.composite
def scenarios(draw):
    n = draw(st.integers(1, 6))
    ss = [draw(structs(idx=i)) for i in range(n)]
    cs = []
    for s in ss:
        if draw(st.booleans()):
            cs.append(compat(code=s.code, rating=draw(st.sampled_from(["optimal", "acceptable", "conditional", "unsuitable"])),
                             mode=draw(st.sampled_from(["ambient_air", "vacuum", "map_gas_flush"])),
                             gas=(0.0, 0.0, 100.0) if draw(st.booleans()) else None, days=draw(st.integers(1, 400))))
    cs = list({(c.packaging_code, c.atmosphere_mode): c for c in cs}.values())
    f = food(
        physical_state=draw(st.sampled_from(STATES)),
        water_activity=draw(st.one_of(st.none(), st.floats(0, 1))),
        fat_pct=draw(st.floats(0, 60)),
        respiration_rate=draw(st.one_of(st.none(), st.floats(0, 50))),
        sens=dict(light=draw(st.sampled_from(["low", "medium", "high"])), crush_sensitive=draw(st.booleans())),
        req_otr_max=draw(st.one_of(st.none(), st.floats(0.1, 10000))),
        req_wvtr_max=draw(st.floats(0.1, 100)),
    )
    return catalog([f], ss, cs), f


@SETTINGS
@given(scenarios())
def test_determinism_and_bounds(sc):
    cat, _ = sc
    a, b = run_engine(req(), cat), run_engine(req(), cat)
    assert a.model_dump_json() == b.model_dump_json()
    for c in a.ranked_candidates:
        assert 0.0 <= c.score.total <= 100.0
        for v in (c.score.protection, c.score.cost, c.score.sustainability, c.score.barrier_margin,
                  c.score.compatibility_subscore, c.score.shelf_life_margin, c.score.mechanical_subscore):
            assert 0.0 <= v <= 1.0


@SETTINGS
@given(scenarios())
def test_no_constraint_violations_in_results(sc):
    cat, f = sc
    res = run_engine(req(), cat)
    p = res.effective_profile
    by_code = {s.code: s for s in cat.structures}
    vetoed = {c.packaging_code for c in cat.compatibility if c.suitability_rating == "unsuitable"}
    returned = list(res.ranked_candidates) + list(res.alternatives) + ([res.recommendation] if res.recommendation else [])
    for c in returned:
        s = by_code[c.code]
        assert p.physical_state in s.compatible_states
        assert s.temp_min_c <= p.min_expected_temp_c and p.max_expected_temp_c <= s.temp_max_c
        assert p.jurisdiction in s.compliance
        if p.req_wvtr_max is not None:
            assert s.wvtr <= p.req_wvtr_max
        if p.req_otr_max is not None:
            assert c.achieved["otr_effective"] <= p.req_otr_max + 1e-3
        if p.sensitivities.crush_sensitive:
            assert c.map.mode != "vacuum"
        assert c.map.mode in s.atmosphere_modes
        if c.map.o2_pct is not None:
            assert abs(c.map.o2_pct + c.map.co2_pct + c.map.n2_pct - 100.0) < 1e-9
        assert not (c.code in vetoed and not any(
            x.packaging_code == c.code and x.suitability_rating != "unsuitable" for x in cat.compatibility))


@SETTINGS
@given(scenarios(), st.sampled_from([(1, 0, 0), (0, 1, 0), (0, 0, 1), (1, 1, 1)]))
def test_priorities_never_change_survivor_set(sc, w):
    cat, _ = sc
    base = {c.code for c in run_engine(req(), cat).ranked_candidates}
    pri = dict(zip(("protection", "cost", "sustainability"), w))
    assert {c.code for c in run_engine(req(priorities=pri), cat).ranked_candidates} == base


@SETTINGS
@given(scenarios(), st.floats(0.05, 1.0))
def test_monotonic_tightening_otr_and_wvtr(sc, factor):
    cat, f = sc
    loose = {c.code for c in run_engine(req(overrides={"req_otr_max": 5000.0, "req_wvtr_max": 80.0}), cat).ranked_candidates}
    tight = {c.code for c in run_engine(
        req(overrides={"req_otr_max": 5000.0 * factor, "req_wvtr_max": 80.0 * factor}), cat).ranked_candidates}
    assert tight.issubset(loose)


@SETTINGS
@given(st.floats(0, 5000), st.floats(23, 60), st.floats(23, 60), st.floats(0, 100))
def test_effective_otr_monotonic_in_temperature(otr, t1, t2, rh):
    s = struct(otr_dry=otr)
    lo, hi = sorted((t1, t2))
    assert effective_otr(s, rh, lo, RULES["permeability"]) <= effective_otr(s, rh, hi, RULES["permeability"]) + 1e-9
