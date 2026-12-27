"""Conversion, rounding and the text of a figure."""

from datetime import date
from decimal import Decimal

import pytest

from app.core import money
from app.core.facts import Money

RATES = {"JPY": Decimal("0.57"), "CHF": Decimal("105.91"),
         "EUR": Decimal("98.53")}


def figure(low, high, unit="per_year", currency="INR", measure="gross_pay"):
    return Money(measure, Decimal(low), Decimal(high), unit, currency, None,
                 "household", None)


def amount(row, currency):
    return money.rows([row], currency, RATES.get(currency))[0]["amount"]


# 1
@pytest.mark.parametrize("rupees, currency, expected", [
    ("13400000", "JPY", "23500000"),
    ("13400000", "EUR", "136000"),
    ("100", "CHF", "0.944"),
    ("0", "CHF", "0"),
])
def test_conversion_rounds_to_three_figures(rupees, currency, expected):
    assert money.convert(Decimal(rupees), RATES[currency]) == Decimal(expected)


def test_converted_text():
    row = figure("13400000", "18400000")
    assert amount(row, "INR") == "INR 13,400,000 to 18,400,000 a year"
    assert amount(row, "JPY") == "about JPY 23,500,000 to 32,300,000 a year"
    assert amount(figure("100", "100", "once"), "CHF") == "about CHF 0.944 once"


# 2
@pytest.mark.parametrize("currency", ["INR", *RATES])
def test_tax_rate_is_never_converted(currency):
    row = figure("12", "15", "percent", None, "tax_rate")
    assert amount(row, currency) == "12 to 15%"


def test_rate_line():
    assert money.rate_line("EUR", Decimal("98.530000"), date(2026, 12, 20)) == (
        "1 EUR = ₹98.53 on 2026-12-20")
    assert money.rate_line("JPY", Decimal("100.000000"), date(2026, 1, 2)) == (
        "1 JPY = ₹100 on 2026-01-02")
