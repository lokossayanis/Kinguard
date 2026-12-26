"""Postgres store (Supabase): accounts, pairing codes, devices, reports and incidents.

The backend connects with a role that bypasses RLS, so every query here filters by the
owner itself.
"""

from __future__ import annotations

import secrets
from collections.abc import Collection, Sequence
from datetime import datetime
from typing import Any

from psycopg.errors import UniqueViolation
from psycopg_pool import ConnectionPool

from app.incidents.fusion import OPEN_STATES, Candidate, FusionParams, Sighting, fuse, weight_of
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
    TrustedPerson,
    Unit,
    User,
    UserSettings,
)

USER_COLUMNS = "id, name, created_at, country, language::text, trusted_name, trusted_phone"
DEVICE_COLUMNS = (
    "id, user_id, token_hash, model, os_version, app_version, locale, created_at, revoked_at"
)
DEVICE_SELECT = DEVICE_COLUMNS + ", role::text, reputation"


# PostGIS lives in the ``extensions`` schema on Supabase: names are qualified so the
# queries do not depend on the connection's search_path.
def _point(lon: str, lat: str) -> str:
    return (
        f"extensions.st_setsrid(extensions.st_makepoint({lon}, {lat}), 4326)::extensions.geography"
    )


POINT = _point("%s", "%s")
LAT = "extensions.st_y(centroid::extensions.geometry)"
LON = "extensions.st_x(centroid::extensions.geometry)"


def _lat_lon(column: str) -> str:
    return (
        f"extensions.st_y({column}::extensions.geometry), "
        f"extensions.st_x({column}::extensions.geometry)"
    )


INCIDENT_SELECT = (
    f"id, type::text, state::text, {_lat_lon('centroid')}, radius_m, confidence, "
    "opened_at, updated_at, unit_id, dismissed_as"
)
REPORT_SELECT = (
    "id, reporter_key, client_report_id::text, type::text, role::text, "
    f"{_lat_lon('position')}, accuracy_m, source::text, fixed_at, received_at, device_id, "
    "landmark, saved_place, incident_id, witness_key, network_key"
)


def _user(r: Sequence[Any]) -> User:
    trusted = TrustedPerson(r[5], r[6]) if r[5] else None
    settings = UserSettings(r[3], r[4], trusted)
    return User(id=r[0], name=r[1], created_at=r[2], settings=settings)


def _device(r: Sequence[Any]) -> Device:
    return Device(r[0], r[1], r[2].strip(), r[3], r[4], r[5], r[6], r[7], r[8], r[9], r[10])


def _incident(r: Sequence[Any]) -> Incident:
    return Incident(r[0], r[1], r[2], r[3], r[4], r[5], r[6], r[7], r[8], r[9], r[10])


def _report(r: Sequence[Any]) -> Report:
    position = Position(lat=r[5], lon=r[6], accuracy_m=r[7], source=r[8], fixed_at=r[9])
    return Report(
        id=r[0], reporter_key=r[1], client_report_id=r[2], type=r[3], role=r[4],
        position=position, received_at=r[10], device_id=r[11], landmark=r[12],
        saved_place=r[13], incident_id=r[14], witness_key=r[15], network_key=r[16],
    )  # fmt: skip


# Reports are fused one at a time: two witnesses of the same crash arriving together must
# not each open an incident. One transaction-level advisory lock serializes fusion; it is
# held for a few milliseconds per report, far below what a city sends.
FUSION_LOCK = 0x4B47_4655  # "KGFU"

SIGHTING_SELECT = (
    f"r.incident_id, r.reporter_key, {_lat_lon('r.position')}, r.accuracy_m, r.received_at, "
    "r.device_id, r.witness_key, r.network_key, d.role::text, d.reputation"
)


UNIT_SELECT = f"id, name, {_lat_lon('position')}, position_at, available"


def _unit(r: Sequence[Any]) -> Unit:
    return Unit(r[0], r[1], r[2], r[3], r[4], r[5])


RESPONDER_SELECT = f"r.id, r.name, r.phone, {_lat_lon('r.position')}, r.on_duty"


def _alert(r: Sequence[Any]) -> ResponderAlert:
    return ResponderAlert(Responder(*r[:6]), *r[6:10])


class _Duplicate(Exception):
    """A concurrent retry stored the same report first: roll back and read it."""


class PostgresStore:
    name = "postgres"

    def __init__(self, url: str, *, min_size: int = 1, max_size: int = 10) -> None:
        # Supabase's transaction pooler does not keep prepared statements: disable them.
        self.pool = ConnectionPool(
            url, min_size=min_size, max_size=max_size, open=True,
            kwargs={"prepare_threshold": None, "autocommit": False},
        )  # fmt: skip

    def close(self) -> None:
        self.pool.close()

    def _one(self, sql: str, params: Sequence[Any]) -> Sequence[Any] | None:
        with self.pool.connection() as conn:
            return conn.execute(sql, params).fetchone()

    def _exec(self, sql: str, params: Sequence[Any]) -> int:
        with self.pool.connection() as conn:
            return conn.execute(sql, params).rowcount

    # accounts
    def create_user(self, name: str, at: datetime) -> User:
        user_id = f"usr_{secrets.token_hex(8)}"
        row = self._one(
            f"insert into users (id, name, created_at) values (%s, %s, %s) returning {USER_COLUMNS}",
            (user_id, name, at),
        )
        assert row is not None
        return _user(row)

    def get_user(self, user_id: str) -> User | None:
        row = self._one(f"select {USER_COLUMNS} from users where id = %s", (user_id,))
        return _user(row) if row else None

    def save_settings(self, user_id: str, settings: UserSettings) -> None:
        t = settings.trusted_person
        self._exec(
            """update users set country = %s, language = %s::ui_language, trusted_name = %s,
                   trusted_phone = %s
               where id = %s""",
            (
                settings.country, settings.language, t.name if t else None,
                t.phone if t else None, user_id,
            ),
        )  # fmt: skip

    # pairing
    def add_pairing_code(self, code: str, user_id: str, expires_at: datetime) -> bool:
        return bool(
            self._exec(
                """insert into pairing_codes (code, user_id, expires_at) values (%s, %s, %s)
                   on conflict (code) do nothing""",
                (code, user_id, expires_at),
            )
        )

    def consume_pairing_code(self, code: str, now: datetime) -> str | None:
        # delete ... returning is atomic: two phones racing on one code, only one wins.
        row = self._one(
            "delete from pairing_codes where code = %s returning user_id, expires_at", (code,)
        )
        if row is None or row[1] <= now:
            return None
        return row[0]

    # devices
    def add_device(self, device: Device) -> None:
        self._exec(
            f"insert into devices ({DEVICE_COLUMNS}) values (%s, %s, %s, %s, %s, %s, %s, %s, %s)",
            (
                device.id, device.user_id, device.token_hash, device.model, device.os_version,
                device.app_version, device.locale, device.created_at, device.revoked_at,
            ),
        )  # fmt: skip

    def active_device_by_token_hash(self, token_hash: str) -> Device | None:
        row = self._one(
            f"select {DEVICE_SELECT} from devices where token_hash = %s and revoked_at is null",
            (token_hash,),
        )
        return _device(row) if row else None

    def get_device(self, device_id: str) -> Device | None:
        row = self._one(f"select {DEVICE_SELECT} from devices where id = %s", (device_id,))
        return _device(row) if row else None

    def set_device_role(self, device_id: str, role: DeviceRole) -> bool:
        return bool(self._exec("update devices set role = %s where id = %s", (role, device_id)))

    def revoke_device(self, device_id: str, at: datetime) -> None:
        self._exec(
            "update devices set revoked_at = %s where id = %s and revoked_at is null",
            (at, device_id),
        )

    # reports and incidents
    def record_report(
        self,
        report: Report,
        new_incident: Incident,
        params: FusionParams,
        *,
        may_open: bool = True,
    ) -> ReportOutcome:
        try:
            with self.pool.connection() as conn, conn.transaction():
                conn.execute("select pg_advisory_xact_lock(%s)", (FUSION_LOCK,))
                known = self._known_report(conn, report)
                if known is not None:
                    return self._outcome(conn, known, created=False)
                conn.execute(
                    """update reports set network_key = null
                       where network_key is not null and received_at < %s""",
                    (report.received_at - NETWORK_KEY_TTL,),
                )
                new = self._new_sighting(conn, report, params)
                candidates = self._candidates(conn, report, params)
                decision = fuse(
                    new, report.type, candidates, new_incident, params, may_open=may_open
                )  # fmt: skip
                incident = decision.incident
                if decision.is_new:
                    self._insert_incident(conn, incident)
                else:
                    self._update_incident(conn, incident)
                for state, device_id in decision.new_states:
                    conn.execute(
                        """insert into incident_events (incident_id, state, at, device_id)
                           values (%s, %s, %s, %s)""",
                        (incident.id, state, report.received_at, device_id),
                    )
                row = conn.execute(
                    f"""insert into reports (id, incident_id, device_id, reporter_key,
                           client_report_id, type, role, position, accuracy_m, source,
                           fixed_at, received_at, landmark, saved_place, witness_key,
                           network_key)
                        values (%s, %s, %s, %s, %s, %s, %s, {POINT}, %s, %s, %s, %s, %s, %s,
                                %s, %s)
                        on conflict (reporter_key, client_report_id) do nothing
                        returning id""",
                    (
                        report.id, incident.id, report.device_id, report.reporter_key,
                        report.client_report_id, report.type, report.role,
                        report.position.lon, report.position.lat, report.position.accuracy_m,
                        report.position.source, report.position.fixed_at, report.received_at,
                        report.landmark, report.saved_place, report.witness_key,
                        report.network_key,
                    ),
                ).fetchone()  # fmt: skip
                if row is None:
                    raise _Duplicate
                return self._outcome(conn, report.id, created=True)
        except _Duplicate:
            with self.pool.connection() as conn:
                known = self._known_report(conn, report)
                assert known is not None
                return self._outcome(conn, known, created=False)

    @staticmethod
    def _known_report(conn, report: Report) -> str | None:
        row = conn.execute(
            "select id from reports where reporter_key = %s and client_report_id = %s",
            (report.reporter_key, report.client_report_id),
        ).fetchone()
        return row[0] if row else None

    @staticmethod
    def _strikes(conn, reporter_keys: Collection[str], since: datetime) -> dict[str, int]:
        """Incidents dismissed as hoaxes since then, per sender who reported them."""
        rows = conn.execute(
            """select r.reporter_key, count(distinct i.id) from reports r
               join incidents i on i.id = r.incident_id
               where r.reporter_key = any(%s) and i.dismissed_as = 'hoax' and i.updated_at >= %s
               group by r.reporter_key""",
            (sorted(reporter_keys), since),
        ).fetchall()
        return dict(rows)

    def _new_sighting(self, conn, report: Report, params: FusionParams) -> Sighting:
        role = reputation = None
        if report.device_id is not None:
            row = conn.execute(
                "select role::text, reputation from devices where id = %s", (report.device_id,)
            ).fetchone()
            role, reputation = row if row else (None, None)
        since = report.received_at - params.strike_window
        strikes = self._strikes(conn, [report.reporter_key], since)
        weight, trusted = weight_of(
            report.device_id, role, reputation, params, strikes.get(report.reporter_key, 0)
        )
        p = report.position
        return Sighting(
            report.reporter_key, p.lat, p.lon, p.accuracy_m, report.received_at, weight,
            trusted, report.device_id, report.witness_key, report.network_key,
        )  # fmt: skip

    def _candidates(self, conn, report: Report, params: FusionParams) -> list[Candidate]:
        """Open incidents near the report with a recent report (PostGIS pre-filter);
        ``fuse`` then applies the exact rules, the same as the memory store. The rows are
        locked: a dispatcher's change waits, so fusion never writes back a stale state."""
        p = report.position
        rows = conn.execute(
            f"""select {INCIDENT_SELECT} from incidents i
                where i.state = any(%s::incident_state[])
                  and extensions.st_dwithin(i.centroid, {POINT}, %s)
                  and exists (select 1 from reports r
                              where r.incident_id = i.id and r.received_at >= %s)
                for update of i""",
            (
                sorted(OPEN_STATES), p.lon, p.lat, params.search_m,
                report.received_at - params.window,
            ),
        ).fetchall()  # fmt: skip
        incidents = {r[0]: _incident(r) for r in rows}
        if not incidents:
            return []
        sightings: dict[str, list[Sighting]] = {i: [] for i in incidents}
        found = conn.execute(
            f"""select {SIGHTING_SELECT} from reports r left join devices d on d.id = r.device_id
                where r.incident_id = any(%s) order by r.received_at, r.id""",
            (list(incidents),),
        ).fetchall()
        since = report.received_at - params.strike_window
        strikes = self._strikes(conn, {r[1] for r in found}, since)
        for r in found:
            weight, trusted = weight_of(r[6], r[9], r[10], params, strikes.get(r[1], 0))
            sightings[r[0]].append(
                Sighting(r[1], r[2], r[3], r[4], r[5], weight, trusted, r[6], r[7], r[8])
            )
        return [Candidate(incidents[i], s) for i, s in sightings.items()]

    @staticmethod
    def _update_incident(conn, incident: Incident) -> None:
        conn.execute(
            f"""update incidents set type = %s, state = %s, centroid = {POINT}, radius_m = %s,
                   confidence = %s, updated_at = %s
                where id = %s""",
            (
                incident.type, incident.state, incident.lon, incident.lat, incident.radius_m,
                incident.confidence, incident.updated_at, incident.id,
            ),
        )  # fmt: skip

    @staticmethod
    def _insert_incident(conn, incident: Incident) -> None:
        conn.execute(
            f"""insert into incidents (id, type, state, centroid, radius_m, confidence,
                   opened_at, updated_at)
                values (%s, %s, %s, {POINT}, %s, %s, %s, %s)""",
            (
                incident.id, incident.type, incident.state, incident.lon, incident.lat,
                incident.radius_m, incident.confidence, incident.opened_at, incident.updated_at,
            ),
        )  # fmt: skip

    @staticmethod
    def _outcome(conn, report_id: str, *, created: bool) -> ReportOutcome:
        row = conn.execute(
            f"""select {INCIDENT_SELECT} from incidents
                where id = (select r.incident_id from reports r where r.id = %s)""",
            (report_id,),
        ).fetchone()
        assert row is not None
        incident = _incident(row)
        reports = conn.execute(
            f"select {REPORT_SELECT} from reports where incident_id = %s order by received_at, id",
            (incident.id,),
        ).fetchall()
        return ReportOutcome(report_id, incident, count([_report(r) for r in reports]), created)

    def get_incident(self, incident_id: str) -> Incident | None:
        row = self._one(f"select {INCIDENT_SELECT} from incidents where id = %s", (incident_id,))
        return _incident(row) if row else None

    def reports_of(self, incident_id: str) -> list[Report]:
        with self.pool.connection() as conn:
            rows = conn.execute(
                f"select {REPORT_SELECT} from reports where incident_id = %s "
                "order by received_at, id",
                (incident_id,),
            ).fetchall()
        return [_report(r) for r in rows]

    def events_of(self, incident_id: str) -> list[tuple[IncidentState, datetime, str | None]]:
        with self.pool.connection() as conn:
            rows = conn.execute(
                "select state::text, at, device_id from incident_events "
                "where incident_id = %s order by at, id",
                (incident_id,),
            ).fetchall()
        return [(r[0], r[1], r[2]) for r in rows]

    def purge(self, before: datetime, now: datetime) -> Purged:
        # One statement per transaction: locks stay short, and a failure half-way leaves
        # nothing to repair since the next run does the rest.
        reports = self._exec("delete from reports where received_at < %s", (before,))
        positions = self._exec("delete from incident_positions where received_at < %s", (before,))
        blurred = self._exec(
            f"""update incidents i set centroid = {_point("b.lon", "b.lat")},
                   radius_m = greatest(i.radius_m, %s)
                from (select id, round({LAT}::numeric, %s)::float8 as lat,
                             round({LON}::numeric, %s)::float8 as lon,
                             {LAT} as was_lat, {LON} as was_lon
                      from incidents where updated_at < %s) b
                where b.id = i.id and (b.lat <> b.was_lat or b.lon <> b.was_lon)""",
            (BLUR_RADIUS_M, BLUR_DECIMALS, BLUR_DECIMALS, before),
        )
        self._exec(
            "update incident_events set device_id = null where at < %s and device_id is not null",
            (before,),
        )
        alerts = self._exec("delete from responder_alerts where alerted_at < %s", (before,))
        codes = self._exec("delete from pairing_codes where expires_at <= %s", (now,))
        return Purged(
            reports=reports, positions=positions, blurred=blurred, codes=codes, alerts=alerts
        )

    # dispatch
    def list_incidents(self, states: Collection[IncidentState], limit: int) -> list[IncidentDetail]:
        with self.pool.connection() as conn:
            rows = conn.execute(
                f"""select {INCIDENT_SELECT} from incidents
                    where state = any(%s::incident_state[])
                    order by opened_at desc, id desc limit %s""",
                (sorted(states), limit),
            ).fetchall()
            return self._details(conn, [_incident(r) for r in rows])

    def incident_detail(self, incident_id: str) -> IncidentDetail | None:
        with self.pool.connection() as conn:
            row = conn.execute(
                f"select {INCIDENT_SELECT} from incidents where id = %s", (incident_id,)
            ).fetchone()
            return self._details(conn, [_incident(row)])[0] if row else None

    @staticmethod
    def _details(conn, incidents: list[Incident]) -> list[IncidentDetail]:
        """Reports, events and last position of several incidents in four queries."""
        ids = [i.id for i in incidents]
        if not ids:
            return []
        reports: dict[str, list[Report]] = {i: [] for i in ids}
        for r in conn.execute(
            f"select {REPORT_SELECT} from reports where incident_id = any(%s) "
            "order by received_at, id",
            (ids,),
        ).fetchall():
            reports[r[14]].append(_report(r))
        events: dict[str, list[IncidentEvent]] = {i: [] for i in ids}
        for r in conn.execute(
            "select incident_id, state::text, at, device_id from incident_events "
            "where incident_id = any(%s) order by at, id",
            (ids,),
        ).fetchall():
            events[r[0]].append(IncidentEvent(r[1], r[2], r[3]))
        last: dict[str, TrackedPosition] = {}
        for r in conn.execute(
            f"""select distinct on (incident_id) incident_id, {_lat_lon("position")},
                   accuracy_m, source::text, fixed_at, device_id, received_at
                from incident_positions where incident_id = any(%s)
                order by incident_id, received_at desc, id desc""",
            (ids,),
        ).fetchall():
            last[r[0]] = TrackedPosition(Position(r[1], r[2], r[3], r[4], r[5]), r[6], r[7])
        alerts: dict[str, list[ResponderAlert]] = {i: [] for i in ids}
        for r in conn.execute(
            f"""select {RESPONDER_SELECT}, a.distance_m, a.alerted_at, a.accepted,
                   a.answered_at, a.incident_id
                from responder_alerts a join responders r on r.id = a.responder_id
                where a.incident_id = any(%s) order by a.distance_m, r.id""",
            (ids,),
        ).fetchall():
            alerts[r[10]].append(_alert(r))
        return [
            IncidentDetail(i, reports[i.id], events[i.id], last.get(i.id), alerts[i.id])
            for i in incidents
        ]

    def apply(
        self, incident_id: str, action: Action, at: datetime, device_id: str | None
    ) -> Incident | None:
        with self.pool.connection() as conn, conn.transaction():
            row = conn.execute(
                f"select {INCIDENT_SELECT} from incidents where id = %s for update",
                (incident_id,),
            ).fetchone()
            if row is None:
                return None
            incident = _incident(row)
            unit = None
            if isinstance(action, Assign):
                u = conn.execute(
                    f"select {UNIT_SELECT} from units where id = %s for update",
                    (action.unit_id,),
                ).fetchone()
                unit = _unit(u) if u else None
            t = decide(incident, action, unit, at)
            if not t.changed:
                return incident
            new = t.incident
            conn.execute(
                """update incidents set state = %s, confidence = %s, unit_id = %s,
                       updated_at = %s, dismissed_as = %s
                   where id = %s""",
                (
                    new.state,
                    new.confidence,
                    new.unit_id,
                    new.updated_at,
                    new.dismissed_as,
                    new.id,
                ),
            )
            for state in t.events:
                conn.execute(
                    """insert into incident_events (incident_id, state, at, device_id)
                       values (%s, %s, %s, %s)""",
                    (incident_id, state, at, device_id),
                )
            for unit_id, available in ((t.free_unit, True), (t.take_unit, False)):
                if unit_id:
                    conn.execute(
                        "update units set available = %s where id = %s", (available, unit_id)
                    )
            return new

    def add_position(
        self, incident_id: str, device_id: str, position: Position, at: datetime
    ) -> bool:
        p = position
        return bool(
            self._exec(
                f"""insert into incident_positions (incident_id, device_id, position,
                       accuracy_m, source, fixed_at, received_at)
                    select %s, %s, {POINT}, %s, %s, %s, %s
                    where exists (select 1 from incidents
                                  where id = %s and state = any(%s::incident_state[]))
                      and exists (select 1 from reports
                                  where incident_id = %s and device_id = %s)""",
                (
                    incident_id, device_id, p.lon, p.lat, p.accuracy_m, p.source, p.fixed_at,
                    at, incident_id, sorted(OPEN_STATES), incident_id, device_id,
                ),
            )
        )  # fmt: skip

    def upsert_unit(self, unit: Unit) -> None:
        has_position = unit.lat is not None and unit.lon is not None
        position = POINT if has_position else "null"
        coords = (unit.lon, unit.lat) if has_position else ()
        self._exec(
            f"""insert into units (id, name, position, position_at, available)
                values (%s, %s, {position}, %s, %s)
                on conflict (id) do update set name = excluded.name,
                    position = excluded.position, position_at = excluded.position_at,
                    available = excluded.available""",
            (unit.id, unit.name, *coords, unit.position_at, unit.available),
        )

    def list_units(self) -> list[Unit]:
        with self.pool.connection() as conn:
            rows = conn.execute(f"select {UNIT_SELECT} from units order by id").fetchall()
        return [_unit(r) for r in rows]

    # responders
    def upsert_responder(self, responder: Responder) -> bool:
        r = responder
        try:
            self._exec(
                f"""insert into responders (id, name, phone, position, on_duty)
                    values (%s, %s, %s, {POINT}, %s)
                    on conflict (id) do update set name = excluded.name,
                        phone = excluded.phone, position = excluded.position,
                        on_duty = excluded.on_duty""",
                (r.id, r.name, r.phone, r.lon, r.lat, r.on_duty),
            )
        except UniqueViolation:
            return False
        return True

    def claim_responders(
        self, incident_id: str, radius_m: float, limit: int, at: datetime
    ) -> list[ResponderAlert]:
        with self.pool.connection() as conn, conn.transaction():
            # The row lock makes two reports arriving together claim one after the other.
            conn.execute("select 1 from incidents where id = %s for update", (incident_id,))
            rows = conn.execute(
                f"""with near as (
                        select r.id, extensions.st_distance(r.position, i.centroid) as distance_m
                        from responders r join incidents i on i.id = %s
                        where r.on_duty and extensions.st_dwithin(r.position, i.centroid, %s)
                          and not exists (select 1 from responder_alerts a
                                          where a.incident_id = i.id)
                        order by distance_m, r.id limit %s
                    ), claimed as (
                        insert into responder_alerts (incident_id, responder_id, distance_m,
                                                      alerted_at)
                        select %s, id, distance_m, %s from near returning *
                    )
                    select {RESPONDER_SELECT}, c.distance_m, c.alerted_at, c.accepted,
                           c.answered_at
                    from claimed c join responders r on r.id = c.responder_id
                    order by c.distance_m, r.id""",
                (incident_id, radius_m, limit, incident_id, at),
            ).fetchall()
        return [_alert(r) for r in rows]

    def drop_responder_alert(self, incident_id: str, responder_id: str) -> None:
        self._exec(
            "delete from responder_alerts where incident_id = %s and responder_id = %s",
            (incident_id, responder_id),
        )

    def answer_responder_alert(
        self, phone: str, accepted: bool, since: datetime, at: datetime
    ) -> str | None:
        row = self._one(
            """update responder_alerts u set accepted = %s, answered_at = %s
               from (select a.incident_id, a.responder_id
                     from responder_alerts a
                     join responders r on r.id = a.responder_id
                     join incidents i on i.id = a.incident_id
                     where r.phone = %s and a.alerted_at >= %s
                       and i.state = any(%s::incident_state[])
                     order by a.alerted_at desc, a.incident_id desc limit 1) t
               where u.incident_id = t.incident_id and u.responder_id = t.responder_id
               returning u.incident_id""",
            (accepted, at, phone, since, sorted(OPEN_STATES)),
        )
        return row[0] if row else None

    # buyer view
    def devices_of(self, user_id: str) -> list[Device]:
        with self.pool.connection() as conn:
            rows = conn.execute(
                f"select {DEVICE_SELECT} from devices where user_id = %s order by id", (user_id,)
            ).fetchall()
        return [_device(r) for r in rows]

    def incidents_reported_by(
        self, device_ids: Collection[str], start: datetime, end: datetime, limit: int
    ) -> list[IncidentDetail]:
        if not device_ids:
            return []
        with self.pool.connection() as conn:
            rows = conn.execute(
                f"""select {INCIDENT_SELECT} from incidents i
                    where i.opened_at >= %s and i.opened_at < %s
                      and exists (select 1 from reports r
                                  where r.incident_id = i.id and r.device_id = any(%s))
                    order by i.opened_at desc, i.id desc limit %s""",
                (start, end, sorted(device_ids), limit),
            ).fetchall()
            return self._details(conn, [_incident(r) for r in rows])
