"""Questions the stored notes answer, picked out from their words by code.

A model labels these as a whole subject, so a question about pickpockets got
every safety score, and one about visiting hours got every healthcare note.
"""

import re
from dataclasses import dataclass, replace

_I = re.IGNORECASE


@dataclass(frozen=True)
class Topic:
    asked: re.Pattern  # the question
    notes: tuple[str, ...]  # note topics that may answer it
    says: re.Pattern | None = None  # only notes mentioning this; None is all
    caveat: str = ""  # what the notes do not show
    empty: str = ""  # if none of them may be shown
    # Visa routes to show: "investor_talent", "family" or "direct_pr".
    routes: str = ""


_ONLY = "Only notes that mention it are listed. The others say nothing either way."


def _topic(asked, notes, says=None, caveat="", empty="", routes=""):
    return Topic(re.compile(asked, _I), tuple(notes.split()),
                 re.compile(says, _I) if says else None, caveat, empty, routes)


_HAZARD = re.compile(r"earthquake|typhoon|bushfire|flood", _I)
_HAZARDS = _HAZARD.pattern + r"|natural (?:disaster|hazard|risk)"

TOPICS = (
    _topic(r"\bPPF\b|\bNRE\b|\bNRO\b|\b(?:indian )?bank accounts?\b",
           "tax_compliance"),
    _topic(r"(?=.*\b(?:public transport|transit)\b).*\bfree\b",
           "safety", r"free transit|public transport",
           "What transport costs, and what free transport saves, are not stored."),
    _topic(r"\bsnow\w*\b", "weather_diet",
           caveat="Snow and temperature are not recorded for each destination, "
                  "so places can't be filtered by them."),
    # A partner's right to work has a note of its own.
    _topic(r"^(?!.*\b(?:spouse|partner|wife|husband)\b).*(?:\bopen work permits?\b|"
           r"\bgold card\b|\bTTPS\b|\btop talent pass\b|"
           r"\bty(?:ing|ed)\b.{0,30}\bemployer\b|"
           r"\btied to (?:a|one|the) (?:single )?employer\b)",
           "", routes="investor_talent",
           empty="Open work permits, such as a Gold Card or a talent pass, are "
                 "not in the approved facts yet. Check the official immigration "
                 "site."),
    _topic(r"(?=.*\b(?:PR|permanent residen\w+)\b).*(?:\bpoints?\b|\bdirect(?:ly)?\b)",
           "", routes="direct_pr",
           empty="Routes straight to permanent residence are not in the approved "
                 "facts yet. Check the official immigration site."),
    _topic(r"\battendant\b|\bstay(?:ing)? overnight\b|\bvisiting (?:hours|rules)\b",
           "healthcare_hospitality", r"attendant|visiting", _ONLY),
    _topic(r"(?=.*\bhospitals?\b).*(?:\bhotels?\b|home[- ]?(?:cooked|made))",
           "healthcare_hospitality",
           r"hotel|bring|outside food|family delivery|homemade", _ONLY),
    _topic(r"\bantibiotics?\b|\bstrong medicines?\b|\breluctant to prescribe\b",
           "healthcare_doctors healthcare_medicines",
           r"antibiotic|conservative", _ONLY),
    _topic(r"\bdeductibles?\b|\bout[- ]of[- ]pocket\b",
           "healthcare_cost_wait healthcare_insurance",
           r"deductible|co-?pay|kids", _ONLY),
    _topic(_HAZARDS, "safety", _HAZARDS, _ONLY),
    _topic(r"pick[- ]?pocket|\bpetty (?:theft|crime)\b|\bsnatching\b|\btheft\b",
           "safety", r"pickpocket|theft|snatch",
           _ONLY + " The notes do not rank cities or stations."),
    _topic(r"(?=.*\bsuburbs?\b).*\b(?:downtown|inner|city cent\w+|core)\b",
           "safety", r"suburb|downtown|inner|CBD",
           "No figure measures the gap between suburbs and city centres."),
    _topic(r"(?=.*\b(?:school|admissions?)\b).*\b(?:which month|what month|"
           r"best (?:month|time)|when should)\b",
           "schools"),
    _topic(r"\b(?:upfront|advance) rent\b|\brental deposit\b|\bcredit history\b|"
           r"\b(?:landlords?\b.*\bdeposit|deposit\b.*\blandlords?)\b|"
           r"\b(?:temporary|corporate) (?:housing|accommodation)\b|"
           r"\brelocation allowance\b",
           "housing"),
    _topic(r"(?=.*\bparents?\b).*\b(?:visit\w*|visitor|longer stays?)\b|"
           r"\bsuper visa\b",
           "parents", routes="family",
           empty="Visa rules for visiting parents are not in the approved facts "
                 "yet. Check the official immigration site."),
)


def match(question: str) -> Topic | None:
    found = next((t for t in TOPICS if t.asked.search(question)), None)
    # Asked about earthquakes, a place with only bushfires is not an answer.
    if found and found.says and found.says.pattern == _HAZARDS:
        if named := sorted({word.lower() for word in _HAZARD.findall(question)}):
            return replace(found, says=re.compile("|".join(named), _I))
    return found
