"""The storage interface, implemented by ``MemoryStore`` and ``PostgresStore``.

Every read that returns user data takes the ``user_id`` of the caller: there is no method
that returns another user's rows. Methods are synchronous; the API calls them from worker
threads (sync handlers, ``asyncio.to_thread``), never on the event loop.
"""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING, Protocol

from app.store.models import (
    Device,
    Incident,
    IncidentState,
    Report,
    ReportOutcome,
    User,
    UserSettings,
)

if TYPE_CHECKING:
    from app.incidents.fusion import FusionParams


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
    def revoke_device(self, device_id: str, at: datetime) -> None: ...

    # reports and incidents
    def record_report(
        self, report: Report, new_incident: Incident, params: FusionParams
    ) -> ReportOutcome:
        """Atomically store ``report`` and attach it to an incident (``fusion.fuse``).

        A retry (same ``reporter_key`` and ``client_report_id``) stores nothing and
        returns the first outcome with ``created=False``. Otherwise the report joins the
        nearest open incident that fusion accepts, or opens ``new_incident``; state
        changes are logged as incident events. Reports are fused one at a time, so two
        witnesses arriving together never open two incidents.
        """
        ...

    def get_incident(self, incident_id: str) -> Incident | None: ...
    def reports_of(self, incident_id: str) -> list[Report]: ...

    def events_of(self, incident_id: str) -> list[tuple[IncidentState, datetime, str | None]]:
        """(state, time, device id) of every state change, oldest first."""
        ...
