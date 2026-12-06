"""Decode Open Location Codes (Plus Codes) sent by SMS (#76).

The phone computes the code offline and texts it; the backend turns it back into a
position. Full codes (``7F2X6FR5+4C``) decode on their own. Short codes (``6FR5+4C``)
drop the first digits and are recovered from a reference point, the nearest match wins:
with 4 digits dropped the code is only unambiguous within ~55 km of the reference, so the
Android app sends full codes and short ones are a fallback for people typing by hand.

Written from the public specification (github.com/google/open-location-code), decoding
only: no padded codes (``7F000000+``), which carry too little precision to dispatch to.
"""

from __future__ import annotations

from dataclasses import dataclass

ALPHABET = "23456789CFGHJMPQRVWX"
_INDEX = {c: i for i, c in enumerate(ALPHABET)}
SEPARATOR = "+"
SEPARATOR_AT = 8  # a full code always has 8 digits before "+"
_PAIR_DIGITS = 10
_PAIR_RES = (20.0, 1.0, 0.05, 0.0025, 0.000125)  # degrees per pair position
_GRID_ROWS, _GRID_COLS = 5, 4
_MAX_DIGITS = 15
_METERS_PER_DEGREE = 111_320


class BadPlusCode(ValueError):
    """Not a code this module accepts."""


@dataclass(frozen=True, slots=True)
class Area:
    lat: float  # centre of the decoded cell
    lon: float
    lat_size: float  # cell height and width, in degrees
    lon_size: float

    @property
    def accuracy_m(self) -> int:
        """Half the larger side of the cell: the worst error from its centre."""
        return max(1, round(max(self.lat_size, self.lon_size) * _METERS_PER_DEGREE / 2))


def decode(code: str, ref_lat: float | None = None, ref_lon: float | None = None) -> Area:
    """Full code, or short code with a reference point. Raises BadPlusCode."""
    code = code.strip().upper()
    sep = code.find(SEPARATOR)
    if sep == SEPARATOR_AT:
        return _decode_full(code)
    if sep in (2, 4, 6):
        if ref_lat is None or ref_lon is None:
            raise BadPlusCode("short code without a reference point")
        return _recover(code, ref_lat, ref_lon)
    raise BadPlusCode("misplaced separator")


def _digits(code: str) -> str:
    head, sep, tail = code.partition(SEPARATOR)
    if not sep or SEPARATOR in tail or not head:
        raise BadPlusCode("bad separator")
    digits = head + tail
    if len(digits) > _MAX_DIGITS or any(c not in _INDEX for c in digits):
        raise BadPlusCode("bad character")
    if len(tail) < 2:
        raise BadPlusCode("too little precision")
    return digits


def _decode_full(code: str) -> Area:
    digits = _digits(code)
    if _INDEX[digits[0]] >= 9 or _INDEX[digits[1]] >= 18:
        raise BadPlusCode("outside the globe")
    lat, lon = -90.0, -180.0
    lat_size = lon_size = 0.0
    for i in range(0, min(len(digits), _PAIR_DIGITS), 2):
        lat_size = lon_size = _PAIR_RES[i // 2]
        lat += _INDEX[digits[i]] * lat_size
        lon += _INDEX[digits[i + 1]] * lon_size
    for c in digits[_PAIR_DIGITS:]:
        lat_size /= _GRID_ROWS
        lon_size /= _GRID_COLS
        row, col = divmod(_INDEX[c], _GRID_COLS)
        lat += row * lat_size
        lon += col * lon_size
    return Area(min(lat + lat_size / 2, 90.0), lon + lon_size / 2, lat_size, lon_size)


def _prefix(lat: float, lon: float, length: int) -> str:
    """First ``length`` digits (even, <= 8) of the full code of a point."""
    lat = min(max(lat, -90.0), 90.0)
    lon = (lon + 180.0) % 360.0 - 180.0
    # Integer arithmetic in units of the 5th pair (1/8000 degree) avoids float drift.
    unit = 8000
    lat_units = min(int((lat + 90.0) * unit), 180 * unit - 1)
    lon_units = int((lon + 180.0) * unit)
    out = []
    for i in range(length // 2):
        res = int(_PAIR_RES[i] * unit)
        out.append(ALPHABET[(lat_units // res) % 20])
        out.append(ALPHABET[(lon_units // res) % 20])
    return "".join(out)


def _recover(short: str, ref_lat: float, ref_lon: float) -> Area:
    missing = SEPARATOR_AT - short.find(SEPARATOR)
    area = _decode_full(_prefix(ref_lat, ref_lon, missing) + short)
    # The prefix cell may be the wrong neighbour: shift by one cell towards the reference.
    resolution = 20.0 ** (2 - missing // 2)
    half = resolution / 2
    lat, lon = area.lat, area.lon
    if ref_lat + half < lat and lat - resolution >= -90:
        lat -= resolution
    elif ref_lat - half > lat and lat + resolution <= 90:
        lat += resolution
    if ref_lon + half < lon:
        lon -= resolution
    elif ref_lon - half > lon:
        lon += resolution
    return Area(lat, lon, area.lat_size, area.lon_size)
