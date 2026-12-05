"""Pairing: a 6-digit one-time code becomes a long-lived device token (#36, #14)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from app.core.errors import InvalidCode, NotFound, RateLimited
from app.core.security import hash_token, new_device_token, new_id, new_pairing_code
from app.ingest.schemas import DeviceInfo, PairingCodeOut, PairResponse
from app.state import AppState
from app.store import Device


def now() -> datetime:
    return datetime.now(UTC)


def issue_code(state: AppState, name: str, user_id: str | None = None) -> PairingCodeOut:
    at = now()
    if user_id is None:
        user_id = state.store.create_user(name, at).id
    elif state.store.get_user(user_id) is None:
        raise NotFound("Unknown account")
    expires = at + timedelta(minutes=state.settings.pairing_code_minutes)
    for _ in range(20):
        code = new_pairing_code()
        if state.store.add_pairing_code(code, user_id, expires):
            return PairingCodeOut(code=code, user_id=user_id, expires_at=expires)
    raise RuntimeError("could not draw a free pairing code")


def pair(state: AppState, code: str, device: DeviceInfo, client_ip: str) -> PairResponse:
    # Only failures count: a family pairing several phones from one Wi-Fi is not blocked.
    wait = state.pair_failures.retry_after(client_ip)
    if wait:
        raise RateLimited("Too many wrong codes, try again later", retry_after=wait)
    user_id = state.store.consume_pairing_code(code, now())
    if user_id is None:
        state.pair_failures.hit(client_ip)
        raise InvalidCode("Unknown, expired or already used code")
    token = new_device_token()
    record = Device(
        id=new_id("dev"),
        user_id=user_id,
        token_hash=hash_token(token),
        model=device.model,
        os_version=device.os_version,
        app_version=device.app_version,
        locale=device.locale,
        created_at=now(),
    )
    state.store.add_device(record)
    user = state.store.get_user(user_id)
    return PairResponse(
        device_id=record.id, device_token=token, account_name=user.name if user else None
    )
