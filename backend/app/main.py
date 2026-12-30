"""FastAPI application factory (Phases 3–5 + Performance & LLM Latency Pass).

Run: python -m uvicorn app.main:app --reload
"""
from __future__ import annotations

import inspect
import logging
import pathlib
from contextlib import asynccontextmanager

import httpx
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from starlette.middleware.gzip import GZipMiddleware

from app.api.routes import router
from app.core.caches import CatalogTTLCache, ThreadSafeLRUCache
from app.core.config import get_settings
from app.core.errors import register_exception_handlers
from app.db import repositories as repo
from app.db.repositories import CatalogSnapshot
from app.db.session import make_engine
from app.engine import load_rules
from app.llm.client import GeminiLLMClient, LLMClient, build_llm_client, build_parse_llm_client
from app.llm.schemas import ExplanationOutput, ParseResponse
from app.rag.models import Citation
from app.rag.store import open_collection, warmup_embedding_function

log = logging.getLogger("app")


def create_app(
    database_url: str | None = None,
    chroma_path: str | pathlib.Path | None = None,
    *,
    gemini_api_key: str | None = None,
    llm_client: LLMClient | None = None,
    catalog_cache_ttl_seconds: float | None = None,
) -> FastAPI:
    sig = inspect.signature(get_settings)
    kwargs: dict[str, object] = {}
    if "chroma_path" in sig.parameters:
        kwargs["chroma_path"] = None if chroma_path is None else str(chroma_path)
    if "gemini_api_key" in sig.parameters:
        kwargs["gemini_api_key"] = gemini_api_key
    if "catalog_cache_ttl_seconds" in sig.parameters and catalog_cache_ttl_seconds is not None:
        kwargs["catalog_cache_ttl_seconds"] = catalog_cache_ttl_seconds
    settings = get_settings(database_url, **kwargs)  # type: ignore[arg-type]

    ttl = getattr(settings, "catalog_cache_ttl_seconds", 300.0)
    rag_max = getattr(settings, "rag_cache_max_size", 256)
    llm_max = getattr(settings, "llm_cache_max_size", 256)
    parse_max = getattr(settings, "parse_cache_max_size", 128)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        app.state.engine = None
        app.state.db_ready = False
        app.state.chroma_client = None
        app.state.chroma_collection = None

        # Persistent shared httpx.Client across all Gemini calls (keeps TLS connections warm)
        llm_http_client = httpx.Client(
            timeout=httpx.Timeout(
                timeout=max(1.0, float(settings.llm_timeout_seconds)),
                connect=5.0,
            ),
            limits=httpx.Limits(
                max_connections=20,
                max_keepalive_connections=10,
                keepalive_expiry=60.0,
            ),
        )
        app.state.llm_http_client = llm_http_client

        if llm_client is not None:
            app.state.llm_client = llm_client
            app.state.parse_llm_client = llm_client
        else:
            main_llm = build_llm_client(settings, httpx_client=llm_http_client)
            parse_llm = build_parse_llm_client(settings, httpx_client=llm_http_client)
            for candidate in (main_llm, parse_llm):
                if isinstance(candidate, GeminiLLMClient) and candidate.is_configured:
                    candidate._get_sdk_client()
            app.state.llm_client = main_llm
            app.state.parse_llm_client = parse_llm

        app.state.catalog_cache = CatalogTTLCache[CatalogSnapshot](ttl_seconds=ttl)
        app.state.rag_cache = ThreadSafeLRUCache[tuple[str, int], list[Citation]](max_size=rag_max)
        app.state.llm_cache = ThreadSafeLRUCache[tuple[str, str], ExplanationOutput](max_size=llm_max)
        app.state.parse_cache = ThreadSafeLRUCache[tuple[str, str], ParseResponse](max_size=parse_max)

        if settings.database_url:
            engine = make_engine(settings.database_url, connect_timeout=settings.db_connect_timeout)
            app.state.engine = engine
            try:
                from sqlalchemy.orm import Session
                data_ver = str(load_rules()["versions"]["data"])
                with Session(engine) as s:
                    repo.ping(s)
                    snapshot = repo.load_catalog_snapshot(s, data_version=data_ver)
                app.state.catalog_cache.prime(snapshot)
                app.state.db_ready = True
            except Exception as exc:  # noqa: BLE001 - leave catalog_cache empty so DB routes return 503
                log.error("Database connectivity check failed at startup: %s", type(exc).__name__)
        else:
            log.error("DATABASE_URL is not set; DB-backed routes will return 503")

        try:
            c_client, c_col = open_collection(settings.chroma_path, create_if_missing=False)
            app.state.chroma_client = c_client
            app.state.chroma_collection = c_col
            if c_col is not None:
                try:
                    warmup_embedding_function(c_col)
                except Exception as wexc:  # noqa: BLE001
                    log.warning("Chroma ONNX embedding warmup skipped (%s)", type(wexc).__name__)
        except Exception as exc:  # noqa: BLE001 - graceful RAG degradation
            log.warning("Chroma vector store initialization failed (%s); citations disabled", type(exc).__name__)

        try:
            yield
        finally:
            app.state.catalog_cache.invalidate()
            app.state.rag_cache.invalidate()
            app.state.llm_cache.invalidate()
            app.state.parse_cache.invalidate()
            app.state.parse_llm_client = None
            app.state.llm_client = None
            if app.state.llm_http_client is not None:
                app.state.llm_http_client.close()
                app.state.llm_http_client = None
            app.state.chroma_collection = None
            app.state.chroma_client = None
            if app.state.engine is not None:
                app.state.engine.dispose()

    app = FastAPI(
        title="Food Packaging Recommender API",
        version="0.6.0",
        description="Deterministic rule-engine recommendations with RAG citations and grounded LLM explanations.",
        lifespan=lifespan,
    )
    # Add GZipMiddleware BEFORE CORSMiddleware so CORSMiddleware wraps outermost (LIFO middleware stack)
    app.add_middleware(GZipMiddleware, minimum_size=500, compresslevel=6)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(settings.cors_origins),
        allow_methods=["GET", "POST", "OPTIONS"],
        allow_headers=["*"],
        expose_headers=["Server-Timing"],
    )
    register_exception_handlers(app)
    app.include_router(router)
    return app


app = create_app()
