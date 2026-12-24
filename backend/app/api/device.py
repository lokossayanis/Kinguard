"""Routes for a paired phone. Every handler takes ``CurrentDevice``."""

from __future__ import annotations

from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Path, Response, status
from pydantic import BaseModel

from app.api.deps import CurrentDevice, State
from app.core.errors import NotFound
from app.incidents.witnesses import count
from app.ingest import devices
from app.ingest.schemas import SettingsIn, SettingsOut
from app.store.models import IncidentState

router = APIRouter(tags=["device"])


@router.delete("/devices/me", status_code=status.HTTP_204_NO_CONTENT)
def revoke(device: CurrentDevice, state: State) -> Response:
    devices.revoke(state, device)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.put("/devices/me/settings")
def put_settings(body: SettingsIn, device: CurrentDevice, state: State) -> SettingsOut:
    devices.save_settings(state, device, body)
    return SettingsOut()


class MyIncidentOut(BaseModel):
    """What the phone that reported an incident may see of it (Android ``MyIncidentResponse``)."""

    state: IncidentState
    confirmations: int  # independent witnesses
    unit_name: str | None
    eta_at: datetime | None = None  # no estimate in the model yet


@router.get("/devices/me/incidents/{incident_id}")
def my_incident(
    incident_id: Annotated[str, Path(pattern=r"^inc_[0-9a-f]{16}$")],
    device: CurrentDevice,
    state: State,
) -> MyIncidentOut:
    """The "emergency in progress" screen polls this every 15 s. Only for an incident this
    phone reported: anything else is 404, like an unknown id, so ids cannot be probed."""
    detail = state.store.incident_detail(incident_id)
    if detail is None or not any(r.device_id == device.id for r in detail.reports):
        raise NotFound("Unknown incident")
    i = detail.incident
    unit = next((u for u in state.store.list_units() if u.id == i.unit_id), None)
    return MyIncidentOut(
        state=i.state,
        confirmations=count(detail.reports),
        unit_name=unit.name if unit else None,
    )
