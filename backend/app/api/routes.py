"""Thin v1 routes. Handlers are plain `def` so FastAPI runs sync pg8000 / google-genai calls
in its threadpool. Zero SQL or rule logic here: repositories load data, `run_engine` decides,
`retrieve_citations` fetches grounded excerpts, and `app.llm` explains / parses."""
from __future__ import annotations

from collections.abc import Iterator

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from app.api.schemas import (
    CommodityDetail, CommodityList, ComponentStatus, ErrorResponse, HealthResponse,
    ParseRequest, ParseResponse, RecommendationRequest, RecommendationResponse,
    StructureDetail, StructureList, StructureListItem,
)
from app.core.errors import ApiError
from app.db import repositories as repo
from app.engine import load_rules, run_engine
from app.llm import LLMError, generate_explanation, parse_food_description
from app.rag.retriever import retrieve_citations

router = APIRouter(prefix="/api/v1")
_NOT_FOUND = {404: {"model": ErrorResponse}}
_PARSE_RESPONSES = {404: {"model": ErrorResponse}, 503: {"model": ErrorResponse}}


def get_db(request: Request) -> Iterator[Session]:
    engine = getattr(request.app.state, "engine", None)
    if engine is None:
        raise ApiError(503, "database_unavailable", "Database is not configured")
    with Session(engine) as session:
        yield session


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
def list_commodities(db: Session = Depends(get_db)):
    return CommodityList(items=repo.list_commodities(db))


@router.get("/commodities/{key}", response_model=CommodityDetail, responses=_NOT_FOUND)
def get_commodity(key: str, db: Session = Depends(get_db)):
    found = repo.get_commodity(db, key)
    if found is None:
        raise ApiError(404, "not_found", f"Unknown commodity: {key!r}")
    cid, rec = found
    return CommodityDetail(id=cid, **rec.model_dump())


@router.get("/packaging-structures", response_model=StructureList)
def list_structures(
    format_type: str | None = Query(None, pattern="^(flexible_pouch|lidding_film|rigid_bottle|rigid_tray|aseptic_carton)$"),
    physical_state: str | None = Query(None, pattern="^(solid|liquid|powder|semi_solid)$"),
    db: Session = Depends(get_db),
):
    items = [
        StructureListItem(id=i, **s.model_dump(include=set(StructureListItem.model_fields) - {"id"}))
        for i, s in repo.list_structures(db, format_type, physical_state)
    ]
    return StructureList(items=items)


@router.get("/packaging-structures/{code:path}", response_model=StructureDetail, responses=_NOT_FOUND)
def get_structure(code: str, db: Session = Depends(get_db)):
    found = repo.get_structure(db, code)
    if found is None:
        raise ApiError(404, "not_found", f"Unknown packaging structure: {code!r}")
    sid, rec = found
    return StructureDetail(id=sid, **rec.model_dump())


@router.post("/parse", response_model=ParseResponse, responses=_PARSE_RESPONSES)
def parse_input(request: Request, body: ParseRequest, db: Session = Depends(get_db)):
    forced_slug: str | None = None
    if body.commodity_id is not None and body.commodity_slug is not None:
        raise ApiError(422, "validation_error", "Provide at most one of commodity_id or commodity_slug")
    if body.commodity_id is not None:
        forced_slug = repo.commodity_slug_for_id(db, body.commodity_id)
        if forced_slug is None:
            raise ApiError(404, "not_found", f"Unknown commodity id: {body.commodity_id}")
    elif body.commodity_slug is not None:
        if repo.get_commodity(db, body.commodity_slug) is None:
            raise ApiError(404, "not_found", f"Unknown commodity: {body.commodity_slug!r}")
        forced_slug = body.commodity_slug

    catalog = repo.load_catalog(db)
    llm = getattr(request.app.state, "llm_client", None)
    try:
        return parse_food_description(body, catalog, llm, forced_slug=forced_slug)
    except LLMError as exc:
        raise ApiError(503, "llm_unavailable", str(exc)) from exc


@router.post("/recommendations", response_model=RecommendationResponse, responses=_NOT_FOUND)
def recommend(request: Request, body: RecommendationRequest, db: Session = Depends(get_db)):
    slug = body.commodity_slug
    if body.commodity_id is not None:
        slug = repo.commodity_slug_for_id(db, body.commodity_id)
        if slug is None:
            raise ApiError(404, "not_found", f"Unknown commodity id: {body.commodity_id}")
    catalog = repo.load_catalog(db)
    try:
        result = run_engine(body.to_engine_request(slug), catalog)
    except ValueError as exc:  # inconsistent effective inputs (e.g. ph_min > ph_max)
        raise ApiError(422, "validation_error", str(exc)) from exc

    citations = []
    if result.status != "insufficient_data":
        citations = retrieve_citations(result, getattr(request.app.state, "chroma_collection", None))

    exp_mode, explanation = generate_explanation(
        result,
        citations,
        getattr(request.app.state, "llm_client", None),
        explain=body.explain,
    )

    payload = result.model_dump()
    payload["citations"] = citations
    payload["explanation_mode"] = exp_mode
    payload["explanation"] = explanation
    return RecommendationResponse.model_validate(payload)
