"""Routes for a paired phone. Every handler takes ``CurrentDevice``."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Header, Query, Response, status

from app.api.deps import CurrentDevice, State
from app.ingest import cases, devices, items, sharing
from app.ingest.schemas import ItemAccepted, ItemIn, SettingsIn, SettingsOut

router = APIRouter(tags=["device"])


@router.delete("/devices/me", status_code=status.HTTP_204_NO_CONTENT)
def revoke(device: CurrentDevice, state: State) -> Response:
    devices.revoke(state, device)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.put("/devices/me/settings")
def put_settings(body: SettingsIn, device: CurrentDevice, state: State) -> SettingsOut:
    devices.save_settings(state, device, body)
    return SettingsOut()


@router.post("/items", status_code=status.HTTP_202_ACCEPTED)
def post_item(
    body: ItemIn,
    device: CurrentDevice,
    state: State,
    background: BackgroundTasks,
    idempotency_key: Annotated[str | None, Header()] = None,
) -> ItemAccepted:
    accepted, job = items.accept(state, device, body, idempotency_key)
    if job is not None:
        background.add_task(job)
    return accepted


@router.get("/cases")
def list_cases(
    device: CurrentDevice,
    state: State,
    page: Annotated[int, Query(ge=1, le=10_000)] = 1,
    per_page: Annotated[int, Query(ge=1, le=100)] = 20,
) -> cases.CasePage:
    return cases.list_cases(state, device.user_id, page, per_page)


@router.get("/cases/{case_id}")
def get_case(case_id: str, device: CurrentDevice, state: State) -> cases.CaseDetail:
    return cases.case_detail(state, device.user_id, case_id)


@router.post("/cases/{case_id}/share", status_code=status.HTTP_201_CREATED)
def share_case(case_id: str, device: CurrentDevice, state: State) -> sharing.ShareOut:
    """A 72 h link for the trusted person. The alert flow (#23) will issue the same."""
    return sharing.issue(state, device.user_id, case_id)
