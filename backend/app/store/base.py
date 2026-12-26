"""The storage interface, implemented by ``MemoryStore`` and ``PostgresStore``.

Every read that returns user data takes the ``user_id`` of the caller: there is no method
that returns another user's rows. Methods are synchronous; the API calls them from worker
threads (sync handlers, ``asyncio.to_thread``), never on the event loop.
"""

from __future__ import annotations

from collections.abc import Collection
from datetime import datetime
from typing import TYPE_CHECKING, Protocol

from app.store.models import (
    Device,
    DeviceRole,
    Incident,
    IncidentDetail,
    IncidentState,
    Position,
    Purged,
    Report,
    ReportOutcome,
    Responder,
    ResponderAlert,
    Unit,
    User,
    UserSettings,
)

if TYPE_CHECKING:
    from app.incidents.fusion import FusionParams
    from app.incidents.states import Action


class Store(Protocol):
    name: str

    # accounts
    def create_user(self, name: str, at: datetime) -> User: ...
    def get_user(self, user_id: str) -> User | None: ...
    def save_settings(self, user_id: str, settings: UserSettings) -> None: ...

    # pairing
    def add_pairing_code(self, code: str, user_id: str, expires_at: datetime) -> bool:
        """False if the code is already in use (caller draws another one)."""
        ...

    def consume_pairing_code(self, code: str, now: datetime) -> str | None:
        """Atomically: the user id if the code exists and has not expired; the code is gone."""
        ...

    # devices
    def add_device(self, device: Device) -> None: ...
    def active_device_by_token_hash(self, token_hash: str) -> Device | None: ...
    def get_device(self, device_id: str) -> Device | None:
        """Revoked devices too: a report outlives the phone that sent it."""
        ...

    def revoke_device(self, device_id: str, at: datetime) -> None: ...
    def set_device_role(self, device_id: str, role: DeviceRole) -> bool:
        """False if the device does not exist."""
        ...

    # reports and incidents
    def record_report(
        self,
        report: Report,
        new_incident: Incident,
        params: FusionParams,
        *,
        may_open: bool = True,
    ) -> ReportOutcome:
        """Atomically store ``report`` and attach it to an incident (``fusion.fuse``).

        A retry (same ``reporter_key`` and ``client_report_id``) stores nothing and
        returns the first outcome with ``created=False``. Otherwise the report joins the
        nearest open incident that fusion accepts, or opens ``new_incident``; state
        changes are logged as incident events. Reports are fused one at a time, so two
        witnesses arriving together never open two incidents. With ``may_open`` False, a
        report that would open an incident raises ``fusion.CannotOpen``: nothing is stored.
        """
        ...

    def get_incident(self, incident_id: str) -> Incident | None: ...
    def reports_of(self, incident_id: str) -> list[Report]: ...

    def events_of(self, incident_id: str) -> list[tuple[IncidentState, datetime, str | None]]:
        """(state, time, device id) of every state change, oldest first."""
        ...

    def purge(self, before: datetime, now: datetime) -> Purged:
        """Retention (#73, docs/privacy.md). Delete the reports and position updates received
        before ``before``; in incidents and events older than that, forget the exact place
        and the devices. States and times stay: the delays come from them. Pairing codes
        expired at ``now`` are deleted too. Purging twice removes nothing more."""
        ...

    # dispatch (#64)
    def list_incidents(self, states: Collection[IncidentState], limit: int) -> list[IncidentDetail]:
        """Incidents in ``states``, most recently opened first."""
        ...

    def incident_detail(self, incident_id: str) -> IncidentDetail | None: ...

    def apply(
        self, incident_id: str, action: Action, at: datetime, device_id: str | None
    ) -> Incident | None:
        """Atomically apply ``states.decide`` and store its result (incident, events,
        units). None if the incident does not exist; ``decide``'s errors propagate."""
        ...

    def add_position(
        self, incident_id: str, device_id: str, position: Position, at: datetime
    ) -> bool:
        """Store a position update. False (nothing stored) unless the incident is open
        and this device reported it."""
        ...

    def upsert_unit(self, unit: Unit) -> None: ...
    def list_units(self) -> list[Unit]: ...

    # responders near a confirmed incident
    def upsert_responder(self, responder: Responder) -> bool:
        """False if another responder already has this phone number."""
        ...

    def claim_responders(
        self, incident_id: str, radius_m: float, limit: int, at: datetime
    ) -> list[ResponderAlert]:
        """Atomically pick the ``limit`` nearest responders on duty within ``radius_m`` of the
        incident and record that they are alerted. Empty if the incident already has its
        responders: calling it at every report alerts nobody twice."""
        ...

    def drop_responder_alert(self, incident_id: str, responder_id: str) -> None:
        """The SMS could not be sent: this responder was not alerted."""
        ...

    def answer_responder_alert(
        self, phone: str, accepted: bool, since: datetime, at: datetime
    ) -> str | None:
        """Record the answer to the latest alert sent to ``phone`` since ``since``, if its
        incident is still open; the last answer wins. The incident id, or None."""
        ...

    # buyer view (#65)
    def devices_of(self, user_id: str) -> list[Device]:
        """Every device of the account, revoked ones too (their reports still count)."""
        ...

    def incidents_reported_by(
        self, device_ids: Collection[str], start: datetime, end: datetime, limit: int
    ) -> list[IncidentDetail]:
        """Incidents opened in [start, end) with at least one report from ``device_ids``,
        most recently opened first."""
        ...
