"""Rows of the store. They mirror the tables in ``backend/migrations``."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Literal

# buyer: a fleet console (ride-hailing platform, insurer) reading its own fleet's incidents (#65)
DeviceRole = Literal["public", "partner", "responder", "dispatcher", "buyer"]
IncidentType = Literal["road_crash", "childbirth", "injury", "fire", "flood", "other"]
PositionSource = Literal["gps", "network", "saved_place", "manual"]
ReporterRole = Literal["witness", "victim"]
IncidentState = Literal[
    "reported", "confirmed", "assigned", "en_route", "arrived", "closed", "dismissed"
]
DismissReason = Literal["hoax", "duplicate"]  # duplicate: or an honest mistake, no penalty


@dataclass(frozen=True, slots=True)
class TrustedPerson:
    name: str
    phone: str  # E.164


@dataclass(frozen=True, slots=True)
class UserSettings:
    country: str = "BJ"
    language: str = "fr"
    trusted_person: TrustedPerson | None = None  # the relative alerted for this person


@dataclass(slots=True)
class User:
    id: str
    name: str
    created_at: datetime
    settings: UserSettings = field(default_factory=UserSettings)


@dataclass(frozen=True, slots=True)
class Device:
    id: str
    user_id: str
    token_hash: str
    model: str
    os_version: int
    app_version: str
    locale: str
    created_at: datetime
    revoked_at: datetime | None = None
    role: DeviceRole = "public"
    reputation: float = 1.0  # base weight of its reports; hoaxes lower it further (#72)

    @property
    def active(self) -> bool:
        return self.revoked_at is None


# reports and incidents (#62) ---------------------------------------------------------------
@dataclass(frozen=True, slots=True)
class Position:
    """Modelled on AML: where, how precise, from what, and when the fix was taken."""

    lat: float
    lon: float
    accuracy_m: float
    source: PositionSource
    fixed_at: datetime


@dataclass(frozen=True, slots=True)
class Report:
    id: str
    reporter_key: str  # "dev:<device id>", "web:<hmac of the PWA id>" or "sms:<hmac of the number>"
    client_report_id: str  # UUID chosen by the phone; retries reuse it
    type: IncidentType
    role: ReporterRole
    position: Position
    received_at: datetime
    device_id: str | None = None  # None for the web (PWA)
    landmark: str | None = None
    saved_place: str | None = None  # label only ("Home"), never the stored coordinates
    incident_id: str | None = None  # set by the store when the report is recorded
    # To count independent people (app/incidents/witnesses.py): the account of an ordinary
    # paired phone, and a keyed hash of the network, forgotten after a day.
    witness_key: str | None = None
    network_key: str | None = None

    @property
    def witness(self) -> str:
        return self.witness_key or self.reporter_key


@dataclass(frozen=True, slots=True)
class Incident:
    id: str
    type: IncidentType
    state: IncidentState
    lat: float
    lon: float
    radius_m: float
    confidence: float
    opened_at: datetime
    updated_at: datetime
    unit_id: str | None = None  # the unit assigned by the dispatcher (#64)
    dismissed_as: DismissReason | None = None


@dataclass(frozen=True, slots=True)
class Unit:
    """A (simulated) ambulance on the dispatch map."""

    id: str
    name: str
    lat: float | None = None
    lon: float | None = None
    position_at: datetime | None = None
    available: bool = True


@dataclass(frozen=True, slots=True)
class Responder:
    """A trained volunteer near their usual place, alerted by SMS while on duty."""

    id: str
    name: str
    phone: str  # E.164
    lat: float
    lon: float
    on_duty: bool = False


@dataclass(frozen=True, slots=True)
class ResponderAlert:
    """A responder asked to go to an incident; ``accepted`` is None until they answer."""

    responder: Responder
    distance_m: float
    alerted_at: datetime
    accepted: bool | None = None
    answered_at: datetime | None = None


@dataclass(frozen=True, slots=True)
class IncidentEvent:
    state: IncidentState
    at: datetime
    device_id: str | None = None  # who caused it: a reporter, a dispatcher, a responder


@dataclass(frozen=True, slots=True)
class TrackedPosition:
    """A position update from a phone during an open incident (victim being transported)."""

    position: Position
    device_id: str | None
    received_at: datetime


@dataclass(frozen=True, slots=True)
class IncidentDetail:
    """Everything the dispatch map shows for one incident."""

    incident: Incident
    reports: list[Report]
    events: list[IncidentEvent]
    last_position: TrackedPosition | None = None
    responders: list[ResponderAlert] = field(default_factory=list)  # nearest first


# An incident past retention keeps its place to 0.01 degree only (about 1.1 km, a district),
# with a radius that says so: the centroid of a single report is someone's exact position.
BLUR_DECIMALS = 2
BLUR_RADIUS_M = 800.0  # half the diagonal of that square, rounded up


@dataclass(frozen=True, slots=True)
class Purged:
    """What ``Store.purge`` removed (#73)."""

    reports: int = 0
    positions: int = 0  # updates of a victim being transported
    blurred: int = 0  # incidents whose exact place was forgotten
    codes: int = 0  # expired pairing codes
    alerts: int = 0  # which responder was asked for which incident


@dataclass(frozen=True, slots=True)
class ReportOutcome:
    """What ``POST /reports`` answers. ``created`` is False for a retry of a known report."""

    report_id: str
    incident: Incident
    confirmations: int  # independent witnesses on the incident
    created: bool
