"""Signed read-only links to one incident (#68, #75): the relative's page and the
facility's pre-alert sheet, both served by the web at ``/i/{token}``.

The token is stateless (``app.core.sharelinks``): resource = incident id, owner = the
audience, so a relative's link can never be read as a facility's. What a link shows is
built here from the incident, never the reporters' identities.
"""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel

from app.core import sharelinks
from app.core.errors import Gone, NotFound
from app.incidents.witnesses import count
from app.state import AppState
from app.store.models import IncidentDetail, IncidentState, IncidentType, PositionSource

Audience = Literal["facility", "relative"]
AUDIENCES: frozenset[str] = frozenset({"facility", "relative"})
TIME_ZONE = "Africa/Porto-Novo"


class SharedPosition(BaseModel):
    lat: float
    lon: float
    accuracy_m: float
    source: PositionSource
    fixed_at: datetime | None


class Named(BaseModel):
    name: str


class SharedIncident(BaseModel):
    type: IncidentType
    state: IncidentState
    victim_reported: bool
    confirmations: int
    position: SharedPosition
    landmark: str | None
    saved_place: str | None
    opened_at: datetime
    confirmed_at: datetime | None
    updated_at: datetime
    unit: Named | None
    eta_at: datetime | None = None  # no routing yet
    facility: Named | None = None  # no destination facility in the model yet
    pre_registered: None = None  # variant B of docs/scope.md, not built


class ShareView(BaseModel):
    audience: Audience
    incident: SharedIncident
    expires_at: datetime
    time_zone: str = TIME_ZONE


class ShareLinkOut(BaseModel):
    path: str
    expires_at: datetime


def issue(key: bytes, incident_id: str, audience: Audience, now: datetime) -> ShareLinkOut:
    expires_at = now + sharelinks.SHARE_TTL
    token = sharelinks.sign(key, incident_id, audience, expires_at)
    return ShareLinkOut(path=f"/i/{token}", expires_at=expires_at)


def _position(d: IncidentDetail) -> SharedPosition:
    # The latest live update (victim being transported) beats the reports' centroid.
    if d.last_position is not None:
        p = d.last_position.position
        return SharedPosition(
            lat=p.lat, lon=p.lon, accuracy_m=p.accuracy_m, source=p.source, fixed_at=p.fixed_at
        )
    i = d.incident
    best = min(d.reports, key=lambda r: r.position.accuracy_m, default=None)
    return SharedPosition(
        lat=i.lat, lon=i.lon, accuracy_m=i.radius_m,
        source=best.position.source if best else "manual", fixed_at=None,
    )  # fmt: skip


def _first(values) -> str | None:
    return next((v for v in values if v), None)


def view(state: AppState, token: str, now: datetime) -> ShareView:
    """Raises NotFound (bad or forged link) or Gone (expired).

    No per-IP limit on wrong links: the web server calls this for every visitor, so they
    would all share its IP, and 20 junk links would lock every relative out. Guessing a
    link means forging an HMAC-SHA256, which a rate limit would not make harder anyway.
    """
    try:
        claim = sharelinks.verify(state.share_key, token, now)
    except sharelinks.ExpiredShareToken as exc:
        raise Gone("This link has expired") from exc
    except sharelinks.BadShareToken as exc:
        raise NotFound("Unknown link") from exc
    detail = state.store.incident_detail(claim.resource_id)
    if claim.owner_id not in AUDIENCES or detail is None:
        raise NotFound("Unknown link")

    i = detail.incident
    confirmed_at = next((e.at for e in detail.events if e.state == "confirmed"), None)
    unit = next((u for u in state.store.list_units() if u.id == i.unit_id), None)
    return ShareView(
        audience=claim.owner_id,  # type: ignore[arg-type]  # checked against AUDIENCES
        expires_at=claim.expires_at,
        incident=SharedIncident(
            type=i.type,
            state=i.state,
            victim_reported=any(r.role == "victim" for r in detail.reports),
            confirmations=count(detail.reports),
            position=_position(detail),
            landmark=_first(r.landmark for r in detail.reports),
            saved_place=_first(r.saved_place for r in detail.reports),
            opened_at=i.opened_at,
            confirmed_at=confirmed_at,
            updated_at=i.updated_at,
            unit=Named(name=unit.name) if unit else None,
        ),
    )
