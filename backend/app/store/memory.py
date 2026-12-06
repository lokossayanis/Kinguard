"""In-memory store: tests, local dev and the demo fallback. Lost on restart.

One re-entrant lock guards everything, including the case engine's repository, because
the API calls the store from several worker threads.
"""

from __future__ import annotations

import itertools
import threading
from dataclasses import replace
from datetime import datetime

from app.cases.models import Case, IncomingItem, IngestResult
from app.cases.repository import InMemoryCaseRepository
from app.store.base import CaseView, EngineFactory
from app.store.models import Device, ItemRecord, User, UserSettings


class MemoryStore:
    name = "memory"

    def __init__(self) -> None:
        self.cases = InMemoryCaseRepository()
        self._users: dict[str, User] = {}
        self._codes: dict[str, tuple[str, datetime]] = {}
        self._devices: dict[str, Device] = {}
        self._items: dict[tuple[str, str], ItemRecord] = {}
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

    # items
    def claim_item(self, record: ItemRecord) -> tuple[ItemRecord, bool]:
        key = (record.device_id, record.client_item_id)
        with self._lock:
            existing = self._items.get(key)
            if existing is not None:
                return existing, True
            self._items[key] = record
            return record, False

    def save_item(self, record: ItemRecord) -> None:
        with self._lock:
            self._items[(record.device_id, record.client_item_id)] = record

    # case engine
    def ingest(self, item: IncomingItem, make_engine: EngineFactory) -> IngestResult:
        with self._lock:
            return make_engine(self.cases).ingest(item)

    # cases
    def cases_of(self, user_id: str, limit: int, offset: int) -> tuple[list[tuple[Case, int]], int]:
        with self._lock:
            own = [
                c
                for c in self.cases.cases.values()
                if c.user_id == user_id and c.merged_into is None
            ]
            own.sort(key=lambda c: (c.updated_at, c.id), reverse=True)
            page = [(c, len(self.cases.items_of(c.id))) for c in own[offset : offset + limit]]
            return page, len(own)

    def case_view(self, user_id: str, case_id: str) -> CaseView | None:
        with self._lock:
            case = self.cases.cases.get(case_id)
            if case is None or case.user_id != user_id:
                return None
            return case, self.cases.items_of(case_id), self.cases.events_of(case_id)
