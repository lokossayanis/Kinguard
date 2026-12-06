"""Rows of the store. They mirror the tables in ``backend/migrations`` (#5).

No raw message content anywhere: an item keeps ids, its channel, timestamps and the case
it went to. The text, sender and group title are dropped after analysis.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime


@dataclass(frozen=True, slots=True)
class TrustedPerson:
    name: str
    phone: str  # E.164


@dataclass(frozen=True, slots=True)
class UserSettings:
    country: str = "BJ"
    language: str = "fr"
    trusted_person: TrustedPerson | None = None
    paused: bool = False
    monitored_apps: tuple[str, ...] = ("whatsapp", "telegram", "messenger", "sms")


@dataclass(slots=True)
class User:
    id: str
    name: str
    created_at: datetime
    settings: UserSettings = field(default_factory=UserSettings)


@dataclass(frozen=True, slots=True)
class Device:
    id: str
    user_id: str
    token_hash: str
    model: str
    os_version: int
    app_version: str
    locale: str
    created_at: datetime
    revoked_at: datetime | None = None

    @property
    def active(self) -> bool:
        return self.revoked_at is None


@dataclass(slots=True)
class ItemRecord:
    id: str
    device_id: str
    user_id: str
    client_item_id: str
    channel: str
    occurred_at: datetime
    received_at: datetime
    status: str = "pending"  # pending → processed | skipped | failed
    case_id: str | None = None
