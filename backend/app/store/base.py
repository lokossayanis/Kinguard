"""The storage interface, implemented by ``MemoryStore`` and ``PostgresStore``.

Every read that returns user data takes the ``user_id`` of the caller: there is no method
that returns another user's rows. Methods are synchronous; the API calls them from worker
threads (sync handlers, ``asyncio.to_thread``), never on the event loop.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime
from typing import Protocol

from app.cases.engine import CaseEngine
from app.cases.models import Case, CaseLogEntry, IncomingItem, IngestResult, StoredItem
from app.cases.repository import CaseRepository
from app.store.models import Device, ItemRecord, User, UserSettings

EngineFactory = Callable[[CaseRepository], CaseEngine]
CaseView = tuple[Case, list[StoredItem], list[CaseLogEntry]]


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

    # items
    def claim_item(self, record: ItemRecord) -> tuple[ItemRecord, bool]:
        """Insert unless (device, client_item_id) exists. Returns (stored record, duplicate)."""
        ...

    def save_item(self, record: ItemRecord) -> None: ...

    # case engine: one item at a time per user, all-or-nothing
    def ingest(self, item: IncomingItem, make_engine: EngineFactory) -> IngestResult: ...

    # cases, as their owner sees them
    def cases_of(self, user_id: str, limit: int, offset: int) -> tuple[list[tuple[Case, int]], int]:
        """((case, item count) newest first, total). Merged cases are left out."""
        ...

    def case_view(self, user_id: str, case_id: str) -> CaseView | None: ...
