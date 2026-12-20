"""Plus Codes: known codes decode to the right place, short codes are recovered."""

from __future__ import annotations

import random

import pytest

from app.sms.pluscode import ALPHABET, BadPlusCode, decode

COTONOU = (6.3654, 2.4183)


def encode(lat: float, lon: float) -> str:
    """Independent 10-digit encoder (float arithmetic, unlike the decoder's helper)."""
    lat, lon = lat + 90, lon + 180
    digits = ""
    for res in (20, 1, 0.05, 0.0025, 0.000125):
        d_lat, d_lon = int(lat // res), int(lon // res)
        digits += ALPHABET[d_lat] + ALPHABET[d_lon]
        lat -= d_lat * res
        lon -= d_lon * res
    return digits[:8] + "+" + digits[8:]


def test_known_codes_decode_to_their_place():
    zurich = decode("8FVC9G8F+6X")
    assert (zurich.lat, zurich.lon) == pytest.approx((47.3655625, 8.5249375))
    google = decode("849vcwc8+r9")  # case and spaces do not matter
    assert (google.lat, google.lon) == pytest.approx((37.4220625, -122.0840625))
    assert google.accuracy_m == 7


def test_grid_digits_refine_the_cell():
    coarse, fine = decode("8FVC9G8F+6X"), decode("8FVC9G8F+6XQ")
    assert fine.lat_size == pytest.approx(coarse.lat_size / 5)
    assert fine.lon_size == pytest.approx(coarse.lon_size / 4)
    assert abs(fine.lat - coarse.lat) < coarse.lat_size / 2


def test_short_code_is_recovered_from_the_reference():
    area = decode("9G8F+6X", 47.4, 8.6)
    assert (area.lat, area.lon) == pytest.approx((47.3655625, 8.5249375))


@pytest.mark.parametrize("seed", range(5))
def test_points_around_cotonou_round_trip(seed):
    rng = random.Random(seed)
    for _ in range(200):
        # Up to 0.45 degree away: inside the 4-digit short code's unambiguous range,
        # and across 1-degree cell borders (6.0 and 7.0 N, 2.0 and 3.0 E).
        lat = COTONOU[0] + rng.uniform(-0.45, 0.45)
        lon = COTONOU[1] + rng.uniform(-0.45, 0.45)
        full = encode(lat, lon)
        area = decode(full)
        assert abs(area.lat - lat) <= area.lat_size / 2 + 1e-9
        assert abs(area.lon - lon) <= area.lon_size / 2 + 1e-9
        short = decode(full[4:], *COTONOU)
        assert (short.lat, short.lon) == pytest.approx((area.lat, area.lon))


def test_recovery_picks_the_neighbour_cell_across_a_border():
    # Reference just below 7 N, point just above: the reference's prefix is the wrong cell.
    point = encode(7.01, 2.4)
    area = decode(point[4:], 6.99, 2.4)
    assert area.lat == pytest.approx(decode(point).lat)


@pytest.mark.parametrize(
    "code",
    [
        "",
        "6FR4",  # no separator
        "6FR49C89+",  # no precision after "+"
        "6FR49C89+4",  # one digit after "+"
        "6FR49C8+94",  # separator at an odd place
        "6FR49C89+4A",  # "A" is not in the alphabet
        "6FR49C89++4C",
        "XFR49C89+4C",  # latitude above 90
        "6FR49C89+4CQQQQQQ",  # too long
        "7F000000+",  # padded
    ],
)
def test_bad_codes_are_refused(code):
    with pytest.raises(BadPlusCode):
        decode(code)


def test_short_code_needs_a_reference():
    with pytest.raises(BadPlusCode):
        decode("9C89+4C")
