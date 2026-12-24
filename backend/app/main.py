"""Composition only: settings → state → routers → app.

Run locally:  uv run uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
"""

from __future__ import annotations

import asyncio
import logging
from contextlib import asynccontextmanager, suppress
from functools import cache

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

from app.api import admin, device, dispatch, fleet, public, reports, share, sms
from app.core import errors
from app.core.accesslog import install_private_access_log
from app.core.config import Settings, get_settings
from app.incidents import retention
from app.ingest.pairing import issue_code
from app.state import AppState, build_state

logger = logging.getLogger("kinguard")


def _log_dev_code(state: AppState) -> None:
    out = issue_code(state, "Demo")
    logger.warning("dev pairing code: %s (account %s, valid until %s)",
                   out.code, out.user_id, out.expires_at.isoformat())  # fmt: skip


def create_app(settings: Settings | None = None, state: AppState | None = None) -> FastAPI:
    settings = settings or get_settings()
    state = state or build_state(settings)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        if settings.dev_pairing_code:
            _log_dev_code(state)
        purging = asyncio.create_task(retention.run_forever(state))
        yield
        purging.cancel()
        with suppress(asyncio.CancelledError):
            await purging
        close = getattr(state.store, "close", None)
        if close:
            close()

    docs = settings.is_dev  # OpenAPI and Swagger UI in dev only
    app = FastAPI(
        title="KinGuard API",
        version="0.1.0",
        lifespan=lifespan,
        docs_url="/docs" if docs else None,
        redoc_url=None,
        openapi_url="/openapi.json" if docs else None,
    )
    app.state.kinguard = state
    errors.install(app)

    @app.middleware("http")
    async def limit_body(request: Request, call_next):
        size = request.headers.get("content-length")
        if size and (not size.isdigit() or int(size) > settings.max_body_bytes):
            return errors.envelope(413, "payload_too_large", "Request body too large")
        return await call_next(request)

    if settings.cors_origins:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=settings.cors_origins,
            allow_methods=["GET", "POST"],  # POST: reports from the PWA
            allow_headers=["Authorization", "Content-Type"],
        )

    app.include_router(public.router)
    app.include_router(reports.router)
    app.include_router(dispatch.router)
    app.include_router(device.router)
    app.include_router(admin.router)
    app.include_router(sms.router)
    app.include_router(share.router)
    app.include_router(fleet.router)
    return app


def _configure_logging() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    install_private_access_log()


@cache
def _default_app() -> FastAPI:
    _configure_logging()
    return create_app()


def __getattr__(name: str):
    # ``uvicorn app.main:app`` builds the app on first access, so importing this module
    # (tests, scripts) does not require the environment to be set. Built once.
    if name == "app":
        return _default_app()
    raise AttributeError(name)
