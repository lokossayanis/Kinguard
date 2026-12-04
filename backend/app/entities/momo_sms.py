"""Mobile money confirmation SMS: amount, reference, balance, and spoofing check.

Operators send confirmations from an alphanumeric sender id ("MoMo", "Flooz"...). A
"you received 50 000 FCFA" SMS coming from an ordinary phone number is the opening move
of the fake "I sent it by mistake, send it back" scam.
"""

from __future__ import annotations

import re

from app.entities.amounts import find_amounts
from app.entities.models import MomoSms
from app.entities.phones import is_phone_like
from app.entities.text import fold

_CONFIRMATION = re.compile(
    r"vous avez recu|vous avez ete credite|transfert recu|depot recu|reception de|"
    r"you have received|you received|received from|has been credited|credited with|"
    r"transfert de .* (?:vers|a) votre compte|depot de",
)
_REFERENCE = re.compile(
    r"(?:\br[eé]f(?:[eé]rence)?\b|\bid(?:\s+de)?\s+transaction\b|\btrans(?:action)?\s?id\b|\btxn\s?id\b|"
    r"\btransaction\s+(?:no|number|n°)\b)\s*(?:[:#.]|n°)?\s*(?P<ref>[A-Za-z0-9][A-Za-z0-9.\-]{4,})",
    re.IGNORECASE,
)
_BALANCE = re.compile(
    r"\b(?:nouveau solde|solde|new balance|balance|bal)\s*(?:est de|is)?\s*[:=]?\s*", re.IGNORECASE
)


def reference_spans(text: str) -> list[tuple[int, int]]:
    """Spans of transaction references (masked before phone extraction)."""
    return [(m.start("ref"), m.start("ref") + len(_ref(m))) for m in _REFERENCE.finditer(text)]


def _ref(m: re.Match[str]) -> str:
    return m.group("ref").rstrip(".-")


def sender_kind(sender: str | None) -> str | None:
    if not sender or not sender.strip():
        return None
    return "phone" if is_phone_like(sender) else "sender_id"


def parse_momo_sms(text: str, sender: str | None = None, *, is_sms: bool = True) -> MomoSms | None:
    """Return None when the text does not look like a mobile money message at all."""
    is_confirmation = bool(_CONFIRMATION.search(fold(text)))
    ref_match = _REFERENCE.search(text)
    amounts = find_amounts(text)
    if not is_confirmation and ref_match is None:
        return None

    balance = None
    amount = None
    balance_starts = {m.end() for m in _BALANCE.finditer(text)}
    for _, money, (start, _end) in amounts:
        if start in balance_starts and balance is None:
            balance = money
        elif amount is None:
            amount = money

    kind = sender_kind(sender)
    return MomoSms(
        is_confirmation=is_confirmation,
        amount=amount,
        reference=_ref(ref_match) if ref_match else None,
        balance=balance,
        sender_kind=kind,
        spoofed=is_sms and is_confirmation and kind == "phone",
    )
