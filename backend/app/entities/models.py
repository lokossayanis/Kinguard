"""Data types shared by the entity extractors."""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal
from enum import StrEnum


class EntityKind(StrEnum):
    URL = "url"
    DOMAIN = "domain"
    PHONE = "phone"
    WALLET = "wallet"
    AMOUNT = "amount"
    SENDER = "sender"


class Tag(StrEnum):
    # phones
    MOBILE_MONEY = "mobile_money"
    LEGACY_FORMAT = "legacy_format"  # old 8-digit Benin number, migrated to 01 + 8 digits
    FROM_SENDER = "from_sender"  # number taken from the item metadata, not the text
    # urls / domains
    OBFUSCATED = "obfuscated"  # hxxp, [.], (dot), spaces around the dot...
    IDN = "idn"  # internationalized host (punycode): possible look-alike
    USERINFO = "userinfo"  # http://bank.com@evil.test/ trick
    IP_HOST = "ip_host"
    SHORTENER = "shortener"
    MESSAGING_INVITE = "messaging_invite"  # wa.me, t.me, chat.whatsapp.com: off-platform move
    # wallets
    BTC = "btc"
    EVM = "evm"
    TRON = "tron"
    BAD_CHECKSUM = "bad_checksum"
    # senders
    SENDER_ID = "sender_id"  # alphanumeric SMS sender id (operators, banks)


@dataclass(frozen=True, slots=True)
class Entity:
    """A normalized entity. Two entities are the same iff ``(kind, value)`` match.

    ``value`` is the canonical form that gets hashed. ``raw`` is what was written in
    the message; it is kept in memory only and must never be stored.
    """

    kind: EntityKind
    value: str
    raw: str
    tags: frozenset[str] = frozenset()
    details: dict[str, str] = field(default_factory=dict, compare=False, hash=False)

    @property
    def key(self) -> tuple[EntityKind, str]:
        return (self.kind, self.value)


@dataclass(frozen=True, slots=True)
class HashedEntity:
    """What gets stored and linked on: the kind, the salted hash and the tags. No value."""

    kind: EntityKind
    hash: str
    tags: frozenset[str] = frozenset()


@dataclass(frozen=True, slots=True)
class Money:
    amount: Decimal
    currency: str  # ISO-like code: XOF, USD, EUR, USDT

    def __str__(self) -> str:
        return f"{format(self.amount.normalize(), 'f')} {self.currency}"


@dataclass(frozen=True, slots=True)
class MomoSms:
    """What we could read from a mobile money confirmation SMS."""

    is_confirmation: bool
    amount: Money | None
    reference: str | None
    balance: Money | None
    sender_kind: str | None  # "phone", "sender_id" or None when unknown
    # A "you received money" SMS sent from an ordinary phone number instead of the
    # operator's sender id: the opening move of the fake "send it back" scam.
    spoofed: bool


@dataclass(frozen=True, slots=True)
class Extraction:
    entities: list[Entity]
    momo: MomoSms | None

    def of_kind(self, kind: EntityKind) -> list[Entity]:
        return [e for e in self.entities if e.kind == kind]
