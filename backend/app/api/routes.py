"""Thin v1 routes with app-scoped TTL/LRU caching, `Cache-Control`/`ETag`, and `Server-Timing`.

Handlers are plain `def` so FastAPI runs sync pg8000 / google-genai calls in its threadpool.
Zero SQL or rule logic here: repositories load data, `run_engine` decides, `retrieve_citations`
fetches grounded excerpts, and `app.llm` explains / parses.
"""
from __future__ import annotations

import logging
import time
from collections.abc import Iterator

from fastapi import APIRouter, Depends, Query, Request, Response
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from app.api.schemas import (
    CommodityDetail, CommodityList, ComponentStatus, ErrorResponse, HealthResponse,
    ParseRequest, ParseResponse, RecommendationRequest, RecommendationResponse,
    StructureDetail, StructureList, StructureListItem,
)
from app.core.caches import CatalogTTLCache, ServerTimingBuilder, ThreadSafeLRUCache
from app.core.errors import ApiError
from app.db import repositories as repo
from app.db.repositories import CatalogSnapshot
from app.engine import load_rules, run_engine
from app.llm import ExplanationOutput, LLMError, generate_explanation, parse_food_description
from app.rag.models import Citation
from app.rag.retriever import retrieve_citations

log = logging.getLogger("app.api.routes")

router = APIRouter(prefix="/api/v1")
_NOT_FOUND = {404: {"model": ErrorResponse}}
_PARSE_RESPONSES = {404: {"model": ErrorResponse}, 503: {"model": ErrorResponse}}
_RAG_TOP_K = 8


def get_db(request: Request) -> Iterator[Session]:
    engine = getattr(request.app.state, "engine", None)
    if engine is None:
        raise ApiError(503, "database_unavailable", "Database is not configured")
    with Session(engine) as session:
        yield session


def _get_catalog_snapshot(request: Request, db: Session) -> tuple[CatalogSnapshot, bool]:
    data_ver = str(load_rules()["versions"]["data"])
    cache: CatalogTTLCache[CatalogSnapshot] | None = getattr(request.app.state, "catalog_cache", None)
    if cache is None:
        return repo.load_catalog_snapshot(db, data_version=data_ver), False
    return cache.get_or_load(lambda: repo.load_catalog_snapshot(db, data_version=data_ver))


def _apply_catalog_cache_headers(
    request: Request,
    response: Response,
    snapshot: CatalogSnapshot,
    scope: str,
    timing: ServerTimingBuilder,
) -> None:
    cache: CatalogTTLCache[CatalogSnapshot] | None = getattr(request.app.state, "catalog_cache", None)
    max_age = int(cache.ttl_seconds) if cache is not None else 300
    response.headers["Cache-Control"] = f"public, max-age={max_age}"
    response.headers["ETag"] = snapshot.etag_for(scope)
    response.headers["Server-Timing"] = timing.render(include_total=True)


def _vector_store_status(request: Request) -> ComponentStatus:
    col = getattr(request.app.state, "chroma_collection", None)
    if col is None:
        return ComponentStatus(status="unavailable", detail="Chroma index not built or unavailable")
    try:
        cnt = col.count()
        return ComponentStatus(status="ok", detail=f"{cnt} chunks indexed")
    except Exception:  # noqa: BLE001
        return ComponentStatus(status="unavailable", detail="Chroma count probe failed")


def _llm_status(request: Request) -> ComponentStatus:
    llm = getattr(request.app.state, "llm_client", None)
    if llm is None or not llm.is_configured:
        return ComponentStatus(status="not_configured", detail="GEMINI_API_KEY not set (template fallback active)")
    return ComponentStatus(status="ok", detail=f"{llm.provider_name}:{llm.model_name}")


@router.get("/health", response_model=HealthResponse, responses={503: {"model": HealthResponse}})
def health(request: Request, db: Session = Depends(get_db)):
    """Always pings Neon directly (never reads from `catalog_cache`)."""
    versions = {k: str(v) for k, v in load_rules()["versions"].items()}
    vs = _vector_store_status(request)
    llm_st = _llm_status(request)
    base = dict(vector_store=vs, llm=llm_st, versions=versions)
    try:
        repo.ping(db)
    except Exception:  # noqa: BLE001 - readiness probe must report, not raise
        body = HealthResponse(status="degraded", database=ComponentStatus(status="unavailable"), **base)
        return JSONResponse(status_code=503, content=body.model_dump(mode="json"))
    overall = "ok" if vs.status == "ok" else "degraded"
    return HealthResponse(status=overall, database=ComponentStatus(status="ok"), **base)


@router.get("/commodities", response_model=CommodityList)
def list_commodities(request: Request, response: Response, db: Session = Depends(get_db)):
    timing = ServerTimingBuilder()
    t0 = time.perf_counter()
    snapshot, hit = _get_catalog_snapshot(request, db)
    timing.add("catalog", time.perf_counter() - t0, "hit" if hit else "miss")
    _apply_catalog_cache_headers(request, response, snapshot, "commodities:list", timing)
    return CommodityList(items=snapshot.list_commodities_dicts())


@router.get("/commodities/{key}", response_model=CommodityDetail, responses=_NOT_FOUND)
def get_commodity(key: str, request: Request, response: Response, db: Session = Depends(get_db)):
    timing = ServerTimingBuilder()
    t0 = time.perf_counter()
    snapshot, hit = _get_catalog_snapshot(request, db)
    timing.add("catalog", time.perf_counter() - t0, "hit" if hit else "miss")
    found = snapshot.get_commodity_by_key(key)
    if found is None:
        raise ApiError(404, "not_found", f"Unknown commodity: {key!r}")
    cid, rec = found
    _apply_catalog_cache_headers(request, response, snapshot, f"commodities:{cid}", timing)
    return CommodityDetail(id=cid, **rec.model_dump())


@router.get("/packaging-structures", response_model=StructureList)
def list_structures(
    request: Request,
    response: Response,
    format_type: str | None = Query(None, pattern="^(flexible_pouch|lidding_film|rigid_bottle|rigid_tray|aseptic_carton)$"),
    physical_state: str | None = Query(None, pattern="^(solid|liquid|powder|semi_solid)$"),
    db: Session = Depends(get_db),
):
    timing = ServerTimingBuilder()
    t0 = time.perf_counter()
    snapshot, hit = _get_catalog_snapshot(request, db)
    timing.add("catalog", time.perf_counter() - t0, "hit" if hit else "miss")
    items = [
        StructureListItem(id=i, **s.model_dump(include=set(StructureListItem.model_fields) - {"id"}))
        for i, s in snapshot.filter_structures(format_type, physical_state)
    ]
    _apply_catalog_cache_headers(
        request, response, snapshot, f"structures:list:{format_type or ''}:{physical_state or ''}", timing,
    )
    return StructureList(items=items)


@router.get("/packaging-structures/{code:path}", response_model=StructureDetail, responses=_NOT_FOUND)
def get_structure(code: str, request: Request, response: Response, db: Session = Depends(get_db)):
    timing = ServerTimingBuilder()
    t0 = time.perf_counter()
    snapshot, hit = _get_catalog_snapshot(request, db)
    timing.add("catalog", time.perf_counter() - t0, "hit" if hit else "miss")
    found = snapshot.structure_by_code.get(code)
    if found is None:
        raise ApiError(404, "not_found", f"Unknown packaging structure: {code!r}")
    sid, rec = found
    _apply_catalog_cache_headers(request, response, snapshot, f"structures:{rec.code}", timing)
    return StructureDetail(id=sid, **rec.model_dump())


@router.post("/parse", response_model=ParseResponse, responses=_PARSE_RESPONSES)
def parse_input(
    request: Request,
    response: Response,
    body: ParseRequest,
    db: Session = Depends(get_db),
):
    if body.commodity_id is not None and body.commodity_slug is not None:
        raise ApiError(422, "validation_error", "Provide at most one of commodity_id or commodity_slug")

    timing = ServerTimingBuilder()
    t_cat = time.perf_counter()
    snapshot, cat_hit = _get_catalog_snapshot(request, db)
    timing.add("catalog", time.perf_counter() - t_cat, "hit" if cat_hit else "miss")

    forced_slug: str | None = None
    if body.commodity_id is not None:
        found = snapshot.commodity_by_id.get(body.commodity_id)
        if found is None:
            raise ApiError(404, "not_found", f"Unknown commodity id: {body.commodity_id}")
        forced_slug = found[1].slug
    elif body.commodity_slug is not None:
        if body.commodity_slug not in snapshot.commodity_by_slug:
            raise ApiError(404, "not_found", f"Unknown commodity: {body.commodity_slug!r}")
        forced_slug = body.commodity_slug

    parse_llm = getattr(request.app.state, "parse_llm_client", None) or getattr(
        request.app.state, "llm_client", None,
    )
    parse_cache: ThreadSafeLRUCache[tuple[str, str], ParseResponse] | None = getattr(
        request.app.state, "parse_cache", None,
    )

    norm_text = body.text.strip().lower()
    key_text = norm_text if forced_slug is None else f"{norm_text}#slug={forced_slug}"
    parse_model = (
        parse_llm.model_name
        if (parse_llm is not None and parse_llm.is_configured)
        else ""
    )
    cache_key: tuple[str, str] | None = (key_text, parse_model) if parse_model else None

    t_llm = time.perf_counter()
    if cache_key is not None and parse_cache is not None:
        cached_parsed, hit = parse_cache.get(cache_key)
        if hit and cached_parsed is not None:
            timing.add("llm", time.perf_counter() - t_llm, "hit")
            response.headers["Server-Timing"] = timing.render(include_total=True)
            return cached_parsed.model_copy(deep=True)

    try:
        parsed = parse_food_description(body, snapshot.catalog, parse_llm, forced_slug=forced_slug)
    except LLMError as exc:
        # Never cache 503 / timeout / provider errors
        raise ApiError(503, "llm_unavailable", str(exc)) from exc

    if cache_key is not None and parse_cache is not None:
        parse_cache.set(cache_key, parsed.model_copy(deep=True))

    timing.add("llm", time.perf_counter() - t_llm, "miss")
    response.headers["Server-Timing"] = timing.render(include_total=True)
    return parsed


@router.post("/recommendations", response_model=RecommendationResponse, responses=_NOT_FOUND)
def recommend(
    request: Request,
    response: Response,
    body: RecommendationRequest,
    db: Session = Depends(get_db),
):
    timing = ServerTimingBuilder()

    # 1. Catalog load (TTL cached on app.state)
    t_cat = time.perf_counter()
    snapshot, cat_hit = _get_catalog_snapshot(request, db)
    slug = body.commodity_slug
    if body.commodity_id is not None:
        found = snapshot.commodity_by_id.get(body.commodity_id)
        if found is None:
            raise ApiError(404, "not_found", f"Unknown commodity id: {body.commodity_id}")
        slug = found[1].slug
    timing.add("catalog", time.perf_counter() - t_cat, "hit" if cat_hit else "miss")

    # 2. Deterministic rule engine
    t_eng = time.perf_counter()
    try:
        result = run_engine(body.to_engine_request(slug), snapshot.catalog)
    except ValueError as exc:  # inconsistent effective inputs (e.g. ph_min > ph_max)
        raise ApiError(422, "validation_error", str(exc)) from exc
    timing.add("engine", time.perf_counter() - t_eng)

    # 3. RAG citation retrieval (LRU cached by (request_id, top_k) only when Chroma is healthy)
    t_rag = time.perf_counter()
    chroma_col = getattr(request.app.state, "chroma_collection", None)
    rag_cache: ThreadSafeLRUCache[tuple[str, int], list[Citation]] | None = getattr(
        request.app.state, "rag_cache", None,
    )
    citations: list[Citation] = []
    if result.status == "insufficient_data":
        rag_desc = "skip"
    elif chroma_col is None:
        log.warning("Vector store collection is unavailable; returning citations=[]")
        rag_desc = "unindexed"
    else:
        rag_key = (result.request_id, _RAG_TOP_K)
        cached_cits, rag_hit = rag_cache.get(rag_key) if rag_cache is not None else (None, False)
        if rag_hit and cached_cits is not None:
            citations = [c.model_copy(deep=True) for c in cached_cits]
            rag_desc = "hit"
        else:
            try:
                citations = retrieve_citations(
                    result, chroma_col, max_total=_RAG_TOP_K, raise_on_error=True,
                )
                if rag_cache is not None:
                    rag_cache.set(rag_key, [c.model_copy(deep=True) for c in citations])
                rag_desc = "miss"
            except Exception as exc:  # noqa: BLE001 - never cache degraded errors
                log.warning("Citation retrieval failed (%s); returning citations=[]", type(exc).__name__)
                citations = []
                rag_desc = "error"
    timing.add("rag", time.perf_counter() - t_rag, rag_desc)

    # 4. Grounded LLM explanation (LRU cached ONLY when exp_mode == "llm_grounded")
    t_llm = time.perf_counter()
    llm_client = getattr(request.app.state, "llm_client", None)
    llm_cache: ThreadSafeLRUCache[tuple[str, str], ExplanationOutput] | None = getattr(
        request.app.state, "llm_cache", None,
    )
    if not body.explain:
        exp_mode, explanation = "none", None
        llm_desc = "skip"
    else:
        llm_key: tuple[str, str] | None = None
        if llm_client is not None and llm_client.is_configured:
            llm_key = (result.request_id, f"{llm_client.provider_name}:{llm_client.model_name}")

        cached_exp, llm_hit = (
            llm_cache.get(llm_key)
            if (llm_key is not None and llm_cache is not None)
            else (None, False)
        )
        if llm_hit and cached_exp is not None:
            exp_mode = "llm_grounded"
            explanation = cached_exp.model_copy(deep=True)
            llm_desc = "hit"
        else:
            exp_mode, explanation = generate_explanation(
                result, citations, llm_client, explain=True,
            )
            # STRICT SAFETY RULE: cache ONLY verified "llm_grounded" explanations; never cache template_fallback!
            if (
                exp_mode == "llm_grounded"
                and explanation is not None
                and llm_key is not None
                and llm_cache is not None
            ):
                llm_cache.set(llm_key, explanation.model_copy(deep=True))
                llm_desc = "miss"
            else:
                llm_desc = "fallback"
    timing.add("llm", time.perf_counter() - t_llm, llm_desc)

    response.headers["Server-Timing"] = timing.render(include_total=True)

    payload = result.model_dump()
    payload["citations"] = citations
    payload["explanation_mode"] = exp_mode
    payload["explanation"] = explanation
    return RecommendationResponse.model_validate(payload)
