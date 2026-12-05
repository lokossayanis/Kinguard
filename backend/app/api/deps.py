"""Authorization lives in the handler signature: ``CurrentDevice`` or ``RequireAdmin``.

A test (tests/api/test_routes.py) lists every mounted route and fails if one is neither
declared public nor guarded by one of these.
"""

from __future__ import annotations

from typing import Annotated

from fastapi import Depends, Header, Request

from app.core.errors import NotFound, Unauthorized
from app.core.security import TOKEN_PREFIX, hash_token, same_secret
from app.state import AppState
from app.store import Device


async def get_state(request: Request) -> AppState:
    return request.app.state.kinguard


State = Annotated[AppState, Depends(get_state)]


async def current_device(
    state: State, authorization: Annotated[str | None, Header()] = None
) -> Device:
    # One answer for every failure: never say whether the token is unknown or revoked.
    if not authorization or not authorization.startswith("Bearer "):
        raise Unauthorized("Missing or invalid device token")
    token = authorization.removeprefix("Bearer ").strip()
    if not token.startswith(TOKEN_PREFIX) or len(token) > 100:
        raise Unauthorized("Missing or invalid device token")
    device = state.store.active_device_by_token_hash(hash_token(token))
    if device is None:
        raise Unauthorized("Missing or invalid device token")
    return device


async def require_admin(
    state: State, x_admin_token: Annotated[str | None, Header()] = None
) -> None:
    expected = state.settings.admin_token
    if expected is None:
        raise NotFound("Not found")  # admin routes do not exist without a token configured
    if not x_admin_token or not same_secret(x_admin_token, expected.get_secret_value()):
        raise Unauthorized("Missing or invalid admin token")


CurrentDevice = Annotated[Device, Depends(current_device)]
RequireAdmin = Depends(require_admin)
