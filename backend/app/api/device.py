"""Routes for a paired phone. Every handler takes ``CurrentDevice``."""

from __future__ import annotations

from fastapi import APIRouter, Response, status

from app.api.deps import CurrentDevice, State
from app.ingest import devices
from app.ingest.schemas import SettingsIn, SettingsOut

router = APIRouter(tags=["device"])


@router.delete("/devices/me", status_code=status.HTTP_204_NO_CONTENT)
def revoke(device: CurrentDevice, state: State) -> Response:
    devices.revoke(state, device)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.put("/devices/me/settings")
def put_settings(body: SettingsIn, device: CurrentDevice, state: State) -> SettingsOut:
    devices.save_settings(state, device, body)
    return SettingsOut()
