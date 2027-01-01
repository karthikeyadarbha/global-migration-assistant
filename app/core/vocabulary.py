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
# The figures are for one earner, two adults and one child. These say otherwise.
_NUMBER = r"(?:one|two|three|four|five|six|seven|eight|\d{1,2})"
_NOT_THREE = r"(?:one|two|four|five|six|seven|eight|(?!3\b)\d{1,2})"
_HOUSEHOLD = re.compile(
    rf"\b(?:(?:family|household) of {_NOT_THREE}|"
    rf"(?:household|family) size (?:of |is )?{_NOT_THREE}|"
    r"single (?:person|professional|parent|adult|man|woman)|bachelor|unmarried|"
    r"just me|(?:live|living|moving) alone|no (?:kids|children)|"
    r"(?:two|three|four|five|six|[2-9]) (?:kids|children)|"
    r"(?:one|1|three|four|[3-9]) adults|"
    r"couple(?! (?:with|and) (?:a|one|1) (?:child|kid))(?! of)|"
    r"dual[- ](?:income|earner)s?|two (?:incomes|earners)|"
    r"both (?:of us |adults |partners )?(?:work\w*|earn\w*)|"
    r"(?:spouse|wife|husband|partner) (?:also|will also) (?:works?|earns?))\b",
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
    r"rising|risen|falling(?! (?:ill|sick))|fallen(?! (?:ill|sick))|"
    r"shot up|soared|surged|than (?:it (?:was|did) )?(?:\w+ ){1,2}years? ago|"
    r"(?:done|doing|performed|fared) \w+ against)\b",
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
    r"(?<!tax )rate|at present|this (?:morning|afternoon|evening|week))\b",
    re.IGNORECASE,
)
# "Is the dollar dear these days?" compares with the rupee without naming it.
_DEAR = re.compile(
    r"\b(?:euro|pound|sterling|dollar|franc|yen|dirham)\b.{0,20}\b"
    r"(?:expensive|cheap|costly|dear|strong|weak)\b",
    re.IGNORECASE,
)
_HOW_SOON = re.compile(
    r"\bcan (?:i|we) get\b.{0,40}\b(?:quick(?:ly)?|fast|soon)\b", re.IGNORECASE)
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
    # "A Dutch-speaking area" of Belgium is not the Netherlands.
    text = re.sub(r"(?i)\b\w+[- ]speaking\b", " ", text)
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


# "Top 5 countries by savings": a count, and what to order by.
_COUNTS = {w: n for n, w in enumerate(
    "one two three four five six seven eight nine ten".split(), 1)}
_NUMBER_WORD = r"(\d{1,2}|one|two|three|four|five|six|seven|eight|nine|ten)"
_ORDER_WORD = r"(?:top|best|highest|lowest|safest|cheapest)"
_TOP_N = re.compile(
    rf"\b{_ORDER_WORD}\s+{_NUMBER_WORD}\b|\b{_NUMBER_WORD}\s+{_ORDER_WORD}\b",
    re.IGNORECASE,
)
_TOP_SOME = re.compile(r"\btop\s+(?:countries|places|destinations)\b", re.IGNORECASE)
_LISTS_PLACES = re.compile(
    r"\b(countr\w+|places?|destinations?|nations?|top|safest|cheapest)\b",
    re.IGNORECASE,
)
_NOT_PLACES = re.compile(
    r"\b(domains?|sectors?|industr\w+|roles?|routes?|visas?)\b", re.IGNORECASE)
_MEASURE_WORDS = (
    ("safety", r"safe\w*|safety"),
    ("take_home", r"take[- ]?home|net pay|in[- ]hand"),
    ("savings", r"sav\w+"),
    ("tax_rate", r"tax\w*"),
    ("total_cash", r"total cash|(?:six|6)[- ]months?|survival buffer"),
    ("upfront_cash", r"upfront|relocat\w+|cost to move|cheapest to move|move to"),
    ("gross_pay", r"gross|salar\w+|pay\w*|earn\w*|income|wages?"),
)
# Geography, not stored facts: which of the destinations each region takes in.
_REGIONS = (
    ("European", r"europe\w*", (
        "Barcelona", "Belgium", "Denmark", "Finland", "France", "Germany",
        "Ireland", "Luxembourg", "Netherlands", "Norway", "Poland",
        "Switzerland", "United Kingdom")),
    ("Nordic", r"nordics?|scandinavia\w*", ("Denmark", "Finland", "Norway")),
    ("Asian", r"asia\w*", ("Hong Kong", "Japan", "Singapore", "Taiwan")),
    ("Middle East", r"middle[- ]east\w*|gulf", ("Dubai",)),
    ("North American", r"north america\w*", ("Canada", "United States")),
    ("Oceania", r"oceania\w*|australasia\w*", ("Australia", "New Zealand")),
)
_REGION = re.compile(
    r"\b(?:(?:in|from|within) )?(?:the )?\b("
    + "|".join(words for _, words, _ in _REGIONS) + r")\b",
    re.IGNORECASE,
)


def top_n(text: str) -> int | None:
    """How many places a "top 5" question wants, if it is one about places."""
    if _NOT_PLACES.search(text):
        return None
    most = 5 if _MOST.search(text) and rank_measure(text) else None
    if not _LISTS_PLACES.search(text):
        return most
    if match := _TOP_N.search(text):
        word = (match.group(1) or match.group(2)).lower()
        return _COUNTS.get(word) or int(word) or None
    return 5 if _TOP_SOME.search(text) else most


_MOST = re.compile(
    r"\b(?:which|where)\b.*\b(?:most|highest|lowest|safest|cheapest|least)\b",
    re.IGNORECASE,
)


def rank_measure(text: str) -> str | None:
    """What to order the places by, or nothing if the question does not say."""
    for measure, words in _MEASURE_WORDS:
        if re.search(rf"\b(?:{words})\b", text, re.IGNORECASE):
            return measure
    return None


def lowest_first(text: str, measure: str) -> bool:
    """A low tax or cost is what "top" means; "highest" says otherwise."""
    if re.search(r"\b(lowest|least|cheapest|smallest)\b", text, re.IGNORECASE):
        return True
    if re.search(r"\b(highest|most|largest)\b", text, re.IGNORECASE):
        return False
    return measure in ("tax_rate", "upfront_cash", "total_cash")


def region(text: str) -> tuple[str, tuple[str, ...]] | None:
    """The region named, as an adjective, and the destinations in it."""
    if not (match := _REGION.search(text)):
        return None
    return next((label, places) for label, words, places in _REGIONS
                if re.fullmatch(words, match.group(1), re.IGNORECASE))


# A currency the person wants figures in. The narrower names come first.
_CURRENCY_NAMES = (
    ("SGD", r"singapore(?:an)? dollars?|SGD"),
    ("AUD", r"australian dollars?|AUD"),
    ("CAD", r"canadian dollars?|CAD"),
    ("HKD", r"hong kong dollars?|HKD"),
    ("NZD", r"new zealand dollars?|NZD"),
    ("TWD", r"(?:new )?taiwan(?:ese)? dollars?|TWD"),
    ("USD", r"(?:us |american )?dollars?|USD"),
    ("EUR", r"euros?|EUR"),
    ("GBP", r"(?:british |uk )?pounds?(?: sterling)?|sterling|GBP"),
    ("CHF", r"(?:swiss )?francs?|CHF"),
    ("JPY", r"(?:japanese )?yen|JPY"),
    ("AED", r"(?:uae )?dirhams?|AED"),
    ("NOK", r"norwegian kron(?:e|er)|NOK"),
    ("DKK", r"danish kron(?:e|er)|DKK"),
    ("PLN", r"(?:polish )?zlot(?:y|ys)|PLN"),
    ("INR", r"rupees?|INR"),
)
_FILLER = re.compile(
    r"\b(and|or|what|how|about|show|me|us|it|that|this|them|please|convert|give|"
    r"can|you|i|we|want|see|the|same|now|instead|amounts?|figures?|terms|in|into|to)\b",
    re.IGNORECASE,
)


def _asking_form(name: str) -> str:
    """ "in euros" or "euro figures": a request, not talk about the currency."""
    return (rf"\b(?:in|into|to|for|as)\s+(?:the\s+)?(?:{name})\b|"
            rf"\b(?:{name})\s+(?:amounts?|figures?|terms)\b")


def currency(text: str) -> str | None:
    for code, name in _CURRENCY_NAMES:
        if re.search(_asking_form(name), text, re.IGNORECASE):
            return code
    return None


_LOOKS_BACK = re.compile(
    r"\b(?:lately|recently|since|ago|last (?:year|few|five|one|\d+)|"
    r"over (?:the )?(?:last |past )?(?:a |one |five |few |\d+ )?(?:years?|months)|"
    r"moved|changed|done|fared|strengthened|weakened|appreciated|depreciated)\b",
    re.IGNORECASE,
)
# Money figures have no history; a forecast is not something the past answers.
_NOT_A_RATE = re.compile(
    r"\b(?:pay\w*|salar\w+|sav\w+|rents?|prices?|costs?|tax\w*|earn\w*|income|"
    r"fees?|will|would|should|forecast\w*|predict\w*|next)\b",
    re.IGNORECASE,
)


def rate_history(text: str) -> str | None:
    """The currency, if this asks how it has moved against the rupee."""
    if _NOT_A_RATE.search(text) or not _AGAINST.search(text):
        return None
    if not (_HISTORY.search(text) or _LOOKS_BACK.search(text)):
        return None
    for code, name in _CURRENCY_NAMES:
        if re.search(rf"\b(?:{name})\b", text, re.IGNORECASE):
            return code
    return None


def without_currency(text: str) -> str:
    """So that "in Singapore dollars" does not also name Singapore."""
    for _, name in _CURRENCY_NAMES:
        text = re.sub(_asking_form(name), " ", text, flags=re.IGNORECASE)
    return " ".join(text.split())


def only_currency(text: str) -> bool:
    """ "and in euros?": nothing new is asked but the currency."""
    if not currency(text):
        return False
    return not re.sub(r"\W", "", _FILLER.sub(" ", without_currency(text)))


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
    if _DEAR.search(text) and _NOW.search(text):
        return True
    return all(p.search(text) for p in (_FOREIGN, _AGAINST, _NOW))


def asks_how_soon(text: str) -> bool:
    """How fast something can be had, which the stored rules may answer."""
    return _HOW_SOON.search(text) is not None


_WOMEN = re.compile(
    r"\b(?:women|woman|female|girls?|ladies|lady|wife|daughters?|mother|mum|mom)\b",
    re.IGNORECASE,
)


def about_women(text: str) -> bool:
    return _WOMEN.search(text) is not None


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


# "What countries do you support?": the whole list, with nothing else asked of
# it. "Which countries list FinTech?" is a different question.
_WHICH_PLACES = re.compile(
    r"^\W*(?:(?:what|which|how many)(?: (?:all|are|is))?(?: the)?(?: list of)?"
    r"(?: supported| covered| available)? "
    r"(?:countries|destinations|places|nations)"
    r"(?:(?: do| does| can| are| is| have| has| you| we| this| the| app| portal"
    r"| site| support\w*| cover\w*| include[sd]?| available| there| listed| here"
    r"| have| know| part| of| in| for| compar\w+| exercise| scope)*)"
    r"|(?:(?:list|show|tell)(?: me)?(?: all)?(?: of)?(?: the)? )?"
    r"(?:(?:supported|covered|available) )?"
    r"(?:list of )?(?:countries|destinations)(?: (?:you |do you )?"
    r"(?:support\w*|cover\w*|available|have))?)"
    r"(?: (?:information|data|info)(?: on| about| for)?)?\W*$",
    re.IGNORECASE,
)


def asks_which_places(text: str) -> bool:
    # A region narrows the list; it asks nothing else.
    plain = " ".join(_REGION.sub(" ", text).split())
    return _WHICH_PLACES.match(plain) is not None
