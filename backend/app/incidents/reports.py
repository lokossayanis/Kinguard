"""Emergency reports (#62): validate who sends, rate-limit, store, attach to an incident.

A report always lands: from a paired phone (device token) or from the web (PWA, with a
``client_id``). Each sender gets a stable ``reporter_key`` so that fusion (#63) never
counts the same phone or browser twice.
"""

from __future__ import annotations

from datetime import UTC, datetime

from app.core.errors import InvalidPayload, RateLimited
from app.core.security import new_id
from app.core.webreporter import web_reporter_key
from app.incidents.schemas import ReportIn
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
    # Per sender, and per IP with a high ceiling: in Benin many phones share one carrier IP.
    for limiter, bucket in ((state.report_by_reporter, key), (state.report_by_ip, client_ip)):
        wait = limiter.take(bucket)
        if wait:
            raise RateLimited("Too many reports, try again later", retry_after=wait)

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
    return state.store.record_report(report, incident, state.fusion)
