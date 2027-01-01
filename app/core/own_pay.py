"""The person's own monthly take-home pay, read from a question by code.

Only pay after tax is used: there are no tax rules here to work it out from
pay before tax. When it is not clear what an amount is, the person is asked.
"""

import re
from dataclasses import dataclass
from decimal import Decimal

from app.core import vocabulary

NEED_NET = (
    "Tell me your monthly take-home pay, after tax, and the destination. For "
    "example: my take-home is ₹5 lakh a month, what would I save in Germany? "
    "I can't work out tax from a salary before tax."
)
NEED_CURRENCY = "Which currency is that? For example: ₹5 lakh, 5,000 euros or SGD 9,000."

_SIGNS = (
    ("INR", r"₹|\brs\.?|\binr"), ("EUR", r"€"), ("GBP", r"£"),
    ("SGD", r"\bs\$"), ("AUD", r"\ba\$"), ("CAD", r"\bc\$"), ("HKD", r"\bhk\$"),
    ("NZD", r"\bnz\$"), ("JPY", r"¥"),
)
_CODES = r"\b(?:SGD|AUD|CAD|HKD|NZD|TWD|USD|EUR|GBP|CHF|JPY|AED|NOK|DKK|PLN)"
_WORDS = (
    r"rupees?|euros?|(?:singapore|australian|canadian|hong kong|us) dollars?|"
    r"dollars?|pounds?|francs?|yen|dirhams?|zlot(?:y|ys)"
)
_AMOUNT = re.compile(
    rf"(?P<before>(?:{'|'.join(s for _, s in _SIGNS)}|\$|{_CODES})\s*)?"
    r"(?<![\w.])(?P<number>\d[\d,]*(?:\.\d+)?)\s*"
    r"(?P<unit>lpa\b|lakhs?\b|lacs?\b|l\b|crores?\b|cr\b|k\b|thousand\b)?"
    rf"(?P<after>\s*(?:{_WORDS}|{_CODES})\b)?",
    re.IGNORECASE,
)
_NET = re.compile(
    r"\b(?:take[- ]?home|in[- ]?hand|net (?:pay|salary|income)|after[- ]tax|"
    r"net of tax|(?:a |per )?month net|net (?:a|per) month)\b",
    re.IGNORECASE,
)
_PAY = re.compile(
    r"\b(?:salary|offer(?:ed)?|package|earn(?:s|ing)?|paid|pay|income|make|"
    r"get(?:ting)?|ctc)\b",
    re.IGNORECASE,
)
_MINE = re.compile(r"\b(?:i|my|me|i['’]m|we|our)\b", re.IGNORECASE)
_MONTHLY = re.compile(
    r"\b(?:a month|per month|monthly|every month|p\.?m\.?)\b|/\s*month", re.IGNORECASE)
_YEARLY = re.compile(
    r"\b(?:a year|per year|per annum|annual(?:ly)?|yearly|p\.a\.|lpa)\b|/\s*year",
    re.IGNORECASE)
_GROSS = re.compile(r"\b(?:gross|ctc|before tax|pre[- ]tax)\b", re.IGNORECASE)
# "Savings over 2 lakh" and "save 2 lakh" are about the result, not the pay.
_NOT_PAY = re.compile(
    r"\b(?:sav\w*|over|above|more than|at least|exceeds?|exceeding|under|below|"
    r"less than)\W+(?:\w+\W+)?$",
    re.IGNORECASE,
)
_UNITS = {"l": 100_000, "lpa": 100_000, "lakh": 100_000, "lac": 100_000,
          "crore": 10_000_000, "cr": 10_000_000, "k": 1_000, "thousand": 1_000}


@dataclass(frozen=True)
class Pay:
    monthly: Decimal
    currency: str


def _currency(match, text: str) -> str | None:
    said = f"{match['before'] or ''} {match['after'] or ''}".strip()
    for code, sign in _SIGNS:
        if re.search(sign, said, re.IGNORECASE):
            return code
    if code := re.search(_CODES, said, re.IGNORECASE):
        return code[0].upper()
    if said and (code := vocabulary.currency(f"in {said.replace('$', '')}")):
        return code
    unit = (match["unit"] or "").lower().rstrip("s")
    if unit in ("l", "lpa", "lakh", "lac", "crore", "cr"):
        return "INR"
    # A bare "$" could be any of several dollars.
    return vocabulary.currency(text)


def parse(text: str) -> Pay | str | None:
    """The take-home pay given, a question to ask back, or None if not given."""
    net = _NET.search(text) is not None
    if not net and not (_MINE.search(text) and _PAY.search(text)):
        return None
    for match in _AMOUNT.finditer(text):
        unit = (match["unit"] or "").lower().rstrip("s")
        value = Decimal(match["number"].replace(",", "")) * _UNITS.get(unit, 1)
        marked = unit or match["before"] or match["after"]
        if value < 1000 or not (marked or value >= 3000):
            continue
        if 1900 <= value <= 2100 and not marked:
            continue
        if _NOT_PAY.search(text[:match.start()]):
            continue
        yearly = unit == "lpa" or _YEARLY.search(text) is not None
        if _GROSS.search(text) or (not net and (yearly or not _MONTHLY.search(text))):
            return NEED_NET
        currency = _currency(match, text)
        if currency is None:
            return NEED_CURRENCY
        return Pay(value / 12 if yearly else value, currency)
    return None
