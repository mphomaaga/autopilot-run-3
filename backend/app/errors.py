"""The one error format: `{"error": {"code": ..., "message": ...}}`."""

import logging
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

logger = logging.getLogger(__name__)


class ApiError(Exception):
    def __init__(self, status: int, code: str, message: str):
        super().__init__(message)
        self.status = status
        self.code = code
        self.message = message


def error_response(
    status: int, code: str, message: str, headers: dict[str, str] | None = None
) -> JSONResponse:
    return JSONResponse(
        status_code=status,
        content={"error": {"code": code, "message": message}},
        headers=headers,
    )


# What a field must look like, for the fields whose rules are worth spelling out.
FIELD_HINTS = {
    "username": "must be 3 to 30 letters, digits or underscores",
    "password": "must be 8 to 128 characters",
    "bedtime": "must be a 24-hour time from 00:00 to 23:59, like 09:00",
}


def _field_name(loc: tuple[Any, ...]) -> str:
    parts = [str(p) for p in loc if p not in ("body", "query", "path", "header", "cookie")]
    return ".".join(parts)


def _problem(error: dict[str, Any]) -> str:
    """A short description of the problem. Never includes the value that was sent."""
    kind = error.get("type", "")
    ctx = error.get("ctx") or {}
    if kind == "missing":
        return "is required"
    if kind == "string_too_short":
        return f"must be at least {ctx.get('min_length')} characters"
    if kind == "string_too_long":
        return f"must be at most {ctx.get('max_length')} characters"
    if kind == "string_pattern_mismatch":
        return "has the wrong format"
    if kind.endswith("_type") or kind.startswith("int_") or kind.startswith("string_"):
        return "has the wrong type"
    if kind.startswith("datetime") or kind.startswith("date"):
        return "must be a date-time with an offset, like 2026-03-10T08:00:00+02:00"
    if kind in ("greater_than", "greater_than_equal", "less_than", "less_than_equal"):
        return "is out of range"
    return "is not valid"


def validation_message(exc: RequestValidationError) -> str:
    errors = exc.errors()
    if not errors:
        return "The request is not valid."
    first = errors[0]
    kind = first.get("type", "")
    field = _field_name(tuple(first.get("loc", ())))
    if kind == "json_invalid":
        return "The request body is not valid JSON."
    if kind == "model_attributes_type" or not field:
        return "The request body must be a JSON object."
    if field in FIELD_HINTS and kind != "missing":
        return f"The {field} {FIELD_HINTS[field]}."
    return f"The {field} {_problem(first)}."


async def _api_error_handler(_request: Request, exc: ApiError) -> JSONResponse:
    return error_response(exc.status, exc.code, exc.message)


async def _validation_handler(_request: Request, exc: RequestValidationError) -> JSONResponse:
    return error_response(422, "validation_error", validation_message(exc))


async def _http_exception_handler(_request: Request, exc: StarletteHTTPException) -> JSONResponse:
    headers = dict(exc.headers) if exc.headers else None
    if exc.status_code == 404:
        return error_response(404, "not_found", "That address does not exist.", headers)
    if exc.status_code == 405:
        return error_response(
            405, "method_not_allowed", "That method is not allowed here.", headers
        )
    return error_response(
        exc.status_code, "internal_error", "Something went wrong. Please try again.", headers
    )


async def _unexpected_handler(request: Request, exc: Exception) -> JSONResponse:
    logger.error("Unhandled error on %s %s", request.method, request.url.path, exc_info=exc)
    return error_response(500, "internal_error", "Something went wrong. Please try again.")


def register_handlers(app: FastAPI) -> None:
    app.add_exception_handler(ApiError, _api_error_handler)
    app.add_exception_handler(RequestValidationError, _validation_handler)
    app.add_exception_handler(StarletteHTTPException, _http_exception_handler)
    app.add_exception_handler(Exception, _unexpected_handler)
