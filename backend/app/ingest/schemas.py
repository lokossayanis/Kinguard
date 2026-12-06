"""Request and response bodies (pairing, settings, admin). Validation happens here,
before any service code runs. Report bodies come with #62 (docs/api/incidents-api.md)."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

E164 = r"^\+[1-9]\d{6,14}$"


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
    # The relative who receives the alert link when this person is the victim.
    trusted_person: TrustedPersonIn | None = None


class SettingsOut(BaseModel):
    ok: bool = True


# admin -----------------------------------------------------------------------------------
class PairingCodeRequest(Body):
    name: str = Field(min_length=1, max_length=60)
    user_id: str | None = Field(default=None, max_length=40)  # add a device to this account


class PairingCodeOut(BaseModel):
    code: str
    user_id: str
    expires_at: datetime
