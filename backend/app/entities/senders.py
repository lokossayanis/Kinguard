"""Sender entities from the item metadata (not from the message text).

- SMS: either an alphanumeric sender id ("MoMo") or a phone number.
- WhatsApp / Telegram notifications: the display name, plus the number when the contact
  is not saved (Android then shows the number as the notification title).
"""

from __future__ import annotations

import re
import unicodedata

from app.entities.models import Entity, EntityKind, Tag
from app.entities.phones import is_phone_like, parse_phone
from app.entities.text import clean

CHANNEL_FAMILIES = {
    "sms": "sms",
    "whatsapp_notification": "whatsapp",
    "whatsapp_bot": "whatsapp",
    "telegram_notification": "telegram",
    "messenger_notification": "messenger",
    "manual_share": "manual",
}


def normalize_name(name: str) -> str:
    """Casefold, drop emoji and symbols, collapse whitespace."""
    kept = "".join(
        c for c in clean(name).casefold() if unicodedata.category(c)[0] in {"L", "N", "Z"}
    )
    return re.sub(r"\s+", " ", kept).strip()


def sender_entities(
    channel: str | None, name: str | None, number: str | None, default_region: str
) -> list[Entity]:
    family = CHANNEL_FAMILIES.get(channel or "", channel or "unknown")
    entities: list[Entity] = []

    # A notification title that is a number is a number, not a name.
    if name and is_phone_like(name) and not number:
        name, number = None, name

    if number:
        parsed = parse_phone(number, default_region)
        if parsed is not None:
            e164, tags = parsed
            entities.append(
                Entity(EntityKind.PHONE, e164, number, frozenset(tags | {Tag.FROM_SENDER}))
            )
            entities.append(Entity(EntityKind.SENDER, f"{family}:{e164}", number))

    if name and (normalized := normalize_name(name)):
        tags = frozenset({Tag.SENDER_ID}) if family == "sms" else frozenset()
        entities.append(Entity(EntityKind.SENDER, f"{family}:name:{normalized}", name, tags))

    return entities
