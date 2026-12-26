"""Dispatcher actions and the dispatch map (#64).

The rules are in ``states.py``; this module maps their errors to HTTP errors and shapes
incidents for the map: reports with their source and accuracy (never who sent them),
timers from the incident events, and the last position of a victim being transported.
"""

from __future__ import annotations

from datetime import UTC, datetime

from app.core.errors import InvalidPayload, InvalidTransition, NotFound, RateLimited
from app.incidents import states
from app.incidents.fusion import OPEN_STATES
from app.incidents.schemas import (
    Delays,
    IncidentOut,
    PositionIn,
    PositionOut,
    ReportView,
    ResponderAlertOut,
    ResponderIn,
    ResponderOut,
    StateFilter,
    Timers,
    UnitIn,
    UnitOut,
)
from app.incidents.witnesses import count
from app.state import AppState
from app.store import Device, Position
from app.store.models import (
    DeviceRole,
    IncidentDetail,
    IncidentEvent,
    IncidentState,
    Responder,
    Unit,
)

ALL_STATES: frozenset[IncidentState] = OPEN_STATES | {"closed", "dismissed"}
MAP_LIMIT = 200


def now() -> datetime:
    return datetime.now(UTC)


# map ---------------------------------------------------------------------------------------
def list_incidents(state: AppState, which: StateFilter) -> list[IncidentOut]:
    wanted: frozenset[IncidentState] = (
        OPEN_STATES if which == "open" else ALL_STATES if which == "all" else frozenset({which})
    )
    return [to_out(d) for d in state.store.list_incidents(wanted, MAP_LIMIT)]


def get_incident(state: AppState, incident_id: str) -> IncidentOut:
    detail = state.store.incident_detail(incident_id)
    if detail is None:
        raise NotFound("Unknown incident")
    return to_out(detail)


def _position(p: Position) -> PositionOut:
    return PositionOut(
        lat=p.lat, lon=p.lon, accuracy_m=p.accuracy_m, source=p.source, fixed_at=p.fixed_at
    )


def _seconds(start: datetime | None, end: datetime | None) -> float | None:
    return round((end - start).total_seconds(), 1) if start and end else None


def timers_of(events: list[IncidentEvent]) -> Timers:
    first: dict[str, datetime] = {}
    for e in events:
        first.setdefault(e.state, e.at)
    return Timers(**{f"{s}_at": at for s, at in first.items()})


def delays_of(timers: Timers) -> Delays:
    """Seconds from the first report to each step; the dispatch map and the buyer view."""
    start = timers.reported_at
    return Delays(
        to_confirm_s=_seconds(start, timers.confirmed_at),
        to_assign_s=_seconds(start, timers.assigned_at),
        to_arrive_s=_seconds(start, timers.arrived_at),
    )


def to_out(d: IncidentDetail) -> IncidentOut:
    timers = timers_of(d.events)
    i = d.incident
    return IncidentOut(
        id=i.id,
        type=i.type,
        state=i.state,
        lat=i.lat,
        lon=i.lon,
        radius_m=i.radius_m,
        confidence=i.confidence,
        confirmations=count(d.reports),
        reports_count=len(d.reports),
        victim_reported=any(r.role == "victim" for r in d.reports),
        unit_id=i.unit_id,
        opened_at=i.opened_at,
        updated_at=i.updated_at,
        timers=timers,
        delays=delays_of(timers),
        reports=[
            ReportView(
                type=r.type,
                role=r.role,
                position=_position(r.position),
                saved_place=r.saved_place,
                landmark=r.landmark,
                received_at=r.received_at,
            )
            for r in d.reports
        ],
        last_position=_position(d.last_position.position) if d.last_position else None,
        responders=[
            ResponderAlertOut(
                id=a.responder.id,
                name=a.responder.name,
                lat=a.responder.lat,
                lon=a.responder.lon,
                distance_m=round(a.distance_m, 1),
                alerted_at=a.alerted_at,
                accepted=a.accepted,
                answered_at=a.answered_at,
            )
            for a in d.responders
        ],
    )


# actions -----------------------------------------------------------------------------------
def act(state: AppState, incident_id: str, action: states.Action, device: Device) -> IncidentOut:
    try:
        incident = state.store.apply(incident_id, action, now(), device.id)
    except states.InvalidTransition as exc:
        raise InvalidTransition(str(exc)) from exc
    except states.UnknownUnit as exc:
        raise NotFound("Unknown unit") from exc
    if incident is None:
        raise NotFound("Unknown incident")
    return get_incident(state, incident_id)


def add_position(state: AppState, incident_id: str, body: PositionIn, device: Device) -> None:
    wait = state.position_by_device.take(device.id)
    if wait:
        raise RateLimited("Too many position updates, try again later", retry_after=wait)
    received = now()
    fixed_at = min(body.fixed_at.astimezone(UTC), received)
    p = Position(body.lat, body.lon, body.accuracy_m, body.source, fixed_at)
    # Unknown incident, finished incident or a phone that did not report it: one answer.
    if not state.store.add_position(incident_id, device.id, p, received):
        raise NotFound("Unknown incident")


# units and roles (admin) -------------------------------------------------------------------
def _unit_out(u: Unit) -> UnitOut:
    return UnitOut(
        id=u.id, name=u.name, lat=u.lat, lon=u.lon, position_at=u.position_at,
        available=u.available,
    )  # fmt: skip


def list_units(state: AppState) -> list[UnitOut]:
    return [_unit_out(u) for u in state.store.list_units()]


def put_unit(state: AppState, unit_id: str, body: UnitIn) -> UnitOut:
    current = next((u for u in state.store.list_units() if u.id == unit_id), None)
    available = body.available
    if available is None:
        available = current.available if current else True
    unit = Unit(
        id=unit_id,
        name=body.name,
        lat=body.lat,
        lon=body.lon,
        position_at=now() if body.lat is not None else None,
        available=available,
    )
    state.store.upsert_unit(unit)
    return _unit_out(unit)


def put_responder(state: AppState, responder_id: str, body: ResponderIn) -> ResponderOut:
    if not state.store.upsert_responder(Responder(id=responder_id, **body.model_dump())):
        raise InvalidPayload("Another responder already has this phone number")
    return ResponderOut(id=responder_id, **body.model_dump())


def set_role(state: AppState, device_id: str, role: DeviceRole) -> None:
    if not state.store.set_device_role(device_id, role):
        raise NotFound("Unknown device")
