"""In-memory store: tests, local dev and the demo fallback. Lost on restart.

One re-entrant lock guards everything, because the API calls the store from several
worker threads.
"""

from __future__ import annotations

import itertools
import threading
from dataclasses import replace
from datetime import datetime

from app.store.models import Device, User, UserSettings


class MemoryStore:
    name = "memory"

    def __init__(self) -> None:
        self._users: dict[str, User] = {}
        self._codes: dict[str, tuple[str, datetime]] = {}
        self._devices: dict[str, Device] = {}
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

    def revoke_device(self, device_id: str, at: datetime) -> None:
        with self._lock:
            device = self._devices.get(device_id)
            if device and device.active:
                self._devices[device_id] = replace(device, revoked_at=at)
