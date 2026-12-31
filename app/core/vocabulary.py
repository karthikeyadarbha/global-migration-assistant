"""Words a person uses, turned into places, concepts and levels, by code.

Concept words come from the term table. Nothing here asks a model.
"""

import re
from dataclasses import dataclass

# Other names for places, by the name the destination table uses. Short
# capital forms are matched as written, so that "us" is not the United States.
PLACE_ALIASES = {
    "Australia": ("Australian",),
    "Barcelona": ("Spain", "Spanish"),
    "Belgium": ("Belgian",),
    "Canada": ("Canadian",),
    "Denmark": ("Danish",),
    "Dubai": ("UAE", "Emirates"),
    "Finland": ("Finnish",),
    "France": ("French",),
    "Germany": ("German",),
    "Ireland": ("Irish",),
    "Japan": ("Japanese",),
    "Netherlands": ("Holland", "Dutch"),
    "New Zealand": ("Kiwi",),
    "Norway": ("Norwegian",),
    "Poland": ("Polish",),
    "Singapore": ("Singaporean",),
    "Switzerland": ("Swiss",),
    "Taiwan": ("Taiwanese",),
    "United Kingdom": ("UK", "Britain", "British", "England", "Scotland", "Wales"),
    "United States": ("US", "USA", "America", "American", "the States"),
}
# Cities people name, under the destination that holds the facts. The person is
# told that the facts are not specific to the city.
CITIES = {
    "Australia": ("Sydney", "Melbourne", "Brisbane", "Perth"),
    "Belgium": ("Brussels", "Antwerp"),
    "Canada": ("Toronto", "Vancouver", "Montreal", "Ottawa"),
    "Denmark": ("Copenhagen",),
    "Finland": ("Helsinki",),
    "France": ("Paris", "Lyon"),
    "Germany": ("Berlin", "Munich", "Frankfurt", "Hamburg"),
    "Ireland": ("Dublin",),
    "Japan": ("Tokyo", "Osaka"),
    "Netherlands": ("Amsterdam", "Rotterdam", "Eindhoven", "The Hague"),
    "New Zealand": ("Auckland", "Wellington"),
    "Norway": ("Oslo",),
    "Poland": ("Warsaw", "Krakow"),
    "Switzerland": ("Zurich", "Geneva", "Basel"),
    "Taiwan": ("Taipei",),
    "United Kingdom": ("London", "Manchester", "Edinburgh", "Birmingham"),
    "United States": (
        "New York", "San Francisco", "Seattle", "Boston", "Silicon Valley",
        "Bay Area"),
}
_LEVEL = re.compile(
    r"\b(junior|fresher|entry[- ]level|mid[- ]?level|mid[- ]career|graduate|"
    r"intern|trainee|associate|senior|sr\.?|principal|lead|manager|"
    r"architects?|analysts?|engineers?|developers?|programmers?|consultants?|"
    r"testers?)\b"
    r"|\b\d+\+?\s*(?:years?|yrs?)['’]?\s*(?:of\s+)?(?:experience|exp)\b",
    re.IGNORECASE,
)
_PAY = re.compile(
    r"\b(earn\w*|salar\w+|pay\w*|paid|sav(?:e|es|ed|ing|ings)|take[- ]home|"
    r"income|package|ctc|wages?)\b",
    re.IGNORECASE,
)
_HOUSEHOLD = re.compile(
    r"\b(single person|single professional|bachelor|unmarried|no (?:kids|children)|"
    r"(?:two|three|four|2|3|4) (?:kids|children)|dual[- ]income|both (?:of us )?work)\b",
    re.IGNORECASE,
)
_PREDICTION = re.compile(
    r"\b(will|would|can you (?:tell|say)).{0,60}\b(approved|accepted|rejected|"
    r"refused|granted|succeed)\b|\b(my|our) (chances|odds)\b",
    re.IGNORECASE,
)
_RANKING = re.compile(
    r"\b(best|easiest|fastest|quickest|top (?:country|choice)|should (?:i|we) "
    r"(?:move|go|choose|pick))\b",
    re.IGNORECASE,
)
_CURRENT_RATE = re.compile(
    r"\b(today['’]?s|current|latest|live)\b.{0,30}\b(rate|exchange)\b",
    re.IGNORECASE,
)
_HISTORY = re.compile(
    r"\b(trend\w*|history|historical|year[- ](?:on|over|by)[- ]year|yoy|"
    r"over (?:the )?(?:last |past )?(?:few |\d+ )?(?:years|months)|"
    r"(?:going|gone) (?:up|down)|(?:getting|got|gotten) (?:stronger|weaker)|"
    r"rising|risen|falling(?! (?:ill|sick))|fallen(?! (?:ill|sick)))\b",
    re.IGNORECASE,
)
# A currency beside the rupee, asked about as it stands now.
_FOREIGN = re.compile(
    r"\b(euros?|pounds?|sterling|dollars?|francs?|yen|dirhams?|kron[ae]r?|zloty|"
    r"EUR|GBP|USD|SGD|CHF|AED|HKD|CAD|AUD|NZD|NOK|DKK|PLN|TWD|JPY)\b",
    re.IGNORECASE,
)
_AGAINST = re.compile(r"\b(rupees?|INR|exchange)\b|₹", re.IGNORECASE)
_NOW = re.compile(
    r"\b(worth|today['’]?s?|now|currently|at the moment|exchange rate|"
    r"(?<!tax )rate)\b",
    re.IGNORECASE,
)
_SAFETY = re.compile(r"\b(safe\w*|unsafe|crime\w*|anti-?social)\b", re.IGNORECASE)
_CHANGED = re.compile(r"\b(changed?|changes|updated?)\b", re.IGNORECASE)
_AMOUNT = re.compile(
    r"(?:₹|\brs\.?|\binr)?\s*(\d+(?:\.\d+)?)\s*(lakhs?|lacs?|crores?|cr|l)\b"
    r"|(?:₹|\brs\.?|\binr)\s*(\d[\d,]*)",
    re.IGNORECASE,
)
_PR_YEARS = re.compile(
    r"\b(?:permanent residence|permanent residency|PR|settle\w*)\b.{0,30}?"
    r"\bwithin (\d+) years?",
    re.IGNORECASE,
)


# Questions code can answer from stored facts, so a model may not refuse them.
_ANSWERABLE = re.compile(
    r"\b(compare|than|in order of|sort\w* by|exceed\w*|how (?:sure|reliable)|"
    r"verified)\b",
    re.IGNORECASE,
)
_FOLLOW_UP = re.compile(r"^\W*(?:and|what about|how about|or)\b", re.IGNORECASE)


_REFERENCE = re.compile(
    r"\b(there|those|the same|this figure|that figure)\b", re.IGNORECASE)


@dataclass(frozen=True)
class Found:
    concept: str
    word: str
    destination_id: int | None


def _mentions(text: str, word: str) -> bool:
    flags = 0 if word.isupper() and len(word) <= 4 else re.IGNORECASE
    return re.search(rf"(?<!\w){re.escape(word)}(?!\w)", text, flags) is not None


def concepts(text: str, terms) -> list[Found]:
    """terms: (concept, word, destination id) rows from the vocabulary."""
    return [
        Found(concept, word, place)
        for concept, word, place in terms
        if _mentions(text, word)
    ]


def places(text: str, names: dict[int, str], found: list[Found]) -> list[int]:
    """Destination ids named in the text, or implied by a local word."""
    ids = [
        number for number, name in names.items()
        if any(_mentions(text, w) for w in (
            name, *PLACE_ALIASES.get(name, ()), *CITIES.get(name, ())))
    ]
    ids += [f.destination_id for f in found if f.destination_id in names]
    return list(dict.fromkeys(ids))


def cities(text: str) -> list[tuple[str, str]]:
    """(city, destination name) for each known city named in the text."""
    return [(city, name) for name, known in CITIES.items()
            for city in known if _mentions(text, city)]


def level(text: str) -> str | None:
    """A seniority, experience or job title, if one is mentioned."""
    match = _LEVEL.search(text)
    return match.group(0) if match else None


def asks_about_pay(text: str) -> bool:
    return _PAY.search(text) is not None


def other_household(text: str) -> bool:
    return _HOUSEHOLD.search(text) is not None


def asks_prediction(text: str) -> bool:
    return _PREDICTION.search(text) is not None


def asks_ranking(text: str) -> bool:
    return _RANKING.search(text) is not None


def asks_current_rate(text: str) -> bool:
    if _CURRENT_RATE.search(text):
        return True
    return all(p.search(text) for p in (_FOREIGN, _AGAINST, _NOW))


def about_safety(text: str) -> bool:
    """A safety question shows the stored note, even if it asks about a rise."""
    return _SAFETY.search(text) is not None


def asks_history(text: str) -> bool:
    return _HISTORY.search(text) is not None


def asks_what_changed(text: str) -> bool:
    return _CHANGED.search(text) is not None


def answerable(text: str) -> bool:
    return _ANSWERABLE.search(text) is not None


def is_follow_up(text: str) -> bool:
    return _FOLLOW_UP.search(text) is not None


def refers_back(text: str) -> bool:
    """Whether the question leans on a place mentioned earlier."""
    return is_follow_up(text) or _REFERENCE.search(text) is not None


def rupees(text: str) -> int | None:
    """An amount such as "₹2 lakh" or "Rs 150000"."""
    match = _AMOUNT.search(text)
    if not match:
        return None
    if match.group(3):
        return int(match.group(3).replace(",", ""))
    scale = 10_000_000 if match.group(2).lower().startswith("c") else 100_000
    return int(float(match.group(1)) * scale)


def residence_years(text: str) -> int | None:
    match = _PR_YEARS.search(text)
    return int(match.group(1)) if match else None
