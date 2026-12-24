"""Emergency reports (#62): validate who sends, rate-limit, store, attach to an incident.

A report always lands: from a paired phone (device token) or from the web (PWA, with a
``client_id``). Each sender gets a stable ``reporter_key`` so that fusion (#63) never
counts the same phone or browser twice, and a ``witness_key`` and ``network_key`` so that it
never counts the same person twice (#72).
"""

from __future__ import annotations

from datetime import UTC, datetime

from app.core.errors import InvalidPayload, RateLimited
from app.core.security import new_id
from app.core.webreporter import web_reporter_key
from app.incidents.fusion import TRUSTED_ROLES, CannotOpen
from app.incidents.schemas import ReportIn
from app.incidents.witnesses import network_of, witness_of
from app.state import AppState
from app.store import Device, Incident, Position, Report, ReportOutcome


def now() -> datetime:
    return datetime.now(UTC)


def reporter_key(state: AppState, device: Device | None, client_id: str | None) -> str:
    if device is not None:
        return f"dev:{device.id}"
    if client_id is None:
        raise InvalidPayload("Invalid fields: client_id")
    return web_reporter_key(state.reporter_secret, client_id)


def submit(
    state: AppState,
    body: ReportIn,
    device: Device | None,
    client_ip: str,
    *,
    reporter: str | None = None,
) -> ReportOutcome:
    """``reporter`` is set by channels that identify the sender themselves (SMS, #76)."""
    key = reporter or reporter_key(state, device, body.client_id)
    shared_ip = client_ip if device is None else None
    _limit(state, key, shared_ip)

    received = now()
    p = body.position
    # A phone clock ahead of ours must not place the fix in the future.
    fixed_at = min(p.fixed_at.astimezone(UTC), received)
    report = Report(
        id=new_id("rep"),
        reporter_key=key,
        client_report_id=str(body.client_report_id),
        type=body.type,
        role=body.role,
        position=Position(p.lat, p.lon, p.accuracy_m, p.source, fixed_at),
        received_at=received,
        device_id=device.id if device else None,
        landmark=body.landmark,
        saved_place=body.saved_place,
        witness_key=witness_of(
            key,
            device.user_id if device else None,
            vouched=device is not None and device.role in TRUSTED_ROLES,
        ),
        network_key=(
            network_of(state.network_secret, client_ip)
            if state.settings.fusion_one_witness_per_network
            else None
        ),
    )
    # Opened only if fusion finds no open incident nearby (app/incidents/fusion.py).
    incident = Incident(
        id=new_id("inc"),
        type=body.type,
        state="reported",
        lat=p.lat,
        lon=p.lon,
        radius_m=p.accuracy_m,
        confidence=0.0,
        opened_at=received,
        updated_at=received,
    )
    opened = [(state.opened_by_reporter, key)]
    if shared_ip is not None:
        opened.append((state.opened_by_ip, shared_ip))
    wait = max((limiter.retry_after(bucket) or 0 for limiter, bucket in opened), default=0)
    try:
        out = state.store.record_report(report, incident, state.fusion, may_open=not wait)
    except CannotOpen as exc:
        raise RateLimited("Too many new incidents, try again later", retry_after=wait) from exc
    if out.incident.id == incident.id:
        for limiter, bucket in opened:
            limiter.hit(bucket)
    return out


def _limit(state: AppState, key: str, shared_ip: str | None) -> None:
    """Per sender, and per IP with a high ceiling: in Benin many phones share one carrier IP.

    Browser ids are free to invent, so the IP is what limits them. A paired phone answers
    for itself (``shared_ip`` None): a spammer on the same carrier cannot silence it. A
    sender over its own limit does not use up the budget of the IP, and an IP over its limit
    is refused before its senders are looked at.
    """
    wait = None
    if shared_ip is not None:
        wait = state.report_by_ip.retry_after(shared_ip)
    wait = wait or state.report_by_reporter.take(key)
    if not wait and shared_ip is not None:
        wait = state.report_by_ip.take(shared_ip)
    if wait:
        raise RateLimited("Too many reports, try again later", retry_after=wait)
