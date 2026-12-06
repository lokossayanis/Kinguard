"""Read an emergency SMS: ``KG <type> <plus code> [landmark]`` (#76).

Example: ``KG ACCIDENT 6FR49C89+4C carrefour Etoile Rouge``. The Android app writes it
when there is no data; people can also type it by hand, so keywords exist in French and
English, case and accents do not matter, and short Plus Codes are recovered around a
reference point (Cotonou by default).

SMS that do not start with ``KG`` are not ours (the gateway is a personal phone): the
parser returns None and the caller drops them without logging their content.
"""

from __future__ import annotations

import unicodedata
from dataclasses import dataclass

from app.sms import pluscode

PREFIX = "KG"
MAX_LANDMARK = 200

# Report types of POST /reports (docs/api/incidents-api.md) and the words that mean them.
KEYWORDS: dict[str, str] = {
    "CRASH": "road_crash",
    "ACCIDENT": "road_crash",
    "BIRTH": "childbirth",
    "ACCOUCHEMENT": "childbirth",
    "BEBE": "childbirth",
    "INJURY": "injury",
    "BLESSE": "injury",
    "BLESSURE": "injury",
    "FIRE": "fire",
    "FEU": "fire",
    "INCENDIE": "fire",
    "FLOOD": "flood",
    "INONDATION": "flood",
    "OTHER": "other",
    "AUTRE": "other",
    "SOS": "other",
}


class BadSms(ValueError):
    """Starts with KG but cannot be used. ``code`` picks the help SMS sent back."""

    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code  # unknown_type | bad_plus_code | incomplete


@dataclass(frozen=True, slots=True)
class SmsReport:
    type: str
    lat: float
    lon: float
    accuracy_m: int
    landmark: str | None


def _fold(text: str) -> str:
    """Upper case without accents: "blessé" -> "BLESSE"."""
    decomposed = unicodedata.normalize("NFKD", text)
    return "".join(c for c in decomposed if not unicodedata.combining(c)).upper()


def parse(text: str, ref_lat: float, ref_lon: float) -> SmsReport | None:
    """None if the SMS is not for us; raises BadSms if it is ours but unusable."""
    words = text.split()
    if not words or _fold(words[0]) != PREFIX:
        return None
    if len(words) < 3:
        raise BadSms("incomplete")
    kind = KEYWORDS.get(_fold(words[1]))
    if kind is None:
        raise BadSms("unknown_type")
    try:
        area = pluscode.decode(words[2], ref_lat, ref_lon)
    except pluscode.BadPlusCode as exc:
        raise BadSms("bad_plus_code") from exc
    landmark = " ".join(words[3:])[:MAX_LANDMARK] or None
    return SmsReport(kind, area.lat, area.lon, area.accuracy_m, landmark)
