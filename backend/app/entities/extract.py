"""Entry point: one item (message text + metadata) in, normalized entities out.

Deterministic code only, never the LLM: cases are linked on these values (#11).
"""

from __future__ import annotations

from urllib.parse import urlsplit

from app.entities.amounts import find_amounts
from app.entities.models import Entity, EntityKind, Extraction, Tag
from app.entities.momo_sms import parse_momo_sms, reference_spans
from app.entities.phones import find_phones, parse_phone
from app.entities.senders import sender_entities
from app.entities.text import clean, mask
from app.entities.urls import find_urls, refang
from app.entities.wallets import find_wallets

DEFAULT_REGION = "BJ"


def _phones_in_messaging_links(urls: list[Entity], default_region: str) -> list[Entity]:
    """wa.me/22901... and api.whatsapp.com/send?phone=... carry a phone number."""
    found = []
    for url in urls:
        if Tag.MESSAGING_INVITE not in url.tags:
            continue
        parts = urlsplit(f"http://{url.value}")
        candidates = [parts.path.strip("/")]
        candidates += [p.split("=", 1)[1] for p in parts.query.split("&") if p.startswith("phone=")]
        for candidate in candidates:
            # wa.me numbers are always international, without "+".
            if candidate.isdigit() and (parsed := parse_phone(f"+{candidate}", default_region)):
                e164, tags = parsed
                found.append(Entity(EntityKind.PHONE, e164, candidate, frozenset(tags)))
    return found


def _merge(entities: list[Entity]) -> list[Entity]:
    """Deduplicate on (kind, value), union the tags, keep the first raw form."""
    merged: dict[tuple[EntityKind, str], Entity] = {}
    for e in entities:
        if (prev := merged.get(e.key)) is None:
            merged[e.key] = e
        else:
            merged[e.key] = Entity(
                e.kind, e.value, prev.raw, prev.tags | e.tags, {**e.details, **prev.details}
            )
    return list(merged.values())


def extract_entities(
    text: str,
    *,
    channel: str | None = None,
    sender_name: str | None = None,
    sender_number: str | None = None,
    default_region: str = DEFAULT_REGION,
) -> Extraction:
    """Extract and normalize every entity of one item.

    ``channel``: ``sms``, ``whatsapp_notification``, ``telegram_notification``, ``whatsapp_bot``.
    ``default_region``: ISO country of the user, for numbers written without ``+``.
    """
    cleaned = clean(text)
    refanged = refang(cleaned)

    url_hits = find_urls(refanged, original=cleaned)
    wallet_hits = find_wallets(refanged)
    amount_hits = find_amounts(refanged)

    momo = parse_momo_sms(refanged, sender_number or sender_name, is_sms=channel == "sms")

    # Phone numbers last, on a text where everything else is blanked out, so wallet
    # digits, amounts or transaction references are never read as phone numbers.
    spans = [s for _, s in url_hits] + [s for _, s in wallet_hits] + [s for *_, s in amount_hits]
    spans += reference_spans(refanged)
    phone_hits = find_phones(
        mask(refanged, spans),
        default_region,
        mobile_money_context=bool(momo and momo.is_confirmation),
    )

    urls = [e for e, _ in url_hits]
    entities = (
        urls
        + [e for e, _ in wallet_hits]
        + [e for e, *_ in amount_hits]
        + [e for e, _ in phone_hits]
        + _phones_in_messaging_links(urls, default_region)
        + sender_entities(channel, sender_name, sender_number, default_region)
    )
    return Extraction(entities=_merge(entities), momo=momo)
