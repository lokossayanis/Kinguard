from decimal import Decimal

import pytest

from app.entities.amounts import find_amounts, parse_number


@pytest.mark.parametrize(
    ("text", "amount", "currency"),
    [
        ("25 000 FCFA", "25000", "XOF"),
        ("25.000 F CFA", "25000", "XOF"),
        ("25000F", "25000", "XOF"),
        ("25 000 francs", "25000", "XOF"),
        ("1.250.000 XOF", "1250000", "XOF"),
        ("15k fcfa", "15000", "XOF"),
        ("2,5 millions de FCFA", "2500000", "XOF"),
        ("$50", "50", "USD"),
        ("50 dollars", "50", "USD"),
        ("€ 20", "20", "EUR"),
        ("19,99 €", "19.99", "EUR"),
        ("100 USDT", "100", "USDT"),
        ("100 usdt-trc20", "100", "USDT"),
        ("1,234.56 USD", "1234.56", "USD"),
    ],
)
def test_amounts(text, amount, currency):
    hits = find_amounts(f"il faut {text} maintenant")
    assert len(hits) == 1
    _, money, _ = hits[0]
    assert money.amount == Decimal(amount)
    assert money.currency == currency


def test_numbers_without_currency_are_ignored():
    assert find_amounts("appelle 0197000001 avant 14 heures, code 4821") == []


def test_word_starting_with_f_is_not_a_currency():
    assert find_amounts("j'ai 3 filles") == []


@pytest.mark.parametrize(
    ("text", "expected"),
    [("25 000", "25000"), ("15,000", "15000"), ("2,5", "2.5"), ("2.50", "2.50")],
)
def test_parse_number(text, expected):
    assert parse_number(text) == Decimal(expected)
