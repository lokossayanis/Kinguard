"""Dispatch map and dispatcher actions (#64). Every handler names the role it needs."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Path, Query, Response, status

from app.api.deps import Confirmer, CrewOrDispatcher, CurrentDevice, Dispatcher, State
from app.incidents import alerts, dispatch, states
from app.incidents.schemas import (
    AssignIn,
    DismissIn,
    IncidentOut,
    IncidentsOut,
    PositionIn,
    StateFilter,
    StateIn,
    UnitsOut,
)

router = APIRouter(tags=["dispatch"])

IncidentId = Annotated[str, Path(pattern=r"^inc_[0-9a-f]{16}$")]


@router.get("/incidents")
def list_incidents(
    state: State, device: Dispatcher, which: Annotated[StateFilter, Query(alias="state")] = "open"
) -> IncidentsOut:
    return IncidentsOut(incidents=dispatch.list_incidents(state, which))


@router.get("/incidents/{incident_id}")
def get_incident(incident_id: IncidentId, state: State, device: Dispatcher) -> IncidentOut:
    return dispatch.get_incident(state, incident_id)


@router.post("/incidents/{incident_id}/confirm")
def confirm(
    incident_id: IncidentId, state: State, device: Confirmer, tasks: BackgroundTasks
) -> IncidentOut:
    out = dispatch.act(state, incident_id, states.Confirm(), device)
    tasks.add_task(alerts.alert_confirmed, state, incident_id)  # #75
    return out


@router.post("/incidents/{incident_id}/dismiss")
def dismiss(
    incident_id: IncidentId, state: State, device: Dispatcher, body: DismissIn | None = None
) -> IncidentOut:
    reason = body.reason if body else "hoax"
    return dispatch.act(state, incident_id, states.Dismiss(reason), device)


@router.post("/incidents/{incident_id}/assign")
def assign(
    incident_id: IncidentId,
    body: AssignIn,
    state: State,
    device: Dispatcher,
    tasks: BackgroundTasks,
) -> IncidentOut:
    out = dispatch.act(state, incident_id, states.Assign(body.unit_id), device)
    tasks.add_task(alerts.alert_confirmed, state, incident_id)  # assign confirms too (#75)
    return out


@router.post("/incidents/{incident_id}/state")
def advance(
    incident_id: IncidentId, body: StateIn, state: State, device: CrewOrDispatcher
) -> IncidentOut:
    return dispatch.act(state, incident_id, states.Advance(body.state), device)


@router.post("/incidents/{incident_id}/positions", status_code=status.HTTP_204_NO_CONTENT)
def add_position(
    incident_id: IncidentId, body: PositionIn, state: State, device: CurrentDevice
) -> Response:
    dispatch.add_position(state, incident_id, body, device)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/units")
def list_units(state: State, device: Dispatcher) -> UnitsOut:
    return UnitsOut(units=dispatch.list_units(state))
