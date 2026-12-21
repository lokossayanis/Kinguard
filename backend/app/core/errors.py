"""One error type, one JSON envelope, no leaks (#6).

Every error leaves as ``{"error": {"code": "...", "message": "..."}}``. The Android app
reads ``code`` (see docs/api/android-api.md); ``message`` is for logs and humans.
Internal details go to the logs, never to the response.
"""

from __future__ import annotations

import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.core.accesslog import redact

logger = logging.getLogger("kinguard.errors")


class AppError(Exception):
    status = 500
    code = "internal_error"

    def __init__(self, message: str = "Something went wrong", *, retry_after: int | None = None):
        super().__init__(message)
        self.message = message
        self.retry_after = retry_after


class Unauthorized(AppError):
    status, code = 401, "unauthorized"


class Forbidden(AppError):
    """A valid device without the role a route needs (e.g. a witness phone on the map)."""

    status, code = 403, "forbidden"


class InvalidTransition(AppError):
    """The action does not apply to the incident as it is now (states never go back)."""

    status, code = 409, "invalid_transition"


class NotFound(AppError):
    """Also used for another user's resource: a 403 would confirm that it exists."""

    status, code = 404, "not_found"


class InvalidCode(AppError):
    status, code = 400, "invalid_code"


class InvalidPayload(AppError):
    status, code = 422, "invalid_payload"


class PayloadTooLarge(AppError):
    status, code = 413, "payload_too_large"


class Gone(AppError):
    """A genuine link past its expiry: the page tells the reader to ask for a new one."""

    status, code = 410, "link_expired"


class RateLimited(AppError):
    status, code = 429, "rate_limited"


def envelope(status: int, code: str, message: str, headers: dict[str, str] | None = None):
    return JSONResponse(
        {"error": {"code": code, "message": message}}, status_code=status, headers=headers
    )


async def _app_error(_: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, AppError)
    headers = {"Retry-After": str(exc.retry_after)} if exc.retry_after else None
    return envelope(exc.status, exc.code, exc.message, headers)


async def _validation_error(_: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, RequestValidationError)
    # Field paths only: never echo the submitted values (they may be message text).
    fields = sorted({".".join(str(p) for p in e.get("loc", ())[1:]) for e in exc.errors()})
    return envelope(422, "invalid_payload", f"Invalid fields: {', '.join(fields) or 'body'}")


_HTTP_CODES = {404: "not_found", 405: "method_not_allowed", 401: "unauthorized"}


async def _http_error(_: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, StarletteHTTPException)
    code = _HTTP_CODES.get(exc.status_code, "http_error")
    return envelope(exc.status_code, code, code.replace("_", " ").capitalize())


async def _unhandled(request: Request, exc: Exception) -> JSONResponse:
    logger.exception("unhandled error on %s %s", request.method, redact(request.url.path))
    return envelope(500, "internal_error", "Something went wrong")


def install(app: FastAPI) -> None:
    app.add_exception_handler(AppError, _app_error)
    app.add_exception_handler(RequestValidationError, _validation_error)
    app.add_exception_handler(StarletteHTTPException, _http_error)
    app.add_exception_handler(Exception, _unhandled)
