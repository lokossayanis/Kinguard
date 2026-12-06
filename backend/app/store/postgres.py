"""Postgres store (Supabase) for accounts, pairing codes and devices.

The backend connects with a role that bypasses RLS, so every query here filters by the
owner itself.
"""

from __future__ import annotations

import secrets
from collections.abc import Sequence
from datetime import datetime
from typing import Any

from psycopg_pool import ConnectionPool

from app.store.models import Device, TrustedPerson, User, UserSettings

USER_COLUMNS = "id, name, created_at, country, language::text, trusted_name, trusted_phone"
DEVICE_COLUMNS = (
    "id, user_id, token_hash, model, os_version, app_version, locale, created_at, revoked_at"
)


def _user(r: Sequence[Any]) -> User:
    trusted = TrustedPerson(r[5], r[6]) if r[5] else None
    settings = UserSettings(r[3], r[4], trusted)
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
            f"select {DEVICE_COLUMNS} from devices where token_hash = %s and revoked_at is null",
            (token_hash,),
        )
        return _device(row) if row else None

    def revoke_device(self, device_id: str, at: datetime) -> None:
        self._exec(
            "update devices set revoked_at = %s where id = %s and revoked_at is null",
            (at, device_id),
        )
