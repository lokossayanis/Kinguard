"""Settings, read once from the environment at startup (#6).

Secrets have no default: the service refuses to start without them. Only non-sensitive
values (limits, mode switches) have defaults.
"""

from __future__ import annotations

import json
from functools import lru_cache
from typing import Annotated, Literal

from pydantic import Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="KINGUARD_", env_file=".env", env_file_encoding="utf-8", extra="ignore"
    )

    env: Literal["dev", "test", "prod"] = "dev"
    # Service secret: signed links derive their key from it. Changing it voids every link.
    secret_key: SecretStr
    # Protects /admin routes (pairing codes for the team's test accounts). Unset = routes off.
    admin_token: SecretStr | None = None

    store: Literal["memory", "postgres"] = "memory"
    database_url: SecretStr | None = None

    # JSON list (["https://a", "https://b"]) or comma-separated (https://a,https://b): some
    # hosts mangle the quotes of a JSON value on the way to the container (Deployxa, #29).
    cors_origins: Annotated[list[str], NoDecode] = Field(default_factory=list)
    pair_failures_per_10_min: int = Field(default=5, ge=1, le=100)
    # Wrong shared links per IP: high enough for a family on one Wi-Fi, low against guessing.
    share_failures_per_10_min: int = Field(default=20, ge=1, le=1000)
    # Reports per sender (phone or browser), and per IP for senders without a paired phone.
    # The IP ceiling is high on purpose: mobile carriers put many phones behind one address,
    # and a crash brings many witnesses.
    reports_per_10_min_reporter: int = Field(default=20, ge=1, le=1000)
    reports_per_10_min_ip: int = Field(default=120, ge=1, le=10_000)
    # New incidents one sender, or one IP without a paired phone, may open (#72). Joining an
    # incident others reported is never refused for this. Nobody witnesses four separate
    # emergencies in ten minutes; a hoaxer paints the map.
    incidents_per_10_min_reporter: int = Field(default=3, ge=1, le=1000)
    incidents_per_10_min_ip: int = Field(default=30, ge=1, le=10_000)
    # Reverse proxies in front of the service that append to X-Forwarded-For. Set it and the
    # client address is read that many entries from the right, the part a client cannot
    # write. Unset: trust what uvicorn found (docs/deployment.md, "Client address").
    proxy_hops: int | None = Field(default=None, ge=1, le=10)
    # Incident fusion (#63, docs/architecture.md). A report joins an open incident within
    # radius + its accuracy (accuracy counted up to max_widen) whose last report is less
    # than window old. Confirmed when the senders' weights reach confirm_weight.
    fusion_radius_m: float = Field(default=150, gt=0, le=5_000)
    fusion_window_minutes: float = Field(default=15, gt=0, le=24 * 60)
    fusion_max_widen_m: float = Field(default=350, ge=0, le=10_000)
    # Weight of a web (PWA) witness; a paired phone weighs its reputation (1 by default).
    fusion_web_weight: float = Field(default=1, ge=0, le=1)
    fusion_confirm_weight: float = Field(default=2, gt=0, le=10)
    # Anonymous web reports from one network count as one witness (#72): a private window is
    # not a second person. Turn off only to play two web witnesses from one connection (demo).
    fusion_one_witness_per_network: bool = True
    # Position updates per phone during an incident (victim being transported).
    positions_per_10_min_device: int = Field(default=60, ge=1, le=1000)
    pairing_code_minutes: int = Field(default=10, ge=1, le=60)
    max_body_bytes: int = Field(default=64_000, ge=1_000, le=1_000_000)
    # Dev only: create a demo account and log a pairing code at startup.
    dev_pairing_code: bool = False
    # Raw reports and exact places are deleted after this many days (#73). It may be shorter,
    # never longer: 30 days is what the privacy page promises.
    retention_days: int = Field(default=30, ge=1, le=30)

    # Public URL of the web (no trailing slash): links sent by SMS point to {url}/i/{token}.
    # Unset = no relative alert is sent (#75).
    public_web_url: str | None = Field(default=None, pattern=r"^https?://[^/\s]+$")

    # Trained responders alerted by SMS when a crash or an injury is confirmed: the nearest
    # ones on duty within the radius. 0 responders = the feature is off.
    responder_radius_m: float = Field(default=1_000, gt=0, le=10_000)
    responder_max: int = Field(default=3, ge=0, le=10)

    @field_validator("cors_origins", mode="before")
    @classmethod
    def _origins(cls, value: object) -> object:
        if not isinstance(value, str):
            return value
        value = value.strip()
        if value.startswith("["):
            return json.loads(value)
        return [o.strip() for o in value.split(",") if o.strip()]

    # SMS (docs/sms-provider.md). "fake" keeps messages in memory (tests, demo replay).
    sms_provider: Literal["fake", "smsgate"] = "fake"
    smsgate_url: str = "https://api.sms-gate.app/3rdparty/v1"
    smsgate_username: str | None = None
    smsgate_password: SecretStr | None = None
    # Signs inbound webhooks: the key shown in the app (Settings → Webhooks → Signing Key).
    smsgate_signing_key: SecretStr | None = None
    # SIM slot of the dedicated SIM: alerts leave from it, SMS received on other slots
    # (the owner's personal line) are dropped. Unset = phone default, nothing dropped.
    smsgate_sim_number: int | None = Field(default=None, ge=1, le=3)
    # Automatic replies (acknowledgement, help) per sender number: each one costs an SMS.
    sms_replies_per_hour: int = Field(default=5, ge=1, le=100)
    # Short Plus Codes typed by hand are recovered around this point (Cotonou).
    sms_ref_lat: float = Field(default=6.3654, ge=-90, le=90)
    sms_ref_lon: float = Field(default=2.4183, ge=-180, le=180)

    @model_validator(mode="after")
    def _check(self) -> Settings:
        if len(self.secret_key.get_secret_value()) < 32:
            raise ValueError("KINGUARD_SECRET_KEY must be at least 32 characters")
        if self.admin_token and len(self.admin_token.get_secret_value()) < 24:
            raise ValueError("KINGUARD_ADMIN_TOKEN must be at least 24 characters")
        if self.store == "postgres" and not self.database_url:
            raise ValueError("KINGUARD_STORE=postgres needs KINGUARD_DATABASE_URL")
        if self.sms_provider == "smsgate" and not (
            self.smsgate_username and self.smsgate_password and self.smsgate_signing_key
        ):
            raise ValueError(
                "KINGUARD_SMS_PROVIDER=smsgate needs KINGUARD_SMSGATE_USERNAME, "
                "KINGUARD_SMSGATE_PASSWORD and KINGUARD_SMSGATE_SIGNING_KEY"
            )
        if self.env == "prod" and self.dev_pairing_code:
            raise ValueError("KINGUARD_DEV_PAIRING_CODE is not allowed in prod")
        return self

    @property
    def is_dev(self) -> bool:
        return self.env == "dev"


@lru_cache
def get_settings() -> Settings:
    return Settings()  # type: ignore[call-arg]  # values come from the environment
