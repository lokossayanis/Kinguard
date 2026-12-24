"""Buyer view (#65): the incidents a partner fleet took part in, with their delays.

A fleet console is a device with the role ``buyer``. Its fleet is the other devices of its
own account: the partner's drivers are paired on that account (``POST /admin/pairing-codes``
with ``user_id``). The answer never carries a position, a reporter or a device id.
"""

from __future__ import annotations

import statistics
from datetime import UTC, date, datetime, time, timedelta

from app.core.errors import InvalidPayload
from app.incidents.dispatch import delays_of, timers_of
from app.incidents.schemas import (
    Delays,
    FleetIncident,
    FleetInfo,
    FleetReport,
    Involvement,
    Period,
)
from app.state import AppState
from app.store import Device
from app.store.models import IncidentDetail

MAX_PERIOD_DAYS = 366  # same bound as the web page (web/src/lib/fleet/logic.ts)
# A year of a large fleet stays far below this; past it, the oldest incidents are left out.
FLEET_LIMIT = 5_000


def _start_of(day: date) -> datetime:
    return datetime.combine(day, time.min, tzinfo=UTC)


def _involvement(roles: set[str]) -> Involvement:
    if roles == {"victim"}:
        return "victim"
    return "both" if "victim" in roles else "witness"


def _fleet_incident(d: IncidentDetail, fleet_ids: set[str]) -> FleetIncident:
    ours = [r for r in d.reports if r.device_id in fleet_ids]
    i = d.incident
    return FleetIncident(
        id=i.id,
        type=i.type,
        state=i.state,
        opened_at=i.opened_at,
        involvement=_involvement({r.role for r in ours}),
        fleet_reporters=len({r.device_id for r in ours}),
        delays=delays_of(timers_of(d.events)),
    )


def _median(values: list[float | None]) -> float | None:
    known = [v for v in values if v is not None]
    return round(statistics.median(known), 1) if known else None


def medians(incidents: list[FleetIncident]) -> Delays:
    return Delays(
        to_confirm_s=_median([i.delays.to_confirm_s for i in incidents]),
        to_assign_s=_median([i.delays.to_assign_s for i in incidents]),
        to_arrive_s=_median([i.delays.to_arrive_s for i in incidents]),
    )


def report(state: AppState, console: Device, start: date, end: date) -> FleetReport:
    """Incidents opened from ``start`` to ``end`` (days, UTC, both included)."""
    if end < start or (end - start).days > MAX_PERIOD_DAYS:
        raise InvalidPayload(
            f"Invalid fields: from, to (from ≤ to, at most {MAX_PERIOD_DAYS} days)"
        )
    # Consoles of the account are not drivers: their own reports never count.
    fleet = [d for d in state.store.devices_of(console.user_id) if d.role != "buyer"]
    fleet_ids = {d.id for d in fleet}
    found = state.store.incidents_reported_by(
        fleet_ids, _start_of(start), _start_of(end + timedelta(days=1)), FLEET_LIMIT
    )
    incidents = [_fleet_incident(d, fleet_ids) for d in found]
    user = state.store.get_user(console.user_id)
    return FleetReport(
        fleet=FleetInfo(name=user.name if user else "", devices=sum(d.active for d in fleet)),
        period=Period(from_=start, to=end),
        incidents=incidents,
        medians=medians(incidents),
    )
