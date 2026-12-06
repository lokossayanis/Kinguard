"""Device settings and revocation (#36)."""

from __future__ import annotations

from datetime import UTC, datetime

from app.core.errors import InvalidPayload
from app.entities.phones import parse_phone
from app.ingest.schemas import SettingsIn
from app.state import AppState
from app.store import Device, TrustedPerson, UserSettings


def save_settings(state: AppState, device: Device, body: SettingsIn) -> None:
    trusted = None
    if body.trusted_person is not None:
        # The phone normalizes the number; the server checks it is a real one.
        parsed = parse_phone(body.trusted_person.phone, body.country)
        if parsed is None:
            raise InvalidPayload("Invalid fields: trusted_person.phone")
        trusted = TrustedPerson(name=body.trusted_person.name, phone=parsed[0])
    settings = UserSettings(
        country=body.country,
        language=body.language,
        trusted_person=trusted,
        paused=body.paused,
        monitored_apps=tuple(dict.fromkeys(body.monitored_apps)),
    )
    state.store.save_settings(device.user_id, settings)


def revoke(state: AppState, device: Device) -> None:
    state.store.revoke_device(device.id, datetime.now(UTC))
