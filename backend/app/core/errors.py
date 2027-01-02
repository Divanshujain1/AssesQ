"""Global HTTP error handling using the documented error envelope."""

from __future__ import annotations

import logging
from typing import Any

from fastapi import HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

log = logging.getLogger(__name__)


class AppError(Exception):
    def __init__(self, code: str, message: str, status_code: int = 400):
        self.code, self.message, self.status_code = code, message, status_code
        super().__init__(message)


def error_response(status_code: int, code: str, message: str) -> JSONResponse:
    return JSONResponse(status_code=status_code, content={"error": {"code": code, "message": message}})


def _detail(detail: Any) -> tuple[str, str]:
    if isinstance(detail, dict) and isinstance(detail.get("error"), dict):
        err = detail["error"]
        return str(err.get("code", "http_error")), str(err.get("message", "Request failed"))
    return "http_error", str(detail or "Request failed")


async def app_error_handler(_: Request, exc: AppError) -> JSONResponse:
    return error_response(exc.status_code, exc.code, exc.message)


async def http_error_handler(_: Request, exc: HTTPException) -> JSONResponse:
    code, message = _detail(exc.detail)
    return error_response(exc.status_code, code, message)


async def validation_error_handler(_: Request, exc: RequestValidationError) -> JSONResponse:
    fields = ", ".join(".".join(str(p) for p in e.get("loc", ())) for e in exc.errors())
    return error_response(422, "validation_error", f"Invalid request{': ' + fields if fields else ''}.")


async def unhandled_error_handler(_: Request, exc: Exception) -> JSONResponse:
    log.exception("Unhandled request error")
    return error_response(500, "internal_error", "An unexpected server error occurred.")


def install_exception_handlers(app: Any) -> None:
    app.add_exception_handler(AppError, app_error_handler)
    app.add_exception_handler(HTTPException, http_error_handler)
    app.add_exception_handler(RequestValidationError, validation_error_handler)
    app.add_exception_handler(Exception, unhandled_error_handler)
