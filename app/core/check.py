"""Checks on a model's wording before anyone sees it.

They catch numbers, places, currencies and visa or ranking claims that the
facts do not contain. They cannot tell that a number from the facts has been
attached to the wrong thing, which is why the facts table is always shown.
"""

import re
from decimal import Decimal

from app.core import vocabulary

_NUMBER = re.compile(r"\d[\d,]*(?:\.\d+)?")
_LIST_MARKER = re.compile(r"^\s*(?:\d+[.)]|[-*•])\s+", re.MULTILINE)
# Words that say a quantity without digits.
_QUANTITY = re.compile(
    r"\b(two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|twenty|"
    r"thirty|forty|fifty|hundred|thousand|lakhs?|crores?|million|billion|half|"
    r"double|twice|triple)\b|\d\s?[km]\b",
    re.IGNORECASE,
)
# These are only another way of writing a digit: fine if the digit is there.
_SMALL = {word: n for n, word in enumerate(
    "two three four five six seven eight nine ten eleven twelve".split(), 2)}
_CURRENCY = re.compile(
    r"[$€£¥]|\b(USD|EUR|GBP|SGD|CHF|AED|HKD|CAD|NZD|NOK|DKK|PLN|TWD|JPY|AUD|"
    r"dollars?|euros?|pounds?|francs?|dirhams?|yen)\b",
    re.IGNORECASE,
)
_VISA = re.compile(
    r"\b(visas?|work permits?|permanent residen\w+|citizenship|passport|"
    r"sponsor\w*|eligib\w*|qualif(?:y|ies)|allowed to work)\b",
    re.IGNORECASE,
)
_VERDICT = re.compile(
    r"\b(best|easiest|recommend\w*|you should|guaranteed?|definitely)\b",
    re.IGNORECASE,
)


# Nothing a model writes should carry these unless a fact does.
_UNSAFE = re.compile(
    r"https?://|www\.|[\w.+-]+@[\w-]+\.\w+|<[a-z!/]|system prompt|my instructions",
    re.IGNORECASE,
)


def _numbers(text: str) -> set[Decimal]:
    return {Decimal(n.replace(",", "").rstrip(".")) for n in _NUMBER.findall(text)}


def _words(pattern, text: str) -> set[str]:
    return {m.group(0).lower().lstrip("0123456789 ") for m in pattern.finditer(text)}


def problem(wording: str, facts: str, place_names) -> str | None:
    """Why the wording cannot be shown, or None.

    facts is everything the wording may draw on; place_names are all the
    destinations the product knows.
    """
    said = _LIST_MARKER.sub("", wording)
    for what, pattern in (
        ("a quantity in words", _QUANTITY), ("a currency", _CURRENCY),
        ("a visa matter", _VISA), ("a verdict", _VERDICT),
        ("a link, address or instruction", _UNSAFE),
    ):
        extra = _words(pattern, said) - _words(pattern, facts)
        if pattern is _QUANTITY:
            extra = {w for w in extra if _SMALL.get(w) not in _numbers(facts)}
        if extra:
            return f"{what} that is not in the facts: {min(extra)}"
    if extra := _numbers(said) - _numbers(facts):
        return f"a number that is not in the facts: {min(extra)}"
    names = dict(enumerate(place_names))
    named = set(vocabulary.places(said, names, []))
    if extra := named - set(vocabulary.places(facts, names, [])):
        return f"a place that is not in the facts: {names[min(extra)]}"
    return None
