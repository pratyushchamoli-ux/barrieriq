"""FastAPI application factory (Phases 3–5). Run: python -m uvicorn app.main:app --reload"""
from __future__ import annotations

import inspect
import logging
import pathlib
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import router
from app.core.config import get_settings
from app.core.errors import register_exception_handlers
from app.db import repositories as repo
from app.db.session import make_engine
from app.llm.client import LLMClient, build_llm_client
from app.rag.store import open_collection

log = logging.getLogger("app")


def create_app(
    database_url: str | None = None,
    chroma_path: str | pathlib.Path | None = None,
    *,
    gemini_api_key: str | None = None,
    llm_client: LLMClient | None = None,
) -> FastAPI:
    sig = inspect.signature(get_settings)
    kwargs: dict[str, str | None] = {}
    if "chroma_path" in sig.parameters:
        kwargs["chroma_path"] = None if chroma_path is None else str(chroma_path)
    if "gemini_api_key" in sig.parameters:
        kwargs["gemini_api_key"] = gemini_api_key
    settings = get_settings(database_url, **kwargs)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        app.state.engine = None
        app.state.db_ready = False
        app.state.chroma_client = None
        app.state.chroma_collection = None
        app.state.llm_client = llm_client if llm_client is not None else build_llm_client(settings)

        if settings.database_url:
            engine = make_engine(settings.database_url, connect_timeout=settings.db_connect_timeout)
            app.state.engine = engine
            try:
                from sqlalchemy.orm import Session
                with Session(engine) as s:
                    repo.ping(s)
                app.state.db_ready = True
            except Exception as exc:  # noqa: BLE001 - stay up so /health can report 503
                log.error("Database connectivity check failed at startup: %s", type(exc).__name__)
        else:
            log.error("DATABASE_URL is not set; DB-backed routes will return 503")

        try:
            c_client, c_col = open_collection(settings.chroma_path, create_if_missing=False)
            app.state.chroma_client = c_client
            app.state.chroma_collection = c_col
        except Exception as exc:  # noqa: BLE001 - graceful RAG degradation
            log.warning("Chroma vector store initialization failed (%s); citations disabled", type(exc).__name__)

        try:
            yield
        finally:
            app.state.llm_client = None
            app.state.chroma_collection = None
            app.state.chroma_client = None
            if app.state.engine is not None:
                app.state.engine.dispose()

    app = FastAPI(
        title="Food Packaging Recommender API",
        version="0.5.0",
        description="Deterministic rule-engine recommendations with RAG citations and grounded LLM explanations.",
        lifespan=lifespan,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(settings.cors_origins),
        allow_methods=["GET", "POST", "OPTIONS"],
        allow_headers=["*"],
    )
    register_exception_handlers(app)
    app.include_router(router)
    return app


app = create_app()
