"""Domain errors and exception handlers -> consistent JSON `{"error": {code, message, details}}`."""
from __future__ import annotations

import logging
from typing import Any

from fastapi import FastAPI, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import InterfaceError, OperationalError
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.engine import UnknownCommodityError

log = logging.getLogger("app.api")


class ApiError(Exception):
    def __init__(self, status_code: int, code: str, message: str, details: list[dict[str, Any]] | None = None):
        self.status_code, self.code, self.message, self.details = status_code, code, message, details


def _resp(status: int, code: str, message: str, details: list[dict[str, Any]] | None = None) -> JSONResponse:
    return JSONResponse(
        status_code=status,
        content={"error": {"code": code, "message": message, "details": details}},
    )


def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(ApiError)
    async def _api_error(_: Request, exc: ApiError) -> JSONResponse:
        return _resp(exc.status_code, exc.code, exc.message, exc.details)

    @app.exception_handler(UnknownCommodityError)
    async def _unknown(_: Request, exc: UnknownCommodityError) -> JSONResponse:
        return _resp(404, "not_found", str(exc.args[0]) if exc.args else "Unknown commodity")

    @app.exception_handler(RequestValidationError)
    async def _validation(_: Request, exc: RequestValidationError) -> JSONResponse:
        details = [
            {"loc": [str(p) for p in e.get("loc", ())], "msg": e.get("msg"), "type": e.get("type")}
            for e in jsonable_encoder(exc.errors())
        ]
        return _resp(422, "validation_error", "Invalid request", details)

    @app.exception_handler(OperationalError)
    @app.exception_handler(InterfaceError)
    async def _db_down(_: Request, exc: Exception) -> JSONResponse:
        log.error("database unavailable: %s", type(exc).__name__)
        return _resp(503, "database_unavailable", "Database is unavailable; retry shortly")

    @app.exception_handler(StarletteHTTPException)
    async def _http(_: Request, exc: StarletteHTTPException) -> JSONResponse:
        code = {404: "not_found", 405: "method_not_allowed"}.get(exc.status_code, "http_error")
        return _resp(exc.status_code, code, str(exc.detail))
