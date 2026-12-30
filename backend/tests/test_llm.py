"""Phase 5 tests: LLM client, grounded explainer, verifier, template fallback, and POST /parse."""
from __future__ import annotations

import os
import pathlib
from typing import Any

import pytest
from fastapi.testclient import TestClient

try:
    from dotenv import load_dotenv
    load_dotenv(pathlib.Path(__file__).resolve().parents[2] / ".env")
except Exception:  # noqa: BLE001
    pass

from app.db.repositories import load_catalog_from_csv
from app.engine import EngineRequest, run_engine
from app.llm import (
    ExplanationOutput,
    GeminiLLMClient,
    LLMExtractedParse,
    LLMNotConfiguredError,
    LLMProviderError,
    LLMTimeoutError,
    ParseRequest,
    generate_explanation,
    parse_food_description,
    verify_explanation,
)
from app.main import create_app
from app.rag import DEFAULT_CHROMA_DIR, open_collection, retrieve_citations

TEST_DB = os.environ.get("TEST_DATABASE_URL")
LIVE_ENABLED = os.environ.get("RUN_LIVE_LLM_TESTS") == "1" and bool(os.environ.get("GEMINI_API_KEY"))
V1 = "/api/v1"


class FakeLLMClient:
    """Deterministic fake `LLMClient` for unit & API resilience tests (zero network)."""

    def __init__(
        self,
        response: Any = None,
        *,
        exc: Exception | None = None,
        configured: bool = True,
    ) -> None:
        self._response = response
        self._exc = exc
        self._configured = configured
        self.calls: int = 0

    @property
    def is_configured(self) -> bool:
        return self._configured

    @property
    def provider_name(self) -> str:
        return "gemini"

    @property
    def model_name(self) -> str:
        return "fake-gemini-model"

    def generate_structured(self, *, system_prompt: str, user_prompt: str, schema: type, temperature: float = 0.1):
        self.calls += 1
        if not self._configured:
            raise LLMNotConfiguredError("Not configured")
        if self._exc is not None:
            raise self._exc
        if callable(self._response):
            return self._response(schema, user_prompt)
        return self._response


@pytest.fixture(scope="module")
def csv_catalog():
    return load_catalog_from_csv()


@pytest.fixture(scope="module")
def chips_bundle(csv_catalog):
    _, col = open_collection(DEFAULT_CHROMA_DIR, create_if_missing=False)
    res = run_engine(EngineRequest(commodity_slug="potato-chips"), csv_catalog)
    cits = retrieve_citations(res, col)
    return res, cits


# ---------------------------------------------------------------- client guardrails
def test_gemini_client_rejects_latest_alias_and_handles_missing_key():
    with pytest.raises(ValueError, match="floating alias"):
        GeminiLLMClient(api_key="dummy", model="gemini-pro-latest")

    unconf = GeminiLLMClient(api_key="", model="gemini-4-hydrogen")
    assert unconf.is_configured is False
    with pytest.raises(LLMNotConfiguredError):
        unconf.generate_structured(system_prompt="s", user_prompt="u", schema=ExplanationOutput)


# ---------------------------------------------------------------- explainer & verifier unit tests
def test_explainer_happy_path_llm_grounded(chips_bundle):
    res, cits = chips_bundle
    valid_cid = cits[0].chunk_id
    fake_out = ExplanationOutput(
        summary="BOPP/MetPET/LDPE flexible_pouch is selected for Potato chips (crisps) with score 49.52.",
        barrier_rationale="BOPP/MetPET/LDPE provides OTR 1.5 cm³/(m²·day·atm) (<= 10) and WVTR 0.5 g/(m²·day) (<= 3.0) with full light barrier.",
        map_rationale="Uses map_gas_flush with 100% N2 (0% O2, 0% CO2) to prevent lipid oxidation while cushioning crisps; vacuum was vetoed by R11_CRUSH.",
        safety_notes=["Polymer-class FSSAI compliance verified; obtain converter CoC."],
        tradeoffs_vs_alternatives=["PET/Al/CPP offers maximum barrier protection at higher cost tier."],
        cited_chunk_ids=[valid_cid, valid_cid],  # duplicate should be deduplicated
    )
    fake = FakeLLMClient(fake_out)
    mode, exp = generate_explanation(res, cits, fake, explain=True)
    assert fake.calls == 1
    assert mode == "llm_grounded"
    assert exp is not None and exp.cited_chunk_ids == [valid_cid]


def test_verifier_rejects_fabricated_chunk_id_and_downgrades(chips_bundle):
    res, cits = chips_bundle
    bad_out = ExplanationOutput(
        summary="BOPP/MetPET/LDPE is recommended for potato chips.",
        barrier_rationale="BOPP/MetPET/LDPE meets OTR and WVTR targets.",
        map_rationale="Flushed with 100% N2 gas cushion.",
        safety_notes=[],
        tradeoffs_vs_alternatives=[],
        cited_chunk_ids=["invented_chunk_id_does_not_exist"],
    )
    v = verify_explanation(bad_out, res, cits)
    assert not v.ok and any("cited_chunk_ids" in e for e in v.errors)

    mode, exp = generate_explanation(res, cits, FakeLLMClient(bad_out), explain=True)
    assert mode == "template_fallback"
    assert all(cid in {c.chunk_id for c in cits} for cid in exp.cited_chunk_ids)


def test_verifier_rejects_contradicted_structure_and_downgrades(chips_bundle):
    res, cits = chips_bundle
    # Recommends rejected LDPE-MONO-30 instead of BOPP/MetPET/LDPE
    bad_out = ExplanationOutput(
        summary="LDPE-MONO-30 is the optimal primary pouch for Potato chips.",
        barrier_rationale="LDPE-MONO-30 provides low cost packaging.",
        map_rationale="Uses 100% N2 gas flush.",
        cited_chunk_ids=[cits[0].chunk_id],
    )
    v = verify_explanation(bad_out, res, cits)
    assert not v.ok
    mode, exp = generate_explanation(res, cits, FakeLLMClient(bad_out), explain=True)
    assert mode == "template_fallback"
    assert "BOPP/MetPET/LDPE" in exp.summary


def test_verifier_rejects_contradicted_map_gas_mix_and_vacuum_endorsement(chips_bundle):
    res, cits = chips_bundle
    # States 70% O2 / 30% CO2 instead of locked 0% O2 / 0% CO2 / 100% N2
    bad_gas = ExplanationOutput(
        summary="BOPP/MetPET/LDPE is recommended for Potato chips.",
        barrier_rationale="BOPP/MetPET/LDPE meets OTR <= 10 and WVTR <= 3.",
        map_rationale="Packaged under map_gas_flush with 70% O2 and 30% CO2.",
        cited_chunk_ids=[cits[0].chunk_id],
    )
    v1 = verify_explanation(bad_gas, res, cits)
    assert not v1.ok and any("Contradicted" in e for e in v1.errors)
    mode1, _ = generate_explanation(res, cits, FakeLLMClient(bad_gas), explain=True)
    assert mode1 == "template_fallback"

    # Endorses vacuum positively on crush-sensitive chips
    bad_vac = ExplanationOutput(
        summary="BOPP/MetPET/LDPE is recommended for Potato chips.",
        barrier_rationale="BOPP/MetPET/LDPE meets barrier limits.",
        map_rationale="Use tight vacuum packaging to remove headspace oxygen completely.",
        cited_chunk_ids=[cits[0].chunk_id],
    )
    v2 = verify_explanation(bad_vac, res, cits)
    assert not v2.ok and any("vacuum" in e.lower() for e in v2.errors)


def test_verifier_requires_safety_notes_when_safety_flags_active(csv_catalog):
    res = run_engine(EngineRequest(commodity_slug="whole-milk-uht"), csv_catalog)
    assert res.safety_flags  # LOW_ACID_AMBIENT active
    missing_safety = ExplanationOutput(
        summary="LDPE/BOARD/LDPE/AL/LDPE-CARTON is recommended for UHT milk.",
        barrier_rationale="LDPE/BOARD/LDPE/AL/LDPE-CARTON provides full light and oxygen barrier.",
        map_rationale="Aseptic filling in sterile carton.",
        safety_notes=[],  # omitted active LOW_ACID_AMBIENT!
        cited_chunk_ids=[],
    )
    v = verify_explanation(missing_safety, res, [])
    assert not v.ok and any("safety_notes" in e for e in v.errors)


def test_explain_false_skips_llm_completely(chips_bundle):
    res, cits = chips_bundle
    fake = FakeLLMClient(exc=AssertionError("Should never be called"))
    mode, exp = generate_explanation(res, cits, fake, explain=False)
    assert mode == "none" and exp is None and fake.calls == 0


# ---------------------------------------------------------------- parser unit tests (no-invention)
def test_parser_custom_food_strips_fabricated_lab_numbers(csv_catalog):
    # Even if LLM tries to hallucinate req_otr_max / req_wvtr_max / water_activity / ph_min,
    # _sanitize_lab_fields strips them to None because the user text didn't state numbers for them!
    hallucinating_parse = LLMExtractedParse(
        matched_commodity_slug=None,
        food_name="Crispy fried banana chips",
        category="snack",
        physical_state="solid",
        crush_sensitive=True,
        oxygen_sensitivity="high",
        moisture_sensitivity="high",
        light_sensitivity="high",
        water_activity=0.28,    # fabricated!
        fat_pct=32.0,           # fabricated!
        ph_min=5.6,             # fabricated!
        req_otr_max=5.0,        # fabricated!
        req_wvtr_max=1.5,       # fabricated!
        storage_type="ambient",
        shelf_life_days=180,
        jurisdiction="FSSAI",
        assumptions=["Converted 6 months to 180 days"],
    )
    req = ParseRequest(
        text="crispy fried banana chips needing 6 months shelf life in India, sensitive to moisture and crushing"
    )
    parsed = parse_food_description(req, csv_catalog, FakeLLMClient(hallucinating_parse))
    assert parsed.matched_preset is False and parsed.commodity_slug is None
    cf = parsed.custom_food
    assert cf is not None
    assert cf.physical_state == "solid" and cf.crush_sensitive is True
    assert cf.moisture_sensitivity == "high" and cf.oxygen_sensitivity == "high"
    # All unstated lab values forced to None!
    assert cf.req_otr_max is None and cf.req_otr_min is None and cf.req_wvtr_max is None
    assert cf.water_activity is None and cf.ph_min is None and cf.fat_pct is None
    assert parsed.storage.shelf_life_days == 180 and parsed.jurisdiction == "FSSAI"


def test_parser_preserves_explicitly_stated_lab_numbers(csv_catalog):
    explicit_parse = LLMExtractedParse(
        matched_commodity_slug=None,
        food_name="Specialty spice powder",
        physical_state="powder",
        crush_sensitive=False,
        water_activity=0.35,
        req_otr_max=2.0,
        req_wvtr_max=1.0,
    )
    req = ParseRequest(
        text="Specialty spice powder with water activity 0.35, OTR < 2.0 cc/m2/day, WVTR < 1.0 g/m2/day"
    )
    parsed = parse_food_description(req, csv_catalog, FakeLLMClient(explicit_parse))
    cf = parsed.custom_food
    assert cf.water_activity == 0.35 and cf.req_otr_max == 2.0 and cf.req_wvtr_max == 1.0


def test_parser_preset_match_and_invalid_slug_guard(csv_catalog):
    preset_parse = LLMExtractedParse(
        matched_commodity_slug="potato-chips",
        crush_sensitive=True,
        handling_stress="high",
        shelf_life_days=90,
    )
    p1 = parse_food_description(
        ParseRequest(text="Salted potato chips trucked on rough roads for 90 days"),
        csv_catalog,
        FakeLLMClient(preset_parse),
    )
    assert p1.matched_preset is True and p1.commodity_slug == "potato-chips" and p1.custom_food is None
    assert p1.transport.handling_stress == "high"

    # Unknown slug invented by LLM is safely converted to custom_food instead of 404ing downstream
    invented_slug = LLMExtractedParse(
        matched_commodity_slug="banana-chips-invented",
        food_name="Banana chips",
        physical_state="solid",
        crush_sensitive=True,
        oxygen_sensitivity="high",
    )
    p2 = parse_food_description(
        ParseRequest(text="Fried banana chips"),
        csv_catalog,
        FakeLLMClient(invented_slug),
    )
    assert p2.matched_preset is False and p2.commodity_slug is None and p2.custom_food is not None


# ---------------------------------------------------------------- FastAPI integration tests
@pytest.mark.skipif(not TEST_DB, reason="TEST_DATABASE_URL not set")
def test_api_recommendations_resilience_and_explain_modes():
    # 1. Missing API key -> 200 OK + template_fallback
    with TestClient(create_app(TEST_DB, gemini_api_key="")) as c:
        r = c.post(f"{V1}/recommendations", json={"commodity_slug": "potato-chips"})
        assert r.status_code == 200
        j = r.json()
        assert j["explanation_mode"] == "template_fallback"
        assert "BOPP/MetPET/LDPE" in j["explanation"]["summary"]

    # 2. Timeout -> 200 OK + template_fallback (never 500!)
    timeout_llm = FakeLLMClient(exc=LLMTimeoutError("timed out after 25s"))
    with TestClient(create_app(TEST_DB, llm_client=timeout_llm)) as c:
        r = c.post(f"{V1}/recommendations", json={"commodity_slug": "potato-chips"})
        assert r.status_code == 200 and r.json()["explanation_mode"] == "template_fallback"

    # 3. Upstream provider error -> 200 OK + template_fallback
    err_llm = FakeLLMClient(exc=LLMProviderError("503 upstream"))
    with TestClient(create_app(TEST_DB, llm_client=err_llm)) as c:
        r = c.post(f"{V1}/recommendations", json={"commodity_slug": "potato-chips"})
        assert r.status_code == 200 and r.json()["explanation_mode"] == "template_fallback"

    # 4. explain=false -> explanation_mode="none", explanation=None, zero LLM calls
    spy_llm = FakeLLMClient(exc=AssertionError("LLM must not be called when explain=false"))
    with TestClient(create_app(TEST_DB, llm_client=spy_llm)) as c:
        r = c.post(f"{V1}/recommendations", json={"commodity_slug": "potato-chips", "explain": False})
        assert r.status_code == 200
        j = r.json()
        assert j["explanation_mode"] == "none" and j["explanation"] is None
        assert spy_llm.calls == 0

    # 5. Grounded mocked LLM -> explanation_mode="llm_grounded" + /health llm=="ok"
    def _valid_builder(schema, _prompt):
        return schema(
            summary="BOPP/MetPET/LDPE is the primary recommendation for Potato chips (crisps).",
            barrier_rationale="BOPP/MetPET/LDPE meets OTR <= 10 and WVTR <= 3 with full light barrier.",
            map_rationale="Uses map_gas_flush with 100% N2; vacuum was rejected via R11_CRUSH.",
            safety_notes=["Verify FSSAI converter CoC."],
            tradeoffs_vs_alternatives=["PET/Al/CPP provides higher barrier at greater cost."],
            cited_chunk_ids=[],
        )

    good_llm = FakeLLMClient(_valid_builder)
    with TestClient(create_app(TEST_DB, llm_client=good_llm)) as c:
        h = c.get(f"{V1}/health").json()
        assert h["llm"]["status"] == "ok"
        r = c.post(f"{V1}/recommendations", json={"commodity_slug": "potato-chips"})
        assert r.status_code == 200
        j = r.json()
        assert j["explanation_mode"] == "llm_grounded"
        assert j["recommendation"]["code"] == "BOPP/MetPET/LDPE"


@pytest.mark.skipif(not TEST_DB, reason="TEST_DATABASE_URL not set")
def test_api_parse_endpoint_mocked_and_503_unconfigured():
    # Unconfigured -> 503 standard error envelope
    with TestClient(create_app(TEST_DB, gemini_api_key="")) as c:
        r = c.post(f"{V1}/parse", json={"text": "crispy banana chips in India"})
        assert r.status_code == 503
        assert r.json()["error"]["code"] == "llm_unavailable"

    # Mocked custom food -> feeds directly into POST /recommendations!
    mock_extract = LLMExtractedParse(
        matched_commodity_slug=None,
        food_name="Banana chips",
        category="snack",
        physical_state="solid",
        crush_sensitive=True,
        oxygen_sensitivity="high",
        moisture_sensitivity="high",
        light_sensitivity="high",
        storage_type="ambient",
        shelf_life_days=180,
        jurisdiction="FSSAI",
        assumptions=["6 months = 180 days"],
    )
    with TestClient(create_app(TEST_DB, llm_client=FakeLLMClient(mock_extract))) as c:
        pr = c.post(
            f"{V1}/parse",
            json={"text": "crispy fried banana chips needing 6 months shelf life in India, sensitive to moisture and crushing"},
        )
        assert pr.status_code == 200
        pj = pr.json()
        assert pj["matched_preset"] is False and pj["custom_food"]["crush_sensitive"] is True
        assert pj["custom_food"]["req_otr_max"] is None

        # Round-trip parsed payload straight into POST /recommendations!
        rec_r = c.post(
            f"{V1}/recommendations",
            json={
                "custom_food": pj["custom_food"],
                "storage": pj["storage"],
                "transport": pj["transport"],
                "jurisdiction": pj["jurisdiction"],
                "explain": False,
            },
        )
        assert rec_r.status_code == 200 and rec_r.json()["status"] == "ok"


# ---------------------------------------------------------------- optional live Gemini smoke test
@pytest.mark.skipif(
    not (TEST_DB and LIVE_ENABLED),
    reason="Set RUN_LIVE_LLM_TESTS=1, GEMINI_API_KEY, and TEST_DATABASE_URL for live Gemini smoke test",
)
def test_live_gemini_end_to_end_smoke():
    with TestClient(create_app(TEST_DB)) as c:
        rec = c.post(f"{V1}/recommendations", json={"commodity_slug": "potato-chips"})
        assert rec.status_code == 200
        rj = rec.json()
        assert rj["status"] == "ok" and rj["recommendation"]["code"] == "BOPP/MetPET/LDPE"
        assert rj["explanation_mode"] == "llm_grounded"
        valid_ids = {x["chunk_id"] for x in rj["citations"]}
        assert set(rj["explanation"]["cited_chunk_ids"]) <= valid_ids

        pr = c.post(
            f"{V1}/parse",
            json={"text": "crispy fried banana chips needing 6 months shelf life in India, sensitive to moisture and crushing"},
        )
        assert pr.status_code == 200
        pj = pr.json()
        assert pj["jurisdiction"] == "FSSAI"
        assert pj["custom_food"]["req_otr_max"] is None
