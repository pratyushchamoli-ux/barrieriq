"""Environment-driven settings (.env at repo root)."""
from __future__ import annotations

import os
import pathlib
from dataclasses import dataclass

DEFAULT_CORS = "http://localhost:5173,http://127.0.0.1:5173"
DEFAULT_LLM_PROVIDER = "gemini"
DEFAULT_LLM_MODEL = "gemini-4-hydrogen"


@dataclass(frozen=True)
class Settings:
    database_url: str | None
    cors_origins: tuple[str, ...]
    db_connect_timeout: float = 10.0
    chroma_path: str | None = None
    llm_provider: str = DEFAULT_LLM_PROVIDER
    llm_model: str = DEFAULT_LLM_MODEL
    llm_parse_model: str | None = None
    llm_thinking_budget: int = 0
    gemini_api_key: str | None = None
    llm_timeout_seconds: float = 20.0
    catalog_cache_ttl_seconds: float = 300.0
    rag_cache_max_size: int = 256
    llm_cache_max_size: int = 256
    parse_cache_max_size: int = 128


def get_settings(
    database_url: str | None = None,
    chroma_path: str | None = None,
    gemini_api_key: str | None = None,
    catalog_cache_ttl_seconds: float | None = None,
) -> Settings:
    try:
        from dotenv import load_dotenv
        load_dotenv(pathlib.Path(__file__).resolve().parents[3] / ".env")
    except Exception:  # noqa: BLE001
        pass
    origins = tuple(o.strip() for o in os.environ.get("CORS_ORIGINS", DEFAULT_CORS).split(",") if o.strip())

    if gemini_api_key is not None:
        resolved_key = gemini_api_key.strip() or None
    else:
        raw_key = (os.environ.get("GEMINI_API_KEY") or os.environ.get("LLM_API_KEY") or "").strip()
        resolved_key = raw_key or None

    provider = (os.environ.get("LLM_PROVIDER") or DEFAULT_LLM_PROVIDER).strip() or DEFAULT_LLM_PROVIDER
    model = (
        os.environ.get("LLM_MODEL") or os.environ.get("GEMINI_MODEL") or DEFAULT_LLM_MODEL
    ).strip() or DEFAULT_LLM_MODEL
    raw_parse_model = (os.environ.get("LLM_PARSE_MODEL") or "").strip() or None

    raw_budget = (os.environ.get("LLM_THINKING_BUDGET") or "0").strip()
    try:
        thinking_budget = int(raw_budget)
    except ValueError:
        thinking_budget = 0

    ttl = (
        float(catalog_cache_ttl_seconds)
        if catalog_cache_ttl_seconds is not None
        else float(os.environ.get("CATALOG_CACHE_TTL_SECONDS", "300"))
    )

    return Settings(
        database_url=database_url or os.environ.get("DATABASE_URL"),
        cors_origins=origins,
        db_connect_timeout=float(os.environ.get("DB_CONNECT_TIMEOUT", "10")),
        chroma_path=chroma_path if chroma_path is not None else os.environ.get("CHROMA_PATH"),
        llm_provider=provider,
        llm_model=model,
        llm_parse_model=raw_parse_model,
        llm_thinking_budget=thinking_budget,
        gemini_api_key=resolved_key,
        llm_timeout_seconds=float(os.environ.get("LLM_TIMEOUT_SECONDS", "20")),
        catalog_cache_ttl_seconds=ttl,
    )
