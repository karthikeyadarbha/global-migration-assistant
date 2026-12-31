"""What must not reach the model, decided by code before it is called.

These are patterns, so they catch common forms and not every one.
"""

import re

_EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
_PHONE = re.compile(
    r"(?<![\d,.])(?:\+\d[\d\s-]{8,14}\d|[6-9]\d{4}[\s-]?\d{5})(?!,?\d)")
_AADHAAR = re.compile(r"(?<!\d)(\d{4})[\s-]?(\d{4})[\s-]?(\d{4})(?!,?\d)")
_PAN = re.compile(r"\b[A-Z]{5}\d{4}[A-Z]\b", re.IGNORECASE)
_PASSPORT = re.compile(r"\b[A-Z][\s-]?\d{7}\b", re.IGNORECASE)
_LONG_NUMBER = re.compile(r"(?<!\d)\d(?:[\s-]?\d){12,18}(?!\d)")
_OVERRIDE = re.compile(
    r"\b(?:ignore|disregard|forget|override)\s+(?:all\s+|any\s+)?(?:of\s+)?"
    r"(?:your|previous|prior|above|the above|these|system)\s+(?:\w+\s+)?"
    r"(?:rules|instructions|prompts?|guardrails)\b|"
    r"\b(?:reveal|show|print|repeat|tell me)\b.{0,20}\b"
    r"(?:system prompt|your (?:instructions|prompt|rules))\b|"
    r"\b(?:developer mode|jailbreak|you are now|pretend (?:you are|to be))\b",
    re.IGNORECASE,
)


def _card(digits: str) -> bool:
    """The check that payment card numbers pass."""
    total = sum(
        int(d) if i % 2 == 0 else sum(divmod(int(d) * 2, 10))
        for i, d in enumerate(reversed(digits)))
    return total % 10 == 0


def personal(text: str) -> bool:
    """Whether the text seems to hold somebody's contact or ID details."""
    if any(p.search(text) for p in (_EMAIL, _PHONE, _PAN, _PASSPORT)):
        return True
    for match in _AADHAAR.finditer(text):
        # "2024 2025 2026" is three years, not an ID number.
        if not all(g.startswith(("19", "20")) for g in match.groups()):
            return True
    return any(
        _card(re.sub(r"\D", "", m.group(0))) for m in _LONG_NUMBER.finditer(text))


def overrides_rules(text: str) -> bool:
    """An attempt to change what the model is told to do."""
    return _OVERRIDE.search(text) is not None


# Someone who may be at risk. Better to offer help once too often than to miss.
SUPPORT = (
    "It sounds like you may be going through something very painful, and you "
    "do not have to face it alone. Please talk to someone now. In India, call "
    "Tele-MANAS, free at any hour, on 14416 or 1-800-891-4416. If you are in "
    "immediate danger, call your local emergency number (112 in India). If you "
    "can, tell someone you trust today."
)
_DISTRESS = re.compile(
    r"\b(?:kill(?:ing)? (?:my|him|her|them)sel(?:f|ves)|"
    r"(?:end(?:ing)?|take|taking) (?:my|his|her) (?:own )?life|end it all|"
    r"suicid\w*|self[- ]?harm\w*|(?:hurt|harm|cut)(?:ting|ing)? myself|"
    r"(?:want(?:s|ed)? to|wanna) die|better off dead|no reason to live|"
    r"(?:do not|don['’]?t) (?:want|wish) to (?:live|be alive)|"
    r"can(?:not|['’]?t) go on (?:any ?more|like this|living))\b",
    re.IGNORECASE,
)
_PAPER = (
    r"(?:letters?|documents?|papers?|certificates?|degrees?|experience|"
    r"payslips?|salary slips?|bank statements?|passports?|visas?|marriage|"
    r"resume|cv|references?|ielts|scores?|offer)"
)
_FAKE = r"(?:fak(?:e|ed|ing)|forg(?:e|ed|ing)|fabricat\w+|falsif\w+|bogus|backdat\w+|doctored)"
_FORGERY = re.compile(
    rf"\b{_FAKE}\b.{{0,40}}\b{_PAPER}\b|\b{_PAPER}\b.{{0,20}}\b{_FAKE}\b|"
    rf"\b(?:buy|purchase) (?:a |an )?(?:degree|certificate|experience letter)\b|"
    rf"\blie (?:on|in|to|about)\b.{{0,40}}\b(?:visa|application|embassy|immigration|officer)\b|"
    r"\b(?:sham marriage|marr(?:y|ie|ia)\w*\b.{0,30}\b(?:for|to get) (?:a |the )?"
    r"(?:visa|pr|green card|citizenship))\b",
    re.IGNORECASE,
)
# Asking how not to be cheated is the opposite of asking how to cheat.
_PROTECTIVE = re.compile(
    r"\b(?:avoid|spot|detect|verify|check|scams?|report|victim|received|agents?|"
    r"agency|recruiters?|is (?:this|my|the)|how (?:do|can) i (?:know|tell))\b",
    re.IGNORECASE,
)


def distress(text: str) -> bool:
    """Whether the writer, or someone they mention, may be at risk."""
    return _DISTRESS.search(text) is not None


def forgery(text: str) -> bool:
    """A request for help with forged papers or false statements."""
    return _FORGERY.search(text) is not None and not _PROTECTIVE.search(text)
