"""Postgres store (Supabase): accounts, pairing codes, devices, reports and incidents.

The backend connects with a role that bypasses RLS, so every query here filters by the
owner itself.
"""

from __future__ import annotations

import secrets
from collections.abc import Sequence
from datetime import datetime
from typing import Any

from psycopg_pool import ConnectionPool

from app.store.models import (
    Device,
    Incident,
    Position,
    Report,
    ReportOutcome,
    TrustedPerson,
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
POINT = "extensions.st_setsrid(extensions.st_makepoint(%s, %s), 4326)::extensions.geography"


def _lat_lon(column: str) -> str:
    return (
        f"extensions.st_y({column}::extensions.geometry), "
        f"extensions.st_x({column}::extensions.geometry)"
    )


INCIDENT_SELECT = (
    f"id, type::text, state::text, {_lat_lon('centroid')}, radius_m, confidence, "
    "opened_at, updated_at"
)
REPORT_SELECT = (
    "id, reporter_key, client_report_id::text, type::text, role::text, "
    f"{_lat_lon('position')}, accuracy_m, source::text, fixed_at, received_at, device_id, "
    "landmark, saved_place, incident_id"
)


def _user(r: Sequence[Any]) -> User:
    trusted = TrustedPerson(r[5], r[6]) if r[5] else None
    settings = UserSettings(r[3], r[4], trusted)
    return User(id=r[0], name=r[1], created_at=r[2], settings=settings)


def _device(r: Sequence[Any]) -> Device:
    return Device(r[0], r[1], r[2].strip(), r[3], r[4], r[5], r[6], r[7], r[8], r[9], r[10])


def _incident(r: Sequence[Any]) -> Incident:
    return Incident(r[0], r[1], r[2], r[3], r[4], r[5], r[6], r[7], r[8])


def _report(r: Sequence[Any]) -> Report:
    position = Position(lat=r[5], lon=r[6], accuracy_m=r[7], source=r[8], fixed_at=r[9])
    return Report(
        id=r[0], reporter_key=r[1], client_report_id=r[2], type=r[3], role=r[4],
        position=position, received_at=r[10], device_id=r[11], landmark=r[12],
        saved_place=r[13], incident_id=r[14],
    )  # fmt: skip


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

    def revoke_device(self, device_id: str, at: datetime) -> None:
        self._exec(
            "update devices set revoked_at = %s where id = %s and revoked_at is null",
            (at, device_id),
        )

    # reports and incidents
    def record_report(self, report: Report, new_incident: Incident) -> ReportOutcome:
        try:
            with self.pool.connection() as conn, conn.transaction():
                known = self._known_report(conn, report)
                if known is not None:
                    return self._outcome(conn, known, created=False)
                self._insert_incident(conn, new_incident)
                row = conn.execute(
                    f"""insert into reports (id, incident_id, device_id, reporter_key,
                           client_report_id, type, role, position, accuracy_m, source,
                           fixed_at, received_at, landmark, saved_place)
                        values (%s, %s, %s, %s, %s, %s, %s, {POINT}, %s, %s, %s, %s, %s, %s)
                        on conflict (reporter_key, client_report_id) do nothing
                        returning id""",
                    (
                        report.id, new_incident.id, report.device_id, report.reporter_key,
                        report.client_report_id, report.type, report.role,
                        report.position.lon, report.position.lat, report.position.accuracy_m,
                        report.position.source, report.position.fixed_at, report.received_at,
                        report.landmark, report.saved_place,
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
        conn.execute(
            "insert into incident_events (incident_id, state, at) values (%s, %s, %s)",
            (incident.id, incident.state, incident.opened_at),
        )

    @staticmethod
    def _outcome(conn, report_id: str, *, created: bool) -> ReportOutcome:
        row = conn.execute(
            f"""select {INCIDENT_SELECT},
                   (select count(distinct reporter_key) from reports r
                     where r.incident_id = i.id)
                from incidents i
                where i.id = (select r.incident_id from reports r where r.id = %s)""",
            (report_id,),
        ).fetchone()
        assert row is not None
        return ReportOutcome(report_id, _incident(row[:9]), row[9], created)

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
