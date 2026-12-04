from decimal import Decimal

from app.entities.momo_sms import parse_momo_sms

CONFIRMATION = (
    "Vous avez reçu 50 000 FCFA du 0197000001. Réf: CI241201.1234.A56789. "
    "Nouveau solde: 52 300 FCFA."
)


def test_parse_confirmation():
    sms = parse_momo_sms(CONFIRMATION, "MobiCash")
    assert sms.is_confirmation
    assert sms.amount.amount == Decimal(50000)
    assert sms.balance.amount == Decimal(52300)
    assert sms.reference == "CI241201.1234.A56789"
    assert sms.sender_kind == "sender_id"
    assert not sms.spoofed


def test_confirmation_from_a_normal_number_is_spoofed():
    assert parse_momo_sms(CONFIRMATION, "+229 01 61 00 00 00").spoofed


def test_confirmation_forwarded_on_whatsapp_is_not_flagged_as_spoofed_sms():
    assert not parse_momo_sms(CONFIRMATION, "+229 01 61 00 00 00", is_sms=False).spoofed


def test_english_confirmation():
    sms = parse_momo_sms(
        "You have received 75,000 XOF from 0197000001. Trans ID: 88123456. New balance: 80,000 XOF",
        "0161000000",
    )
    assert sms.amount.amount == Decimal(75000)
    assert sms.balance.amount == Decimal(80000)
    assert sms.reference == "88123456"
    assert sms.spoofed


def test_ordinary_message_is_not_momo():
    assert parse_momo_sms("Salut, on se voit demain ?", "0161000000") is None
