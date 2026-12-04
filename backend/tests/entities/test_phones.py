import pytest

from app.entities.models import Tag
from app.entities.phones import find_phones, parse_phone


@pytest.mark.parametrize(
    "written",
    [
        "+229 01 97 00 00 01",
        "+22901 97 00 00 01",
        "00229 0197000001",
        "0197000001",
        "01 97 00 00 01",
        "01.97.00.00.01",
        "01-97-00-00-01",
        "0 1 9 7 0 0 0 0 0 1",
    ],
)
def test_same_benin_number_written_many_ways(written):
    hits = find_phones(f"appelle le {written} stp", "BJ")
    assert [e.value for e, _ in hits] == ["+2290197000001"]


@pytest.mark.parametrize("written", ["97 00 00 01", "+229 97 00 00 01", "97000001"])
def test_legacy_8_digit_benin_numbers_are_migrated(written):
    e164, tags = parse_phone(written, "BJ")
    assert e164 == "+2290197000001"
    assert Tag.LEGACY_FORMAT in tags


def test_foreign_numbers_keep_their_country():
    hits = find_phones("Kenya: +254 712 345 678, CI: +225 07 01 02 03 04", "BJ")
    assert {e.value for e, _ in hits} == {"+254712345678", "+2250701020304"}


def test_mobile_money_context():
    hits = find_phones("Envoie les 25 000 sur mon momo 01 97 00 00 01", "BJ")
    assert Tag.MOBILE_MONEY in hits[0][0].tags
    plain = find_phones("Mon nouveau numéro c'est 01 97 00 00 01, enregistre-le", "BJ")
    assert Tag.MOBILE_MONEY not in plain[0][0].tags


def test_short_numbers_and_dates_are_not_phones():
    assert find_phones("Rendez-vous le 01/12/2026 a 14:30, code 4821", "BJ") == []
