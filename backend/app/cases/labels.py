"""What the reader LLM (#10) is allowed to say about one message: enums only.

The trajectory code (#12) consumes these. The LLM labels, the code decides.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import IntEnum, StrEnum


class Stage(IntEnum):
    """Scam trajectory stages, ordered. ``NONE`` is only valid as a message label."""

    NONE = 0
    CONTACT = 1
    TRUST = 2
    ISOLATION = 3
    URGENCY = 4
    PAYMENT = 5

    @property
    def label(self) -> str:
        return self.name.lower()


class Signal(StrEnum):
    UNREALISTIC_OFFER = "unrealistic_offer"  # "earn 15,000 FCFA a day liking videos"
    IMPERSONATION = "impersonation"  # operator, bank, relative, official
    OFF_PLATFORM_MOVE = "off_platform_move"  # "write me on WhatsApp / join the Telegram group"
    SECRECY_REQUEST = "secrecy_request"  # "don't tell anyone"
    URGENCY = "urgency"  # "now", "in 10 minutes", "last chance"
    THREAT = "threat"  # account blocked, police, losing the money
    PAYMENT_REQUEST = "payment_request"  # any request to send money
    UNLOCK_FEE = "unlock_fee"  # "pay a fee to withdraw / unlock your earnings"
    REVERSAL_REQUEST = "reversal_request"  # "I sent it by mistake, send it back"
    CREDENTIAL_REQUEST = "credential_request"  # PIN, OTP, secret code


# Signals that show manipulation; a money request after one of them is an alert.
MANIPULATION_SIGNALS = frozenset(
    {
        Signal.UNREALISTIC_OFFER,
        Signal.IMPERSONATION,
        Signal.OFF_PLATFORM_MOVE,
        Signal.SECRECY_REQUEST,
        Signal.THREAT,
    }
)
MONEY_SIGNALS = frozenset({Signal.PAYMENT_REQUEST, Signal.UNLOCK_FEE, Signal.REVERSAL_REQUEST})


@dataclass(frozen=True, slots=True)
class ItemLabel:
    stage: Stage
    signals: frozenset[Signal]
    confidence: float
    language: str | None = None
    # True when the reader failed (invalid JSON twice, timeout): treat as suspicious.
    degraded: bool = False

    @classmethod
    def fallback(cls) -> ItemLabel:
        return cls(Stage.NONE, frozenset(), 0.0, degraded=True)
