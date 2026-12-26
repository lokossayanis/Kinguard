"""Bodies of the report and dispatch API (docs/api/incidents-api.md). Validation happens
here, before any service code runs."""

from __future__ import annotations

from datetime import date, datetime
from typing import Literal, Self
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, Field, field_validator, model_validator

from app.core.phones import parse_phone
from app.ingest.schemas import Body
from app.store.models import (
    DeviceRole,
    DismissReason,
    IncidentState,
    IncidentType,
    PositionSource,
    ReporterRole,
)


class PositionIn(Body):
    lat: float = Field(ge=-90, le=90)
    lon: float = Field(ge=-180, le=180)
    accuracy_m: float = Field(gt=0, le=100_000)
    source: PositionSource
    fixed_at: AwareDatetime  # a time without a timezone is refused: we cannot guess it

    @model_validator(mode="after")
    def _not_null_island(self) -> Self:
        # 0,0 is what a broken location provider sends, never a real place in our area.
        if self.lat == 0 and self.lon == 0:
            raise ValueError("position 0,0 is not a real fix")
        return self


class ReportIn(Body):
    type: IncidentType
    position: PositionIn
    landmark: str | None = Field(default=None, max_length=200)
    saved_place: str | None = Field(default=None, max_length=40)  # label only: "Home"
    role: ReporterRole = "witness"
    client_report_id: UUID
    # Web (PWA) only: a random id the page draws once and keeps in local storage, so that
    # the same browser never counts as two witnesses. Ignored with a device token.
    client_id: str | None = Field(default=None, pattern=r"^[A-Za-z0-9_-]{16,64}$")

    @field_validator("landmark", "saved_place")
    @classmethod
    def _blank_is_none(cls, value: str | None) -> str | None:
        return value or None

    @model_validator(mode="after")
    def _saved_place_matches_source(self) -> Self:
        if (self.position.source == "saved_place") != (self.saved_place is not None):
            raise ValueError("saved_place is required with source saved_place, and only then")
        return self


class ReportOut(BaseModel):
    report_id: str
    incident_id: str
    incident_state: IncidentState
    confirmations: int


# dispatch (#64) ----------------------------------------------------------------------------
UNIT_ID = r"^[a-z0-9_-]{1,40}$"
StateFilter = Literal[
    "open", "all", "reported", "confirmed", "assigned", "en_route", "arrived", "closed",
    "dismissed",
]  # fmt: skip


class AssignIn(Body):
    unit_id: str = Field(pattern=UNIT_ID)


class DismissIn(Body):
    reason: DismissReason = "hoax"


class StateIn(Body):
    state: Literal["en_route", "arrived", "closed"]


class PositionOut(BaseModel):
    lat: float
    lon: float
    accuracy_m: float
    source: PositionSource
    fixed_at: datetime


class ReportView(BaseModel):
    """A report as the dispatcher sees it: what, where, how precise. Never who sent it."""

    type: IncidentType
    role: ReporterRole
    position: PositionOut
    saved_place: str | None
    landmark: str | None
    received_at: datetime


class Timers(BaseModel):
    """First time each state was reached (the Malawi 118 indicators)."""

    reported_at: datetime | None = None
    confirmed_at: datetime | None = None
    assigned_at: datetime | None = None
    en_route_at: datetime | None = None
    arrived_at: datetime | None = None
    closed_at: datetime | None = None
    dismissed_at: datetime | None = None


class Delays(BaseModel):
    """Seconds from the first report; null until reached."""

    to_confirm_s: float | None = None
    to_assign_s: float | None = None
    to_arrive_s: float | None = None


class ResponderAlertOut(BaseModel):
    """A trained responder alerted near the incident. Never their phone number."""

    id: str
    name: str
    lat: float  # their usual place, not a live position
    lon: float
    distance_m: float
    alerted_at: datetime
    accepted: bool | None  # null until they answer
    answered_at: datetime | None


class IncidentOut(BaseModel):
    id: str
    type: IncidentType
    state: IncidentState
    lat: float
    lon: float
    radius_m: float
    confidence: float
    confirmations: int  # independent witnesses (#72)
    reports_count: int
    victim_reported: bool  # one report comes from the person in need
    unit_id: str | None
    opened_at: datetime
    updated_at: datetime
    timers: Timers
    delays: Delays
    reports: list[ReportView]
    last_position: PositionOut | None  # latest update from a victim being transported
    responders: list[ResponderAlertOut]  # nearest first; empty if none was alerted


class IncidentsOut(BaseModel):
    incidents: list[IncidentOut]


class UnitIn(Body):
    name: str = Field(min_length=1, max_length=60)
    lat: float | None = Field(default=None, ge=-90, le=90)
    lon: float | None = Field(default=None, ge=-180, le=180)
    available: bool | None = None  # None: keep as it is (a moving simulator)

    @model_validator(mode="after")
    def _both_or_neither(self) -> Self:
        if (self.lat is None) != (self.lon is None):
            raise ValueError("lat and lon go together")
        return self


class UnitOut(BaseModel):
    id: str
    name: str
    lat: float | None
    lon: float | None
    position_at: datetime | None
    available: bool


class UnitsOut(BaseModel):
    units: list[UnitOut]


class ResponderIn(Body):
    name: str = Field(min_length=1, max_length=60)
    phone: str = Field(max_length=30)  # any usual format; stored in E.164
    lat: float = Field(ge=-90, le=90)
    lon: float = Field(ge=-180, le=180)
    on_duty: bool = False  # opt-in: true once they agreed to be alerted

    @field_validator("phone")
    @classmethod
    def _e164(cls, value: str) -> str:
        phone = parse_phone(value, "BJ")
        if phone is None:
            raise ValueError("not a valid phone number")
        return phone


class ResponderOut(BaseModel):
    id: str
    name: str
    phone: str
    lat: float
    lon: float
    on_duty: bool


class RoleIn(Body):
    role: DeviceRole


# buyer view (#65) --------------------------------------------------------------------------
Involvement = Literal["witness", "victim", "both"]


class FleetIncident(BaseModel):
    """One incident as the buyer sees it. No position, no reporter identity, no device id:
    the incident id is what the insurer quotes to open a file."""

    id: str
    type: IncidentType
    state: IncidentState
    opened_at: datetime
    involvement: Involvement
    fleet_reporters: int  # distinct devices of the fleet among the reporters
    delays: Delays


class FleetInfo(BaseModel):
    name: str
    devices: int  # active devices of the fleet, consoles excluded


class Period(BaseModel):
    from_: date = Field(serialization_alias="from")
    to: date


class FleetReport(BaseModel):
    fleet: FleetInfo
    period: Period
    incidents: list[FleetIncident]
    medians: Delays  # over the incidents that reached each step; null when none
