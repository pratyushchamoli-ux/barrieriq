"""API tests (FastAPI TestClient) against the seeded TEST_DATABASE_URL Neon branch."""
from __future__ import annotations

import os
import pathlib

import pytest
from fastapi.testclient import TestClient

try:
    from dotenv import load_dotenv
    load_dotenv(pathlib.Path(__file__).resolve().parents[2] / ".env")
except Exception:  # noqa: BLE001
    pass

from app.main import create_app

TEST_DB = os.environ.get("TEST_DATABASE_URL")
pytestmark = pytest.mark.skipif(not TEST_DB, reason="TEST_DATABASE_URL not set")
V1 = "/api/v1"


@pytest.fixture(scope="module")
def client():
    # Pass gemini_api_key="" so Phase 3/4 API tests stay offline & deterministic in default pytest
    with TestClient(create_app(TEST_DB, gemini_api_key="")) as c:  # runs lifespan startup/shutdown
        yield c


def post(client, **body):
    return client.post(f"{V1}/recommendations", json=body)


# ---------------------------------------------------------------- health / lifecycle
def test_health_ok(client):
    r = client.get(f"{V1}/health")
    assert r.status_code == 200
    j = r.json()
    assert j["status"] == "ok" and j["database"]["status"] == "ok"
    assert j["vector_store"]["status"] == "ok" and j["llm"]["status"] == "not_configured"
    assert j["versions"]["engine"]


def test_lifespan_sets_and_disposes_engine():
    app = create_app(TEST_DB)
    with TestClient(app):
        assert app.state.db_ready is True and app.state.engine is not None


def test_db_unreachable_returns_503():
    with TestClient(create_app("postgresql+pg8000://u:p@127.0.0.1:1/nodb")) as c:
        h = c.get(f"{V1}/health")
        assert h.status_code == 503 and h.json()["database"]["status"] == "unavailable"
        r = c.get(f"{V1}/commodities")
        assert r.status_code == 503 and r.json()["error"]["code"] == "database_unavailable"
        r = post(c, commodity_slug="potato-chips")
        assert r.status_code == 503


def test_no_database_url_returns_503(monkeypatch):
    from app.core.config import Settings
    import app.main as m
    monkeypatch.setattr(m, "get_settings", lambda url=None: Settings(None, ("http://localhost:5173",)))
    with TestClient(m.create_app()) as c:
        assert c.get(f"{V1}/commodities").status_code == 503


def test_cors_allows_vite_origins(client):
    for origin in ("http://localhost:5173", "http://127.0.0.1:5173"):
        r = client.options(f"{V1}/commodities", headers={
            "Origin": origin, "Access-Control-Request-Method": "GET"})
        assert r.status_code == 200 and r.headers["access-control-allow-origin"] == origin
    r = client.options(f"{V1}/commodities", headers={
        "Origin": "http://evil.example", "Access-Control-Request-Method": "GET"})
    assert "access-control-allow-origin" not in r.headers


# ---------------------------------------------------------------- commodities / structures
def test_list_commodities(client):
    items = client.get(f"{V1}/commodities").json()["items"]
    assert len(items) == 12
    chips = next(i for i in items if i["slug"] == "potato-chips")
    assert set(chips) == {"id", "slug", "name", "category", "physical_state"}
    assert chips["physical_state"] == "solid"


def test_get_commodity_by_slug_and_id(client):
    by_slug = client.get(f"{V1}/commodities/potato-chips")
    assert by_slug.status_code == 200
    j = by_slug.json()
    assert j["sensitivities"]["crush_sensitive"] is True and j["physical_state"] == "solid"
    by_id = client.get(f"{V1}/commodities/{j['id']}")
    assert by_id.status_code == 200 and by_id.json() == j


def test_commodity_404(client):
    r = client.get(f"{V1}/commodities/not-a-food")
    assert r.status_code == 404 and r.json()["error"]["code"] == "not_found"
    assert client.get(f"{V1}/commodities/999999").status_code == 404


def test_list_and_filter_structures(client):
    items = client.get(f"{V1}/packaging-structures").json()["items"]
    assert len(items) == 19 and all("format_type" in i for i in items)
    cartons = client.get(f"{V1}/packaging-structures", params={"format_type": "aseptic_carton"}).json()["items"]
    assert cartons and {i["format_type"] for i in cartons} == {"aseptic_carton"}
    liquid = client.get(f"{V1}/packaging-structures", params={"physical_state": "liquid"}).json()["items"]
    assert all("liquid" in i["compatible_states"] for i in liquid)
    assert client.get(f"{V1}/packaging-structures", params={"format_type": "bogus"}).status_code == 422


def test_get_structure_with_slashes_and_404(client):
    r = client.get(f"{V1}/packaging-structures/BOPP/MetPET/LDPE")
    assert r.status_code == 200
    j = r.json()
    assert j["code"] == "BOPP/MetPET/LDPE" and j["format_type"] == "flexible_pouch" and j["layers"]
    assert client.get(f"{V1}/packaging-structures/NOPE/X").status_code == 404


# ---------------------------------------------------------------- recommendations
def test_reco_potato_chips(client):
    r = post(client, commodity_slug="potato-chips")
    assert r.status_code == 200
    j = r.json()
    rec = j["recommendation"]
    assert j["status"] == "ok" and len(j["request_id"]) == 12
    assert rec["code"] == "BOPP/MetPET/LDPE" and rec["format_type"] == "flexible_pouch"
    assert rec["map"]["mode"] == "map_gas_flush"
    assert (rec["map"]["o2_pct"], rec["map"]["co2_pct"], rec["map"]["n2_pct"]) == (0.0, 0.0, 100.0)
    assert rec["map"]["literature_source"]
    assert {"total", "protection", "cost", "sustainability"} <= set(rec["score"])
    assert j["safety_flags"] == []
    assert {"code": "BOPP/MetPET/LDPE", "mode": "vacuum", "rule_id": "R11_CRUSH"} .items() <= next(
        x for x in j["rejected"] if x["rule_id"] == "R11_CRUSH" and x["code"] == "BOPP/MetPET/LDPE").items()
    # Phase 4 citations + Phase 5 deterministic template fallback (offline test fixture)
    assert j["explanation_mode"] == "template_fallback"
    assert j["explanation"] is not None and "BOPP/MetPET/LDPE" in j["explanation"]["summary"]
    assert len(j["citations"]) >= 3
    for c in j["citations"]:
        assert c["source_file"].endswith(".pdf") and c["page_number"] >= 1
        assert c["excerpt"] and 0.0 <= c["relevance_score"] <= 1.0 and c["topic"]


def test_reco_potato_chips_120d_keeps_n2_flush_below_target(client):
    r = post(client, commodity_slug="potato-chips", storage={"shelf_life_days": 120})
    assert r.status_code == 200
    j = r.json()
    rec = j["recommendation"]
    assert rec["code"] == "BOPP/MetPET/LDPE" and rec["map"]["mode"] == "map_gas_flush"
    assert (rec["map"]["o2_pct"], rec["map"]["co2_pct"], rec["map"]["n2_pct"]) == (0.0, 0.0, 100.0)
    assert rec["shelf_life"]["status"] == "below_target"
    assert any("accelerated shelf-life validation required" in w for w in j["warnings"])


def test_reco_degrades_gracefully_without_chroma_index(tmp_path):
    with TestClient(create_app(TEST_DB, chroma_path=tmp_path / "unbuilt_chroma", gemini_api_key="")) as c:
        h = c.get(f"{V1}/health")
        assert h.status_code == 200
        assert h.json()["status"] == "degraded" and h.json()["vector_store"]["status"] == "unavailable"
        r = post(c, commodity_slug="potato-chips")
        assert r.status_code == 200
        j = r.json()
        assert j["status"] == "ok" and j["recommendation"]["code"] == "BOPP/MetPET/LDPE"
        assert j["citations"] == []


def test_reco_by_commodity_id_matches_slug(client):
    cid = client.get(f"{V1}/commodities/potato-chips").json()["id"]
    a = post(client, commodity_id=cid).json()
    b = post(client, commodity_slug="potato-chips").json()
    assert a == b


def test_reco_request_id_is_deterministic(client):
    a = post(client, commodity_slug="fresh-beef")
    b = post(client, commodity_slug="fresh-beef")
    assert a.text == b.text
    c = post(client, commodity_slug="fresh-beef", storage={"shelf_life_days": 14}).json()
    assert c["request_id"] != a.json()["request_id"]


def test_reco_baby_spinach(client):
    j = post(client, commodity_slug="baby-spinach").json()
    rec = j["recommendation"]
    assert j["status"] == "ok" and rec["format_type"] in ("flexible_pouch", "lidding_film")
    assert rec["map"]["mode"] == "emap_breathable"
    assert (rec["map"]["o2_pct"], rec["map"]["co2_pct"], rec["map"]["n2_pct"]) == (5.0, 10.0, 85.0)
    assert rec["map"]["gas_label"] == "equilibrium_target"


def test_reco_whole_milk_uht(client):
    j = post(client, commodity_slug="whole-milk-uht").json()
    rec = j["recommendation"]
    assert rec["code"] == "LDPE/BOARD/LDPE/AL/LDPE-CARTON" and rec["format_type"] == "aseptic_carton"
    assert rec["map"]["mode"] == "aseptic"
    flags = {f["flag"]: f for f in j["safety_flags"]}
    assert flags["LOW_ACID_AMBIENT"]["ph_unverified"] is True


def test_reco_fresh_beef(client):
    j = post(client, commodity_slug="fresh-beef", jurisdiction="FSSAI").json()
    rec = j["recommendation"]
    assert rec["format_type"] == "rigid_tray" or rec["format_type"] == "lidding_film"
    assert (rec["map"]["o2_pct"], rec["map"]["co2_pct"], rec["map"]["n2_pct"]) == (70.0, 30.0, 0.0)
    assert j["safety_flags"] == []
    assert j["versions"]["engine"] and all(a["format_type"] for a in j["alternatives"])


def test_reco_architecture_example_request_shape(client):
    cid = client.get(f"{V1}/commodities/potato-chips").json()["id"]
    r = post(
        client, commodity_id=cid,
        overrides={"fat_pct": 34.0, "physical_state": "solid", "crush_sensitive": True},
        storage={"type": "ambient", "temp_c": 30, "rh_pct": 70, "shelf_life_days": 120},
        transport={"duration_hours": 48, "refrigerated": False, "handling_stress": "high",
                   "temp_min_c": 20, "temp_max_c": 40},
        priorities={"protection": 0.5, "cost": 0.3, "sustainability": 0.2},
        jurisdiction="FSSAI", explain=True,
    )
    assert r.status_code == 200
    j = r.json()
    assert j["status"] in ("ok", "no_feasible_solution")
    assert j["effective_profile"]["max_expected_temp_c"] == 40.0
    assert j["effective_profile"]["field_origins"]["fat_pct"] == "override"


def test_reco_custom_food_without_preset(client):
    j = post(client, custom_food={
        "name": "Roasted nuts mix", "physical_state": "solid", "crush_sensitive": False,
        "fat_pct": 45.0, "water_activity": 0.3, "oxygen_sensitivity": "high",
        "moisture_sensitivity": "high",
    }).json()
    p = j["effective_profile"]
    assert p["is_custom"] is True and p["commodity_slug"] is None and p["physical_state"] == "solid"
    assert p["req_otr_max"] == 10.0 and p["field_origins"]["req_otr_max"] == "derived"
    assert j["status"] == "ok" and j["recommendation"]["format_type"]


def test_reco_custom_food_insufficient_data(client):
    j = post(client, custom_food={"physical_state": "solid", "crush_sensitive": False}).json()
    assert j["status"] == "insufficient_data" and j["recommendation"] is None and j["warnings"]


def test_reco_physical_state_override_drops_pairings(client):
    j = post(client, commodity_slug="potato-chips", overrides={"physical_state": "powder"}).json()
    assert j["effective_profile"]["physical_state_overridden"] is True
    assert any("physical_state overridden" in w for w in j["warnings"])
    for c in j["ranked_candidates"]:
        assert c["evidence_level"] == "inferred" and c["map"]["o2_pct"] is None
    assert any(x["code"] == "LDPE-MONO-30" and x["rule_id"] == "R01_VETO" for x in j["rejected"]) \
        or all(c["code"] != "LDPE-MONO-30" for c in j["ranked_candidates"])


def test_reco_no_feasible_solution_shape(client):
    r = post(
        client, commodity_slug="baby-spinach", storage={"type": "ambient"},
        overrides={"req_otr_min": 1_000_000.0, "req_otr_max": 2_000_000.0,
                   "water_activity": 0.98, "ph_min": 6.0, "ph_max": 6.5},
    )
    assert r.status_code == 200
    j = r.json()
    assert j["status"] == "no_feasible_solution"
    assert j["recommendation"] is None and j["alternatives"] == [] and j["ranked_candidates"] == []
    assert len(j["rejected"]) == 19 or len(j["rejected"]) >= 19
    assert all({"code", "rule_id", "message"} <= set(x) for x in j["rejected"])
    assert "LOW_ACID_AMBIENT" in {f["flag"] for f in j["safety_flags"]}


# ---------------------------------------------------------------- errors / schema
def test_reco_unknown_slug_and_id_404(client):
    r = post(client, commodity_slug="unobtainium")
    assert r.status_code == 404 and r.json()["error"]["code"] == "not_found"
    assert post(client, commodity_id=999999).status_code == 404


@pytest.mark.parametrize("body", [
    {},                                                                      # no source
    {"commodity_slug": "potato-chips", "commodity_id": 1},                   # two sources
    {"commodity_slug": "potato-chips", "storage": {"type": "warm"}},         # bad enum
    {"commodity_slug": "potato-chips", "overrides": {"water_activity": 3}},  # out of range
    {"commodity_slug": "potato-chips", "unknown_field": 1},                  # extra field
    {"commodity_slug": "potato-chips", "jurisdiction": "EU"},                # bad jurisdiction
    {"commodity_slug": "potato-chips", "priorities": {"protection": 0, "cost": 0, "sustainability": 0}},
    {"custom_food": {"physical_state": "solid"}},                            # crush_sensitive missing
    {"commodity_slug": "potato-chips", "transport": {"temp_min_c": 40, "temp_max_c": 20}},
])
def test_reco_invalid_payload_422(client, body):
    r = client.post(f"{V1}/recommendations", json=body)
    assert r.status_code == 422
    e = r.json()["error"]
    assert e["code"] == "validation_error" and e["details"]


def test_reco_inconsistent_effective_inputs_422(client):
    r = post(client, commodity_slug="potato-chips", overrides={"req_otr_min": 50.0, "req_otr_max": 5.0})
    assert r.status_code == 422 and r.json()["error"]["code"] == "validation_error"


def test_openapi_schema(client):
    r = client.get("/openapi.json")
    assert r.status_code == 200
    paths = r.json()["paths"]
    assert {f"{V1}/health", f"{V1}/commodities", f"{V1}/commodities/{{key}}",
            f"{V1}/packaging-structures", f"{V1}/packaging-structures/{{code}}",
            f"{V1}/parse", f"{V1}/recommendations"} <= set(paths)
    assert "post" in paths[f"{V1}/recommendations"]
    assert client.get("/docs").status_code == 200


def test_unknown_route_uses_error_envelope(client):
    r = client.get(f"{V1}/nope")
    assert r.status_code == 404 and r.json()["error"]["code"] == "not_found"
