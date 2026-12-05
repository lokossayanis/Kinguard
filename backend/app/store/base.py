"""The storage interface. ``MemoryStore`` implements it; a Postgres store will too.

Every read that returns user data takes the ``user_id`` of the caller: there is no method
that returns another user's rows.
"""

from __future__ import annotations

from datetime import datetime
from typing import Protocol

from app.cases.models import Case
from app.cases.repository import CaseRepository
from app.store.models import Device, ItemRecord, User, UserSettings


class Store(Protocol):
    name: str
    cases: CaseRepository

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

    # cases, as the owner sees them
    def cases_of(self, user_id: str, limit: int, offset: int) -> tuple[list[Case], int]: ...
    def case_of(self, user_id: str, case_id: str) -> Case | None: ...
