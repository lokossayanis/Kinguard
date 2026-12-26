"""In-memory store: tests, local dev and the demo fallback. Lost on restart.

One re-entrant lock guards everything, because the API calls the store from several
worker threads.
"""

from __future__ import annotations

import itertools
import threading
from collections import Counter
from collections.abc import Collection
from dataclasses import replace
from datetime import datetime

from app.incidents.fusion import (
    OPEN_STATES,
    Candidate,
    FusionParams,
    Sighting,
    distance_m,
    fuse,
    weight_of,
)
from app.incidents.states import Action, Assign, decide
from app.incidents.witnesses import NETWORK_KEY_TTL, count
from app.store.models import (
    BLUR_DECIMALS,
    BLUR_RADIUS_M,
    Device,
    DeviceRole,
    Incident,
    IncidentDetail,
    IncidentEvent,
    IncidentState,
    Position,
    Purged,
    Report,
    ReportOutcome,
    Responder,
    ResponderAlert,
    TrackedPosition,
    Unit,
    User,
    UserSettings,
)


class MemoryStore:
    name = "memory"

    def __init__(self) -> None:
        self._users: dict[str, User] = {}
        self._codes: dict[str, tuple[str, datetime]] = {}
        self._devices: dict[str, Device] = {}
        self._incidents: dict[str, Incident] = {}
        self._reports: dict[str, Report] = {}
        self._report_keys: dict[tuple[str, str], str] = {}  # (reporter, client id) → report
        # (incident, state, at, device): the dispatch timers come from here (#64)
        self._events: list[tuple[str, IncidentState, datetime, str | None]] = []
        self._positions: dict[str, list[TrackedPosition]] = {}
        self._units: dict[str, Unit] = {}
        self._responders: dict[str, Responder] = {}
        self._alerts: dict[tuple[str, str], ResponderAlert] = {}  # (incident, responder)
        self._user_ids = itertools.count(1)
        self._lock = threading.RLock()

    # accounts
    def create_user(self, name: str, at: datetime) -> User:
        with self._lock:
            user = User(id=f"usr_{next(self._user_ids)}", name=name, created_at=at)
            self._users[user.id] = user
            return user

    def get_user(self, user_id: str) -> User | None:
        with self._lock:
            return self._users.get(user_id)

    def save_settings(self, user_id: str, settings: UserSettings) -> None:
        with self._lock:
            self._users[user_id].settings = settings

    # pairing
    def add_pairing_code(self, code: str, user_id: str, expires_at: datetime) -> bool:
        with self._lock:
            if code in self._codes:
                return False
            self._codes[code] = (user_id, expires_at)
            return True

    def consume_pairing_code(self, code: str, now: datetime) -> str | None:
        with self._lock:
            entry = self._codes.pop(code, None)
            if entry is None or entry[1] <= now:
                return None
            return entry[0]

    # devices
    def add_device(self, device: Device) -> None:
        with self._lock:
            self._devices[device.id] = device

    def active_device_by_token_hash(self, token_hash: str) -> Device | None:
        with self._lock:
            return next(
                (d for d in self._devices.values() if d.token_hash == token_hash and d.active),
                None,
            )

    def get_device(self, device_id: str) -> Device | None:
        with self._lock:
            return self._devices.get(device_id)

    def set_device_role(self, device_id: str, role: DeviceRole) -> bool:
        with self._lock:
            device = self._devices.get(device_id)
            if device is None:
                return False
            self._devices[device_id] = replace(device, role=role)
            return True

    def revoke_device(self, device_id: str, at: datetime) -> None:
        with self._lock:
            device = self._devices.get(device_id)
            if device and device.active:
                self._devices[device_id] = replace(device, revoked_at=at)

    # reports and incidents
    def record_report(
        self,
        report: Report,
        new_incident: Incident,
        params: FusionParams,
        *,
        may_open: bool = True,
    ) -> ReportOutcome:
        with self._lock:
            known = self._report_keys.get((report.reporter_key, report.client_report_id))
            if known is not None:
                return self._outcome(self._reports[known], created=False)
            self._forget_networks(report.received_at - NETWORK_KEY_TTL)
            strikes = self._strikes(report.received_at - params.strike_window)
            by_incident: dict[str, list[Sighting]] = {}
            for r in self._reports.values():
                assert r.incident_id is not None
                if self._incidents[r.incident_id].state in OPEN_STATES:
                    sighting = self._sighting(r, params, strikes)
                    by_incident.setdefault(r.incident_id, []).append(sighting)
            candidates = [
                Candidate(self._incidents[i], sightings) for i, sightings in by_incident.items()
            ]
            new = self._sighting(report, params, strikes)
            decision = fuse(
                new, report.type, candidates, new_incident, params, may_open=may_open
            )  # fmt: skip
            incident = decision.incident
            self._incidents[incident.id] = incident
            for state, device_id in decision.new_states:
                self._events.append((incident.id, state, report.received_at, device_id))
            stored = replace(report, incident_id=incident.id)
            self._reports[stored.id] = stored
            self._report_keys[(stored.reporter_key, stored.client_report_id)] = stored.id
            return self._outcome(stored, created=True)

    def _forget_networks(self, before: datetime) -> None:
        for r in list(self._reports.values()):
            if r.network_key and r.received_at < before:
                self._reports[r.id] = replace(r, network_key=None)

    def _strikes(self, since: datetime) -> Counter[str]:
        """Incidents dismissed as hoaxes since then, per sender who reported them."""
        hoaxes = {
            i.id
            for i in self._incidents.values()
            if i.dismissed_as == "hoax" and i.updated_at >= since
        }
        return Counter(
            key
            for key, _ in {
                (r.reporter_key, r.incident_id)
                for r in self._reports.values()
                if r.incident_id in hoaxes
            }
        )

    def _sighting(self, r: Report, params: FusionParams, strikes: Counter[str]) -> Sighting:
        device = self._devices.get(r.device_id) if r.device_id else None
        weight, trusted = weight_of(
            r.device_id,
            device.role if device else None,
            device.reputation if device else None,
            params,
            strikes[r.reporter_key],
        )
        p = r.position
        return Sighting(
            r.reporter_key, p.lat, p.lon, p.accuracy_m, r.received_at, weight, trusted,
            r.device_id, r.witness_key, r.network_key,
        )  # fmt: skip

    def events_of(self, incident_id: str) -> list[tuple[IncidentState, datetime, str | None]]:
        with self._lock:
            return [(s, at, d) for i, s, at, d in self._events if i == incident_id]

    def _outcome(self, report: Report, *, created: bool) -> ReportOutcome:
        assert report.incident_id is not None
        return ReportOutcome(
            report_id=report.id,
            incident=self._incidents[report.incident_id],
            confirmations=count(self.reports_of(report.incident_id)),
            created=created,
        )

    def get_incident(self, incident_id: str) -> Incident | None:
        with self._lock:
            return self._incidents.get(incident_id)

    def reports_of(self, incident_id: str) -> list[Report]:
        with self._lock:
            found = [r for r in self._reports.values() if r.incident_id == incident_id]
            return sorted(found, key=lambda r: r.received_at)

    def purge(self, before: datetime, now: datetime) -> Purged:
        with self._lock:
            old = {r.id for r in self._reports.values() if r.received_at < before}
            self._reports = {k: r for k, r in self._reports.items() if k not in old}
            self._report_keys = {k: r for k, r in self._report_keys.items() if r not in old}

            tracked = sum(map(len, self._positions.values()))
            kept = {
                i: [p for p in ps if p.received_at >= before] for i, ps in self._positions.items()
            }
            self._positions = {i: ps for i, ps in kept.items() if ps}

            blurred = 0
            for i in list(self._incidents.values()):
                lat, lon = round(i.lat, BLUR_DECIMALS), round(i.lon, BLUR_DECIMALS)
                if i.updated_at < before and (i.lat, i.lon) != (lat, lon):
                    radius = max(i.radius_m, BLUR_RADIUS_M)
                    self._incidents[i.id] = replace(i, lat=lat, lon=lon, radius_m=radius)
                    blurred += 1
            self._events = [
                (i, state, at, device if at >= before else None)
                for i, state, at, device in self._events
            ]

            alerts = len(self._alerts)
            self._alerts = {k: a for k, a in self._alerts.items() if a.alerted_at >= before}

            codes = len(self._codes)
            self._codes = {c: v for c, v in self._codes.items() if v[1] > now}
            return Purged(
                reports=len(old),
                positions=tracked - sum(map(len, self._positions.values())),
                blurred=blurred,
                codes=codes - len(self._codes),
                alerts=alerts - len(self._alerts),
            )

    # dispatch
    def list_incidents(self, states: Collection[IncidentState], limit: int) -> list[IncidentDetail]:
        with self._lock:
            found = [i for i in self._incidents.values() if i.state in states]
            found.sort(key=lambda i: (i.opened_at, i.id), reverse=True)
            return [self._detail(i) for i in found[:limit]]

    def incident_detail(self, incident_id: str) -> IncidentDetail | None:
        with self._lock:
            incident = self._incidents.get(incident_id)
            return self._detail(incident) if incident else None

    def _detail(self, incident: Incident) -> IncidentDetail:
        events = [IncidentEvent(s, at, d) for s, at, d in self.events_of(incident.id)]
        positions = self._positions.get(incident.id)
        return IncidentDetail(
            incident,
            self.reports_of(incident.id),
            events,
            positions[-1] if positions else None,
            self._alerts_of(incident.id),
        )

    def _alerts_of(self, incident_id: str) -> list[ResponderAlert]:
        found = [
            replace(a, responder=self._responders[r])
            for (i, r), a in self._alerts.items()
            if i == incident_id
        ]
        return sorted(found, key=lambda a: (a.distance_m, a.responder.id))

    def apply(
        self, incident_id: str, action: Action, at: datetime, device_id: str | None
    ) -> Incident | None:
        with self._lock:
            incident = self._incidents.get(incident_id)
            if incident is None:
                return None
            unit = self._units.get(action.unit_id) if isinstance(action, Assign) else None
            t = decide(incident, action, unit, at)
            if not t.changed:
                return incident
            self._incidents[incident_id] = t.incident
            for state in t.events:
                self._events.append((incident_id, state, at, device_id))
            for unit_id, available in ((t.free_unit, True), (t.take_unit, False)):
                if unit_id and unit_id in self._units:
                    self._units[unit_id] = replace(self._units[unit_id], available=available)
            return t.incident

    def add_position(
        self, incident_id: str, device_id: str, position: Position, at: datetime
    ) -> bool:
        with self._lock:
            incident = self._incidents.get(incident_id)
            if incident is None or incident.state not in OPEN_STATES:
                return False
            if not any(r.device_id == device_id for r in self.reports_of(incident_id)):
                return False
            tracked = TrackedPosition(position, device_id, at)
            self._positions.setdefault(incident_id, []).append(tracked)
            return True

    def upsert_unit(self, unit: Unit) -> None:
        with self._lock:
            self._units[unit.id] = unit

    def list_units(self) -> list[Unit]:
        with self._lock:
            return sorted(self._units.values(), key=lambda u: u.id)

    # responders
    def upsert_responder(self, responder: Responder) -> bool:
        with self._lock:
            others = (r for r in self._responders.values() if r.id != responder.id)
            if any(r.phone == responder.phone for r in others):
                return False
            self._responders[responder.id] = responder
            return True

    def claim_responders(
        self, incident_id: str, radius_m: float, limit: int, at: datetime
    ) -> list[ResponderAlert]:
        with self._lock:
            incident = self._incidents.get(incident_id)
            if incident is None or any(i == incident_id for i, _ in self._alerts):
                return []
            near = [
                ResponderAlert(r, d, at)
                for r in self._responders.values()
                if r.on_duty
                and (d := distance_m(incident.lat, incident.lon, r.lat, r.lon)) <= radius_m
            ]
            near.sort(key=lambda a: (a.distance_m, a.responder.id))
            for a in near[:limit]:
                self._alerts[(incident_id, a.responder.id)] = a
            return near[:limit]

    def drop_responder_alert(self, incident_id: str, responder_id: str) -> None:
        with self._lock:
            self._alerts.pop((incident_id, responder_id), None)

    def answer_responder_alert(
        self, phone: str, accepted: bool, since: datetime, at: datetime
    ) -> str | None:
        with self._lock:
            found = [
                (a.alerted_at, key)
                for key, a in self._alerts.items()
                if self._responders[key[1]].phone == phone
                and a.alerted_at >= since
                and self._incidents[key[0]].state in OPEN_STATES
            ]
            if not found:
                return None
            _, key = max(found)
            self._alerts[key] = replace(self._alerts[key], accepted=accepted, answered_at=at)
            return key[0]

    # buyer view
    def devices_of(self, user_id: str) -> list[Device]:
        with self._lock:
            found = [d for d in self._devices.values() if d.user_id == user_id]
            return sorted(found, key=lambda d: d.id)

    def incidents_reported_by(
        self, device_ids: Collection[str], start: datetime, end: datetime, limit: int
    ) -> list[IncidentDetail]:
        wanted = set(device_ids)
        with self._lock:
            ids = {r.incident_id for r in self._reports.values() if r.device_id in wanted}
            found = [
                i for i in self._incidents.values() if i.id in ids and start <= i.opened_at < end
            ]
            found.sort(key=lambda i: (i.opened_at, i.id), reverse=True)
            return [self._detail(i) for i in found[:limit]]
