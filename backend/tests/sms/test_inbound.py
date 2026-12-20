"""Emergency SMS: KG messages become reports, other SMS are ignored."""

from __future__ import annotations

import pytest

from app.sms.inbound import MAX_LANDMARK, BadSms, parse

REF = (6.3654, 2.4183)  # Cotonou
FULL = "6FR49C89+4C"


def test_a_full_message_becomes_a_report():
    report = parse(f"KG ACCIDENT {FULL} carrefour  Etoile Rouge", *REF)
    assert report is not None
    assert report.type == "road_crash"
    assert report.lat == pytest.approx(6.365, abs=0.001)
    assert report.lon == pytest.approx(2.418, abs=0.001)
    assert report.accuracy_m == 7
    assert report.landmark == "carrefour Etoile Rouge"


@pytest.mark.parametrize(
    ("word", "kind"),
    [("crash", "road_crash"), ("Blessé", "injury"), ("FEU", "fire"), ("accouchement", "childbirth"),
     ("inondation", "flood"), ("sos", "other")],
)  # fmt: skip
def test_keywords_ignore_case_and_accents(word, kind):
    report = parse(f"kg {word} {FULL.lower()}", *REF)
    assert report is not None and report.type == kind
    assert report.landmark is None


def test_a_short_code_is_placed_around_the_reference():
    full, short = parse(f"KG FIRE {FULL}", *REF), parse(f"KG FIRE {FULL[4:]}", *REF)
    assert full is not None and short is not None
    assert (short.lat, short.lon) == pytest.approx((full.lat, full.lon))


@pytest.mark.parametrize(
    "text", ["", "Salut, on se voit ce soir ?", "Votre code MoMo est 1234", "KGB 6FR49C89+4C"]
)
def test_other_sms_are_not_ours(text):
    assert parse(text, *REF) is None


@pytest.mark.parametrize(
    ("text", "code"),
    [
        ("KG", "incomplete"),
        ("KG CRASH", "incomplete"),
        (f"KG VOLCAN {FULL}", "unknown_type"),
        ("KG CRASH Cotonou", "bad_plus_code"),
        ("KG CRASH 6FR49C89+", "bad_plus_code"),
    ],
)
def test_unusable_kg_messages_say_why(text, code):
    with pytest.raises(BadSms) as err:
        parse(text, *REF)
    assert err.value.code == code


def test_the_landmark_is_capped():
    report = parse(f"KG CRASH {FULL} " + "x" * 500, *REF)
    assert report is not None and report.landmark is not None
    assert len(report.landmark) == MAX_LANDMARK
