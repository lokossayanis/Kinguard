"""Phone numbers in E.164, with a ``mobile_money`` tag when the context says so."""

from __future__ import annotations

import re

import phonenumbers
from phonenumbers import PhoneNumberFormat, PhoneNumberMatcher

from app.entities.models import Entity, EntityKind, Tag
from app.entities.text import fold

# Digits with optional separators, e.g. "01 97 00 00 01", "+229-01.97.00.00.01",
# "0 1 9 7 0 0 0 0 0 1" (spaces between every digit to dodge filters).
_CANDIDATE = re.compile(r"(?<![\w+])(?:\+|00)?\d(?:[ .\-]?\d){7,14}(?![\w])")

# Keywords that turn a number into a mobile money account (accents and case folded).
MOBILE_MONEY_KEYWORDS = (
    "momo",
    "mobile money",
    "flooz",
    "moov money",
    "orange money",
    "wave",
    "m-pesa",
    "mpesa",
    "airtel money",
    "celtiis cash",
    "mtn money",
    "transfert",
    "envoie",
    "envoyer",
    "renvoie",
    "renvoyer",
    "depot",
    "retrait",
    "paiement",
    "payer",
    "send",
    "sent",
    "deposit",
    "pay ",
    "send back",
    "rembourse",
    "money",
)
_CONTEXT_WINDOW = 60


def _e164(number: phonenumbers.PhoneNumber) -> str:
    return phonenumbers.format_number(number, PhoneNumberFormat.E164)


def parse_phone(raw: str, default_region: str) -> tuple[str, set[str]] | None:
    """E.164 + tags for one candidate string, or None if it is not a valid number."""
    digits = re.sub(r"[^\d+]", "", raw)
    try:
        number = phonenumbers.parse(digits, default_region)
    except phonenumbers.NumberParseException:
        return None
    if phonenumbers.is_valid_number(number):
        return _e164(number), set()
    # Benin moved to 10 digits on 30 Nov 2024 by prefixing "01"; old numbers still circulate.
    national = str(number.national_number)
    if number.country_code == 229 and len(national) == 8:
        migrated = phonenumbers.parse(f"+22901{national}")
        if phonenumbers.is_valid_number(migrated):
            return _e164(migrated), {Tag.LEGACY_FORMAT}
    return None


def is_phone_like(value: str) -> bool:
    return bool(re.fullmatch(r"\+?[\d\s.\-()]{8,20}", value.strip()))


def _has_mobile_money_context(text: str, span: tuple[int, int]) -> bool:
    window = fold(text[max(0, span[0] - _CONTEXT_WINDOW) : span[1] + _CONTEXT_WINDOW])
    return any(keyword in window for keyword in MOBILE_MONEY_KEYWORDS)


def find_phones(
    text: str, default_region: str, *, mobile_money_context: bool = False
) -> list[tuple[Entity, tuple[int, int]]]:
    """Find phone numbers in ``text`` (URLs, wallets and amounts should be masked first).

    ``mobile_money_context`` tags every number (e.g. the whole message is a mobile money SMS).
    """
    hits: dict[str, tuple[str, set[str], tuple[int, int]]] = {}

    for match in PhoneNumberMatcher(text, default_region):
        e164 = _e164(match.number)
        hits.setdefault(e164, (match.raw_string, set(), (match.start, match.end)))

    for m in _CANDIDATE.finditer(text):
        parsed = parse_phone(m.group(0), default_region)
        if parsed is not None:
            e164, tags = parsed
            hits.setdefault(e164, (m.group(0), tags, m.span()))

    found = []
    for e164, (raw, tags, span) in hits.items():
        if mobile_money_context or _has_mobile_money_context(text, span):
            tags = tags | {Tag.MOBILE_MONEY}
        found.append((Entity(EntityKind.PHONE, e164, raw, frozenset(tags)), span))
    found.sort(key=lambda item: item[1][0])
    return found
