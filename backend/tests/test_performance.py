"""Performance optimization tests: GZip, Server-Timing, TTL catalog cache, RAG/LLM LRU caches, and batched ONNX."""
from __future__ import annotations

import os
import pathlib
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import event

try:
    from dotenv import load_dotenv
    load_dotenv(pathlib.Path(__file__).resolve().parents[2] / ".env")
except Exception:  # noqa: BLE001
    pass

from app.db.repositories import load_catalog_from_csv
from app.engine import EngineRequest, run_engine
from app.llm import ExplanationOutput, GeminiLLMClient, LLMExtractedParse, LLMProviderError
from app.llm.explainer import _build_explainer_user_prompt
from app.main import create_app
from app.rag import DEFAULT_CHROMA_DIR, open_collection, retrieve_citations
from app.rag.models import Citation

TEST_DB = os.environ.get("TEST_DATABASE_URL")
V1 = "/api/v1"


class ToggleFakeLLM:
    """Fake LLM that can fail on demand to verify template_fallback is NEVER cached."""

    def __init__(self) -> None:
        self.fail_next: bool = False
        self.calls: int = 0

    @property
    def is_configured(self) -> bool:
        return True

    @property
    def provider_name(self) -> str:
        return "gemini"

    @property
    def model_name(self) -> str:
        return "fake-perf-gemini"

    def generate_structured(self, *, system_prompt: str, user_prompt: str, schema: type, temperature: float = 0.1):
        self.calls += 1
        if self.fail_next:
            raise LLMProviderError("simulated transient 503")
        if schema is LLMExtractedParse:
            return LLMExtractedParse(
                matched_commodity_slug="whole-milk-uht",
                food_name="UHT whole milk",
                storage_type="ambient",
                shelf_life_days=180,
                jurisdiction="FSSAI",
                assumptions=["Matched UHT whole milk preset"],
                missing_fields=[],
                unmapped_notes=[],
            )
        return ExplanationOutput(
            summary="BOPP/MetPET/LDPE flexible_pouch is selected for Potato chips (crisps).",
            barrier_rationale="BOPP/MetPET/LDPE achieves OTR 5.0 <= 10.0 and WVTR 2.0 <= 3.0.",
            map_rationale="Uses map_gas_flush with 100% N2; vacuum was vetoed by R11_CRUSH.",
            safety_notes=["Confirm FSSAI converter CoC."],
            tradeoffs_vs_alternatives=["PET/Al/CPP offers maximum protection at higher cost."],
            cited_chunk_ids=[],
        )


# ---------------------------------------------------------------- pure batched RAG unit test (offline)
def test_batched_retriever_single_onnx_pass_and_grouped_where_queries():
    csv_catalog = load_catalog_from_csv()
    _, real_col = open_collection(DEFAULT_CHROMA_DIR, create_if_missing=False)
    assert real_col is not None

    # Use whole-milk-uht: has 4 aspect specs where map_atmosphere (aseptic) and food_safety
    # BOTH use where={"topic_safety": True}, so 4 specs must group into 3 Chroma queries
    # and 1 single batched ONNX embedding call!
    res = run_engine(EngineRequest(commodity_slug="whole-milk-uht"), csv_catalog)

    embed_batches: list[int] = []
    query_calls: list[int] = []
    real_ef = real_col._embedding_function

    class SpyCollection:
        def __init__(self, inner: Any) -> None:
            self._inner = inner

        def _embedding_function(self, docs: list[str]):
            embed_batches.append(len(docs))
            return real_ef(docs)

        def query(self, **kwargs: Any):
            q_embs = kwargs.get("query_embeddings") or []
            query_calls.append(len(q_embs))
            return self._inner.query(**kwargs)

    spy = SpyCollection(real_col)
    citations = retrieve_citations(res, spy)

    assert embed_batches == [4], f"Expected 1 batched ONNX pass of 4 queries, got {embed_batches}"
    assert len(query_calls) == 3 and sorted(query_calls) == [1, 1, 2], (
        f"Expected 4 queries grouped by where into [1, 1, 2], got {query_calls}"
    )
    topics = {c.topic for c in citations}
    assert {"map_atmosphere", "food_safety", "material_barrier", "regulation"} <= topics


# ---------------------------------------------------------------- DB + FastAPI performance & cache tests
@pytest.mark.skipif(not TEST_DB, reason="TEST_DATABASE_URL not set")
def test_gzip_compression_cors_expose_and_server_timing():
    app = create_app(TEST_DB, gemini_api_key="")
    with TestClient(app) as c:
        # Raw uncompressed ASGI response check vs GZip-negotiated response via raw ASGI / headers
        r = c.post(
            f"{V1}/recommendations",
            json={"commodity_slug": "potato-chips"},
            headers={"Accept-Encoding": "gzip"},
        )
        assert r.status_code == 200
        assert r.headers.get("content-encoding") == "gzip"

        st = r.headers.get("server-timing", "")
        for token in ("catalog;dur=", "engine;dur=", "rag;dur=", "llm;dur=", "total;dur="):
            assert token in st, f"Missing {token!r} in Server-Timing: {st}"

        # CORS preflight / actual request exposes Server-Timing to browser fetch()
        cors_r = c.get(
            f"{V1}/commodities",
            headers={"Origin": "http://localhost:5173"},
        )
        assert cors_r.status_code == 200
        exposed = cors_r.headers.get("access-control-expose-headers", "")
        assert "Server-Timing" in exposed


@pytest.mark.skipif(not TEST_DB, reason="TEST_DATABASE_URL not set")
def test_catalog_cache_eliminates_db_queries_and_sets_etag_while_health_pings_db():
    app = create_app(TEST_DB, gemini_api_key="")
    with TestClient(app) as c:
        sql_statements: list[str] = []

        def _on_execute(_conn, _cursor, statement, _params, _ctx, _many):
            sql_statements.append(statement)

        event.listen(app.state.engine, "before_cursor_execute", _on_execute)
        try:
            # Startup primed catalog_cache -> all catalog GETs and /recommendations make ZERO SQL queries
            r1 = c.get(f"{V1}/commodities")
            r2 = c.get(f"{V1}/commodities/potato-chips")
            r3 = c.get(f"{V1}/packaging-structures")
            r4 = c.get(f"{V1}/packaging-structures/BOPP/MetPET/LDPE")
            r5 = c.post(f"{V1}/recommendations", json={"commodity_slug": "potato-chips", "explain": False})

            for resp in (r1, r2, r3, r4):
                assert resp.status_code == 200
                assert resp.headers.get("cache-control") == "public, max-age=300"
                assert resp.headers.get("etag", "").startswith('"d1.0-')
                assert 'catalog;dur=' in resp.headers.get("server-timing", "")

            assert r5.status_code == 200
            assert 'desc="hit"' in r5.headers["server-timing"]
            assert sql_statements == [], f"Expected 0 SQL queries on warm catalog cache, got {sql_statements}"

            # /api/v1/health MUST bypass catalog_cache and execute SELECT 1 directly
            h = c.get(f"{V1}/health")
            assert h.status_code == 200
            assert any("SELECT 1" in s for s in sql_statements)

            # Invalidate helper forces fresh DB reload on next request, then caches again
            sql_statements.clear()
            app.state.catalog_cache.invalidate()
            miss_r = c.get(f"{V1}/commodities")
            assert miss_r.status_code == 200
            assert 'catalog;dur=' in miss_r.headers["server-timing"] and 'desc="miss"' in miss_r.headers["server-timing"]
            assert len(sql_statements) >= 3

            sql_statements.clear()
            hit_r = c.get(f"{V1}/commodities")
            assert hit_r.status_code == 200
            assert 'desc="hit"' in hit_r.headers["server-timing"]
            assert sql_statements == []
        finally:
            event.remove(app.state.engine, "before_cursor_execute", _on_execute)


@pytest.mark.skipif(not TEST_DB, reason="TEST_DATABASE_URL not set")
def test_rag_and_llm_lru_caches_never_cache_template_fallback_or_unindexed_rag(tmp_path: pathlib.Path):
    # 1. Unindexed Chroma must NEVER cache degraded `[]`
    with TestClient(create_app(TEST_DB, chroma_path=tmp_path / "empty_chroma", gemini_api_key="")) as c_unidx:
        r = c_unidx.post(f"{V1}/recommendations", json={"commodity_slug": "potato-chips", "explain": False})
        assert r.status_code == 200 and r.json()["citations"] == []
        assert len(c_unidx.app.state.rag_cache) == 0

    # 2. Healthy Chroma + ToggleFakeLLM: template_fallback is NEVER cached; llm_grounded IS cached
    fake_llm = ToggleFakeLLM()
    fake_llm.fail_next = True
    with TestClient(create_app(TEST_DB, llm_client=fake_llm)) as c:
        # First call: LLM errors -> template_fallback (must NOT enter llm_cache; RAG miss -> enters rag_cache)
        r_fb = c.post(f"{V1}/recommendations", json={"commodity_slug": "potato-chips", "explain": True})
        assert r_fb.status_code == 200
        assert r_fb.json()["explanation_mode"] == "template_fallback"
        assert fake_llm.calls == 1
        assert len(c.app.state.llm_cache) == 0
        assert len(c.app.state.rag_cache) == 1
        assert 'rag;dur=' in r_fb.headers["server-timing"] and 'llm;dur=' in r_fb.headers["server-timing"]

        # Second call: LLM recovers -> must call LLM (not stuck on fallback!), verify, and cache llm_grounded
        fake_llm.fail_next = False
        r_ok = c.post(f"{V1}/recommendations", json={"commodity_slug": "potato-chips", "explain": True})
        assert r_ok.status_code == 200
        assert r_ok.json()["explanation_mode"] == "llm_grounded"
        assert fake_llm.calls == 2
        assert len(c.app.state.llm_cache) == 1
        st_ok = r_ok.headers["server-timing"]
        assert 'rag;dur=' in st_ok and 'desc="hit"' in st_ok

        # Third call: BOTH RAG and LLM hit LRU cache -> fake_llm.calls stays 2!
        r_cached = c.post(f"{V1}/recommendations", json={"commodity_slug": "potato-chips", "explain": True})
        assert r_cached.status_code == 200
        assert r_cached.json()["explanation_mode"] == "llm_grounded"
        assert fake_llm.calls == 2
        st_cached = r_cached.headers["server-timing"]
        assert st_cached.count('desc="hit"') == 3  # catalog, rag, and llm all hit!


def test_gemini_thinking_budget_persistent_httpx_and_compact_explainer_prompt():
    import httpx

    shared_http = httpx.Client(timeout=15.0)
    try:
        g_modern = GeminiLLMClient(
            api_key="test-key",
            model="gemini-4-hydrogen",
            thinking_budget=0,
            httpx_client=shared_http,
        )
        cfg_modern = g_modern._build_generate_config(
            system_prompt="sys", schema=ExplanationOutput, temperature=0.1,
        )
        assert cfg_modern.thinking_config is not None
        assert cfg_modern.thinking_config.thinking_budget == 0
        assert g_modern._get_sdk_client()._api_client._httpx_client is shared_http

        g_legacy = GeminiLLMClient(
            api_key="test-key",
            model="gemini-2.0-flash",
            thinking_budget=0,
            httpx_client=shared_http,
        )
        cfg_legacy = g_legacy._build_generate_config(
            system_prompt="sys", schema=ExplanationOutput, temperature=0.0,
        )
        assert cfg_legacy.thinking_config is None
    finally:
        shared_http.close()

    # Verify explainer prompt trims oversized excerpts cleanly while preserving chunk_ids
    csv_catalog = load_catalog_from_csv()
    res = run_engine(EngineRequest(commodity_slug="potato-chips"), csv_catalog)
    long_cit = Citation(
        chunk_id="test_long_chunk_p01_c00",
        source_file="Test_Manual.pdf",
        page_number=1,
        doc_type="pdf_manual",
        title="Section 1",
        excerpt="A" * 1200,
        relevance_score=0.91,
        topic="material_barrier",
    )
    prompt = _build_explainer_user_prompt(res, [long_cit])
    assert "test_long_chunk_p01_c00" in prompt
    assert ("A" * 700) not in prompt


@pytest.mark.skipif(not TEST_DB, reason="TEST_DATABASE_URL not set")
def test_parse_lru_cache_and_server_timing_never_caches_503():
    fake_llm = ToggleFakeLLM()
    fake_llm.fail_next = True
    with TestClient(create_app(TEST_DB, llm_client=fake_llm)) as c:
        # 1. Transient 503 must NOT enter parse_cache
        r_err = c.post(f"{V1}/parse", json={"text": "Ambient UHT whole milk in India"})
        assert r_err.status_code == 503
        assert fake_llm.calls == 1
        assert len(c.app.state.parse_cache) == 0

        # 2. Recovery -> live miss enters parse_cache and emits Server-Timing llm;desc="miss"
        fake_llm.fail_next = False
        r_miss = c.post(f"{V1}/parse", json={"text": "Ambient UHT whole milk in India"})
        assert r_miss.status_code == 200
        assert r_miss.json()["commodity_slug"] == "whole-milk-uht"
        assert fake_llm.calls == 2
        assert len(c.app.state.parse_cache) == 1
        st_miss = r_miss.headers.get("server-timing", "")
        assert 'llm;dur=' in st_miss and 'desc="miss"' in st_miss

        # 3. Repeat call with different casing/whitespace -> cache hit, 0 extra LLM calls!
        r_hit = c.post(f"{V1}/parse", json={"text": "  ambient UHT WHOLE milk in india  "})
        assert r_hit.status_code == 200
        assert r_hit.json()["commodity_slug"] == "whole-milk-uht"
        assert fake_llm.calls == 2
        st_hit = r_hit.headers.get("server-timing", "")
        assert 'llm;dur=' in st_hit and 'desc="hit"' in st_hit
