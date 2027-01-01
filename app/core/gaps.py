"""Questions about things that are not stored, answered plainly by code.

Without this a model picks the nearest subject and shows unrelated figures.
"""

import re

_GAPS = (
    # Before the tax breaks and pay rules, which share some words.
    (r"\b\w+[- ]speaking (?:area|region|part)s?\b|\bspeaking (?:area|region)\b",
     "Which language is spoken in which area is not stored. You can ask about "
     "the language used in hospitals."),
    (r"\bwaiting period\b",
     "Waiting periods for public health cover, and how you are covered until it "
     "starts, are not stored. Check the official health site for that place."),
    (r"\b(?-i:ACC|PBS)\b",
     "Accident cover and prescription subsidy schemes, and who may use them, are "
     "not stored. Check the official health site."),
    (r"\bjob postings?\b",
     "There is no data on job postings or hiring trends."),
    (r"\bpegged\b|\bpeg\b",
     "Two destinations' currencies are tied to the US dollar: the UAE dirham "
     "(Dubai) and the Hong Kong dollar, which is held in a narrow band. The "
     "rupee still moves against the dollar, so savings counted in rupees can "
     "still change."),
    (r"\b(?:care (?:more )?about|prioriti[sz]\w+)\b.{0,120}\b(?:than|rank\w*)\b",
     "I can't weigh one priority against another. You can ask for a top list by "
     "one figure (savings, take-home pay, tax rate or safety), and then about "
     "permanent residence or schools in the places listed."),
    # Accounts and funds left in India have a stored note of their own.
    (r"^(?!.*\b(?:PPF|bank accounts?)\b).*\b(rsus?|esops?|stock options?|equity grants?|mutual funds?|"
     r"rental income|capital gains)\b",
     "Tax on your own investments, rental income or share grants is not "
     "covered. Ask a cross-border tax adviser."),
    (r"\b(admission|tuition) fees?\b|"
     r"\brent\b.{0,60}\bneighbou?rhoods?\b|\bneighbou?rhoods?\b.{0,60}\brent\b",
     "Rents for particular neighbourhoods and fees for particular schools are "
     "not stored. The money figures assume a 2-bedroom flat outside the city "
     "centre and a private school where applicable."),
    (r"\b(public|state|government|free) school\b.*\b(sav\w+|cost|fees?)\b|"
     r"\b(sav\w+|cost|fees?)\b.*\b(public|state|government|free) school\b",
     "There is no figure for using a public school. The published figures "
     "assume a private international school where applicable."),
    (r"\bvisa (slots?|appointments?)\b|\b(job openings?|vacanc\w+|lay[- ]?offs?)\b|"
     r"\b(jobs?|hiring)\b.{0,40}\b(growing|right now|this week|currently)\b",
     "There is no live information on visa appointments, job openings, hiring "
     "or layoffs."),
    (r"\bhiring\b.{0,80}\b(slow\w*|compared)\b|\bslow\w*\b.{0,40}\bhiring\b",
     "There is no information on hiring trends in any country."),
    (r"\bpivot\w*\b|\bhow (easily|hard|difficult)\b.{0,80}\b(switch|transition|"
     r"move into)\b",
     "Nothing is stored on how easy it is to change role. You can ask which "
     "role tracks are covered."),
    (r"\b(lowest|least|less|low) competition\b",
     "There is no information on how many people compete for jobs in any field "
     "or country."),
    (r"\b(extra|premium|more)\b.{0,60}\b(ai|ml|machine learning)\b.{0,20}\bskills?\b",
     "There are no pay figures by skill, such as AI or machine learning."),
    # "A nearshore GCC hub like Warsaw" is about a destination, not India.
    (r"^(?!.*\bnearshore\b).*(?:\bGCCs?\b|\bglobal capability cent)",
     "Jobs in India, including Global Capability Centres, are not covered."),
    (r"\bwithout (?:buying |owning |a )*car\b|\bpublic transport is (reliable|free)",
     "There is no information on public transport or living without a car."),
    (r"\bwithout (?:learning|speaking) (?:a |the )?(?:new |local )?language\b",
     "There is no information on which languages daily life or work needs. "
     "You can ask about the language used in hospitals."),
    (r"\b30 ?% ruling\b|\bbeckham\b|\btax (?:break|relief|exemption|incentive)s?\b"
     r".{0,40}\bexpat|\bexpat\w*\b.{0,40}\btax (?:break|relief|exemption)",
     "Special tax schemes for newcomers are not stored. You can ask for the "
     "published tax rates."),
)
_TERMS = re.compile(
    r"\bwhat\b.*\b(lakh|crore|compass|kennismigrant|csep|hkid|aprc|ihs)\b.*\bmean|"
    r"\bwhat (?:is|are) (?:an? )?(lakh|crore)", re.IGNORECASE)
_NUMBERS = "1 lakh is 100,000 and 1 crore is 10,000,000."
_NO_TERMS = "Visa and residency terms are not explained here yet."


def gap(question: str) -> str | None:
    """What to say if the question is about something not stored."""
    if _TERMS.search(question):
        lines = [_NUMBERS] if re.search(r"(?i)lakh|crore", question) else []
        if re.search(r"(?i)compass|kennismigrant|csep|hkid|aprc|ihs", question):
            lines.append(_NO_TERMS)
        return " ".join(lines)
    return next((says for pattern, says in _GAPS
                 if re.search(pattern, question, re.IGNORECASE)), None)
