"""Money facts as the text a page shows. A range stays a range."""

from decimal import Decimal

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


def span(low: Decimal, high: Decimal) -> str:
    return number(low) if low == high else f"{number(low)} to {number(high)}"


def rows(figures) -> list[dict]:
    result = []
    for figure in figures:
        amount = span(figure.low, figure.high)
        unit = UNITS.get(figure.unit, figure.unit)
        if figure.unit == "percent":
            amount, unit = f"{amount}%", ""
        elif figure.currency:
            amount = f"{figure.currency} {amount}"
        result.append(dict(
            measure=figure.measure.replace("_", " ").capitalize(),
            amount=f"{amount} {unit}".strip(), household=figure.household,
            flag=figure.flag, evidence=figure.evidence,
        ))
    return result
