"""Signed incident links (#68, #75): issue one (dispatcher), read one (public)."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Path

from app.api.deps import Dispatcher, State
from app.core.errors import NotFound
from app.incidents import share
from app.ingest.schemas import Body

router = APIRouter(tags=["share"])

SHARE_PATH = "/share/{token}"


class ShareIn(Body):
    audience: share.Audience


@router.post("/incidents/{incident_id}/share", status_code=201)
def create_link(
    incident_id: Annotated[str, Path(pattern=r"^inc_[0-9a-f]{16}$")],
    body: ShareIn,
    state: State,
    device: Dispatcher,
) -> share.ShareLinkOut:
    if state.store.get_incident(incident_id) is None:
        raise NotFound("Unknown incident")
    return share.issue(state.share_key, incident_id, body.audience, datetime.now(UTC))


@router.get(SHARE_PATH)
def read_link(token: Annotated[str, Path(max_length=512)], state: State) -> share.ShareView:
    return share.view(state, token, datetime.now(UTC))
