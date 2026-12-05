"""Postgres store (Supabase) for accounts, devices, items and case views (#5, #36).

The backend connects with a role that bypasses RLS, so every query here filters by the
owner itself. One transaction per ingested item, with a per-user advisory lock so that
two instances never run the case engine on the same user at the same time.
"""

from __future__ import annotations

import secrets
from collections.abc import Sequence
from datetime import datetime
from typing import Any

from psycopg_pool import ConnectionPool

from app.cases.models import Case, IncomingItem, IngestResult
from app.store.base import CaseView, EngineFactory
from app.store.models import Device, ItemRecord, TrustedPerson, User, UserSettings
from app.store.pg_cases import CASE_COLUMNS, PgCaseRepository, case_from_row

USER_COLUMNS = (
    "id, name, created_at, country, language::text, trusted_name, trusted_phone, paused, "
    "monitored_apps::text[]"
)
DEVICE_COLUMNS = (
    "id, user_id, token_hash, model, os_version, app_version, locale, created_at, revoked_at"
)


def _user(r: Sequence[Any]) -> User:
    trusted = TrustedPerson(r[5], r[6]) if r[5] else None
    settings = UserSettings(r[3], r[4], trusted, r[7], tuple(r[8]))
    return User(id=r[0], name=r[1], created_at=r[2], settings=settings)


def _device(r: Sequence[Any]) -> Device:
    return Device(r[0], r[1], r[2].strip(), r[3], r[4], r[5], r[6], r[7], r[8])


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
                   trusted_phone = %s, paused = %s, monitored_apps = %s::monitored_app[]
               where id = %s""",
            (
                settings.country, settings.language, t.name if t else None,
                t.phone if t else None, settings.paused, list(settings.monitored_apps), user_id,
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
            f"select {DEVICE_COLUMNS} from devices where token_hash = %s and revoked_at is null",
            (token_hash,),
        )
        return _device(row) if row else None

    def revoke_device(self, device_id: str, at: datetime) -> None:
        self._exec(
            "update devices set revoked_at = %s where id = %s and revoked_at is null",
            (at, device_id),
        )

    # items
    def claim_item(self, record: ItemRecord) -> tuple[ItemRecord, bool]:
        r = record
        inserted = self._one(
            """insert into items (id, user_id, device_id, client_item_id, channel, occurred_at,
                   received_at, status)
               values (%s, %s, %s, %s, %s::channel, %s, %s, 'pending')
               on conflict (device_id, client_item_id) do nothing returning id""",
            (r.id, r.user_id, r.device_id, r.client_item_id, r.channel, r.occurred_at,
             r.received_at),
        )  # fmt: skip
        if inserted:
            return record, False
        row = self._one(
            """select id, status::text, case_id from items
               where device_id = %s and client_item_id = %s""",
            (r.device_id, r.client_item_id),
        )
        assert row is not None
        existing = ItemRecord(
            id=row[0], device_id=r.device_id, user_id=r.user_id,
            client_item_id=r.client_item_id, channel=r.channel, occurred_at=r.occurred_at,
            received_at=r.received_at, status=row[1], case_id=row[2],
        )  # fmt: skip
        return existing, True

    def save_item(self, record: ItemRecord) -> None:
        # Status and case only: the case engine owns the analysis columns.
        self._exec(
            "update items set status = %s::item_status, case_id = %s where id = %s",
            (record.status, record.case_id, record.id),
        )

    # case engine
    def ingest(self, item: IncomingItem, make_engine: EngineFactory) -> IngestResult:
        with self.pool.connection() as conn, conn.transaction():
            conn.execute("select pg_advisory_xact_lock(hashtext(%s))", (item.user_id,))
            return make_engine(PgCaseRepository(conn)).ingest(item)

    # cases
    def cases_of(self, user_id: str, limit: int, offset: int) -> tuple[list[tuple[Case, int]], int]:
        with self.pool.connection() as conn:
            rows = conn.execute(
                f"""select {CASE_COLUMNS},
                       (select count(*) from items i where i.case_id = cases.id
                          and i.status = 'processed')
                    from cases where user_id = %s and merged_into is null
                    order by updated_at desc, id desc limit %s offset %s""",
                (user_id, limit, offset),
            ).fetchall()
            total = conn.execute(
                "select count(*) from cases where user_id = %s and merged_into is null",
                (user_id,),
            ).fetchone()
        return [(case_from_row(r), r[15]) for r in rows], total[0] if total else 0

    def case_view(self, user_id: str, case_id: str) -> CaseView | None:
        with self.pool.connection() as conn:
            row = conn.execute(
                f"select {CASE_COLUMNS} from cases where id = %s and user_id = %s",
                (case_id, user_id),
            ).fetchone()
            if row is None:
                return None
            repo = PgCaseRepository(conn)
            return case_from_row(row), repo.items_of(case_id), repo.events_of(case_id)
