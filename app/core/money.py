"""Money facts as the text a page shows, in rupees or another currency.

A range stays a range. Only code converts; nothing converted is stored.
"""

from decimal import ROUND_HALF_UP, Decimal

BASE = "INR"
UNITS = {
    "per_year": "a year",
    "per_month": "a month",
    "once": "once",
    "percent": "%",
}


def number(value: Decimal) -> str:
    if value == value.to_integral_value():
        return f"{int(value):,}"
    return f"{value:,.2f}".rstrip("0")


def convert(rupees: Decimal, inr_per_unit: Decimal) -> Decimal:
    """Rupees in another currency, to three significant figures."""
    value = rupees / inr_per_unit
    if not value:
        return Decimal(0)
    step = Decimal(1).scaleb(value.adjusted() - 2)
    return value.quantize(step, rounding=ROUND_HALF_UP)


def rate_line(currency: str, inr_per_unit: Decimal, rate_date) -> str:
    rate = f"{inr_per_unit:f}".rstrip("0").rstrip(".")
    return f"1 {currency} = ₹{rate} on {rate_date}"


def _amount(figure, currency: str, inr_per_unit: Decimal | None) -> str:
    converting = (
        inr_per_unit is not None
        and figure.currency == BASE
        and figure.unit != "percent"
    )
    if converting:
        show = lambda value: f"{convert(value, inr_per_unit):,f}"
    else:
        show = number
    low, high = show(figure.low), show(figure.high)
    text = low if low == high else f"{low} to {high}"
    if figure.unit == "percent":
        return f"{text}%"
    if converting:
        text = f"about {currency} {text}"
    elif figure.currency:
        text = f"{figure.currency} {text}"
    return f"{text} {UNITS.get(figure.unit, figure.unit)}"


def rows(figures, currency: str = BASE, inr_per_unit: Decimal | None = None):
    """One dict per figure for the page; rupees unless a rate is given."""
    return [
        dict(
            measure=figure.measure.replace("_", " ").capitalize(),
            amount=_amount(figure, currency, inr_per_unit),
            household=figure.household, flag=figure.flag,
            evidence=figure.evidence,
        )
        for figure in figures
    ]
