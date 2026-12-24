"""Authorization lives in the handler signature: ``CurrentDevice`` or ``RequireAdmin``.
``OptionalDevice`` is for public routes that also accept a device token (``POST /reports``).

A test (tests/api/test_routes.py) lists every mounted route and fails if one is neither
declared public nor guarded by one of these.
"""

from __future__ import annotations

from typing import Annotated

from fastapi import Depends, Header, Request

from app.core.errors import Forbidden, NotFound, Unauthorized
from app.core.security import TOKEN_PREFIX, hash_token, same_secret
from app.state import AppState
from app.store import Device
from app.store.models import DeviceRole


def get_state(request: Request) -> AppState:
    return request.app.state.kinguard


State = Annotated[AppState, Depends(get_state)]


def current_device(state: State, authorization: Annotated[str | None, Header()] = None) -> Device:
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


def optional_device(
    state: State, authorization: Annotated[str | None, Header()] = None
) -> Device | None:
    """No header: anonymous (web). A header that is wrong is a 401, never anonymous: the
    app must learn that it has to pair again rather than lose its device identity."""
    if authorization is None:
        return None
    return current_device(state, authorization)


def client_ip(request: Request, state: AppState) -> str:
    """The address the rate limits and the witness grouping rely on.

    uvicorn takes the **first** entry of X-Forwarded-For, which the client itself can write
    when the proxy appends to the header. ``KINGUARD_PROXY_HOPS`` reads it from the right.
    """
    peer = request.client.host if request.client else "unknown"
    hops = state.settings.proxy_hops
    if hops is None:
        return peer
    chain = ",".join(request.headers.getlist("x-forwarded-for")).split(",")
    chain = [entry.strip() for entry in chain if entry.strip()]
    return chain[-hops] if len(chain) >= hops else peer


def require_admin(state: State, x_admin_token: Annotated[str | None, Header()] = None) -> None:
    expected = state.settings.admin_token
    if expected is None:
        raise NotFound("Not found")  # admin routes do not exist without a token configured
    if not x_admin_token or not same_secret(x_admin_token, expected.get_secret_value()):
        raise Unauthorized("Missing or invalid admin token")


def require_role(*roles: DeviceRole):
    """A device token whose device has one of ``roles`` (set with PUT /admin/devices/…)."""

    def check(device: Annotated[Device, Depends(current_device)]) -> Device:
        if device.role not in roles:
            raise Forbidden("This device cannot do that")
        return device

    return Annotated[Device, Depends(check)]


CurrentDevice = Annotated[Device, Depends(current_device)]
OptionalDevice = Annotated[Device | None, Depends(optional_device)]
Dispatcher = require_role("dispatcher")
# Manual confirmation: a dispatcher or a trusted responder on the scene.
Confirmer = require_role("dispatcher", "responder", "partner")
# Crew progress (en route, arrived, closed): the dispatcher or the ambulance crew.
CrewOrDispatcher = require_role("dispatcher", "responder")
# Buyer view (#65): a fleet console of a partner platform or its insurer.
Buyer = require_role("buyer")
RequireAdmin = Depends(require_admin)
