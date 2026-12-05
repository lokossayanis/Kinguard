"""Request and response bodies of docs/api/android-api.md. Validation happens here,
before any service code runs."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

E164 = r"^\+[1-9]\d{6,14}$"
MAX_TEXT_CHARS = 4_000

Channel = Literal[
    "whatsapp_notification", "telegram_notification", "messenger_notification", "sms",
    "manual_share",
]  # fmt: skip
MonitoredApp = Literal["whatsapp", "telegram", "messenger", "sms"]


class Body(BaseModel):
    # Unknown fields are ignored so that a newer app keeps working with this server.
    model_config = ConfigDict(extra="ignore", str_strip_whitespace=True)


# pairing ---------------------------------------------------------------------------------
class DeviceInfo(Body):
    model: str = Field(max_length=100)
    os_version: int = Field(ge=1, le=100)
    app_version: str = Field(max_length=32)
    locale: str = Field(default="", max_length=35)


class PairRequest(Body):
    code: str = Field(pattern=r"^\d{6}$")
    device: DeviceInfo


class PairResponse(BaseModel):
    device_id: str
    device_token: str
    account_name: str | None = None


# settings --------------------------------------------------------------------------------
class TrustedPersonIn(Body):
    name: str = Field(min_length=1, max_length=60)
    phone: str = Field(pattern=E164)


class SettingsIn(Body):
    country: str = Field(pattern=r"^[A-Z]{2}$")
    language: Literal["en", "fr"]
    trusted_person: TrustedPersonIn | None = None
    paused: bool = False
    monitored_apps: list[MonitoredApp] = Field(default_factory=list, max_length=4)


class SettingsOut(BaseModel):
    ok: bool = True


# items -----------------------------------------------------------------------------------
class Conversation(Body):
    key: str = Field(pattern=r"^[0-9a-f]{64}$")
    is_group: bool = False
    title: str | None = Field(default=None, max_length=200)


class Sender(Body):
    name: str | None = Field(default=None, max_length=200)
    number: str | None = Field(default=None, max_length=40)


class ItemIn(Body):
    client_item_id: str = Field(min_length=8, max_length=64, pattern=r"^[A-Za-z0-9-]+$")
    channel: Channel
    source_app: str = Field(max_length=120)
    conversation: Conversation | None = None
    sender: Sender = Field(default_factory=Sender)
    # Length is checked by the service: the contract answers 413, not 422, when too long.
    text: str = Field(max_length=MAX_TEXT_CHARS * 4)
    occurred_at: datetime
    captured_at: datetime | None = None
    country: str | None = Field(default=None, pattern=r"^[A-Z]{2}$")
    language: str | None = Field(default=None, max_length=8)


class ItemAccepted(BaseModel):
    item_id: str
    duplicate: bool


# admin -----------------------------------------------------------------------------------
class PairingCodeRequest(Body):
    name: str = Field(min_length=1, max_length=60)
    user_id: str | None = Field(default=None, max_length=40)  # add a device to this account


class PairingCodeOut(BaseModel):
    code: str
    user_id: str
    expires_at: datetime
