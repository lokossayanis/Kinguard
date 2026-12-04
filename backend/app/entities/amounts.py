"""Amounts with a currency: XOF/FCFA, USD, EUR, USDT.

``25 000 FCFA``, ``25.000F``, ``15k fcfa``, ``$50``, ``€ 20``, ``100 USDT``, ``2,5 millions FCFA``.
A bare number without a currency is not an amount (too ambiguous next to phone numbers).
"""

from __future__ import annotations

import re
from decimal import Decimal, InvalidOperation

from app.entities.models import Entity, EntityKind, Money

# Order matters: longer aliases first.
_SUFFIX_CURRENCIES: list[tuple[str, str]] = [
    (r"francs?\s+cfa", "XOF"),
    (r"f\.?\s?cfa", "XOF"),
    (r"cfa", "XOF"),
    (r"xof", "XOF"),
    (r"francs?", "XOF"),
    (r"frs?", "XOF"),
    (r"f", "XOF"),
    (r"usdt(?:[\s-]?(?:trc|erc|bep)-?20)?", "USDT"),
    (r"tether", "USDT"),
    (r"usd", "USD"),
    (r"dollars?", "USD"),
    (r"\$", "USD"),
    (r"eur(?:os?)?", "EUR"),
    (r"€", "EUR"),
]
_PREFIX_CURRENCIES: list[tuple[str, str]] = [
    (r"us\$", "USD"),
    (r"\$", "USD"),
    (r"usd", "USD"),
    (r"€", "EUR"),
    (r"eur", "EUR"),
    (r"usdt", "USDT"),
    (r"xof", "XOF"),
    (r"fcfa", "XOF"),
]

_NUMBER = r"\d{1,3}(?:[ .,']\d{3})+(?:[.,]\d{1,2})?|\d+(?:[.,]\d{1,2})?"
_MULTIPLIER = r"k|m|mille|millions?|milliards?"
_MULTIPLIERS = {
    "k": 1_000,
    "mille": 1_000,
    "m": 1_000_000,
    "million": 1_000_000,
    "millions": 1_000_000,
    "milliard": 1_000_000_000,
    "milliards": 1_000_000_000,
}

_suffix_alt = "|".join(f"(?:{p})" for p, _ in _SUFFIX_CURRENCIES)
_prefix_alt = "|".join(f"(?:{p})" for p, _ in _PREFIX_CURRENCIES)

_SUFFIX_RE = re.compile(
    rf"(?<![\w.,])(?P<num>{_NUMBER})\s?(?P<mult>{_MULTIPLIER})?\s?(?:de\s+)?(?P<cur>{_suffix_alt})(?![\w])",
    re.IGNORECASE,
)
_PREFIX_RE = re.compile(
    rf"(?<![\w])(?P<cur>{_prefix_alt})\s?(?P<num>{_NUMBER})\s?(?P<mult>{_MULTIPLIER})?(?![\w])",
    re.IGNORECASE,
)


def parse_number(text: str) -> Decimal | None:
    """Parse ``25 000``, ``25.000``, ``15,000``, ``1.250.000``, ``2,5``, ``1,234.56``."""
    s = re.sub(r"[ ']", "", text)
    if "." in s and "," in s:
        decimal_sep = "." if s.rfind(".") > s.rfind(",") else ","
        thousands_sep = "," if decimal_sep == "." else "."
        s = s.replace(thousands_sep, "").replace(decimal_sep, ".")
    else:
        for sep in ".,":
            if sep not in s:
                continue
            groups = s.split(sep)
            if len(groups) > 2 or len(groups[-1]) == 3:
                s = s.replace(sep, "")  # thousands separator
            else:
                s = s.replace(sep, ".")  # decimal separator
    try:
        return Decimal(s)
    except InvalidOperation:
        return None


def _currency(alias: str, table: list[tuple[str, str]]) -> str:
    for pattern, code in table:
        if re.fullmatch(pattern, alias, re.IGNORECASE):
            return code
    raise ValueError(alias)


def _money(m: re.Match[str], table: list[tuple[str, str]]) -> Money | None:
    amount = parse_number(m.group("num"))
    if amount is None:
        return None
    if mult := m.group("mult"):
        amount *= _MULTIPLIERS[mult.lower()]
    return Money(amount, _currency(m.group("cur"), table))


def find_amounts(text: str) -> list[tuple[Entity, Money, tuple[int, int]]]:
    found: list[tuple[Entity, Money, tuple[int, int]]] = []
    taken: list[tuple[int, int]] = []
    for regex, table in ((_PREFIX_RE, _PREFIX_CURRENCIES), (_SUFFIX_RE, _SUFFIX_CURRENCIES)):
        for m in regex.finditer(text):
            if any(m.start() < end and start < m.end() for start, end in taken):
                continue
            money = _money(m, table)
            if money is None:
                continue
            raw = m.group(0).strip()
            entity = Entity(
                EntityKind.AMOUNT,
                str(money),
                raw,
                frozenset(),
                {"amount": format(money.amount.normalize(), "f"), "currency": money.currency},
            )
            found.append((entity, money, m.span()))
            taken.append(m.span())
    found.sort(key=lambda item: item[2][0])
    return found
