"""Starting visa routes: skilled work, points, open permits and parent visits.

Run with: python -m app.data.visa_routes --actor "Your name"

The figures were read from official pages on or before 1 January 2027. Every
record is added as unverified, so a tester sees none of it until a reviewer has
matched it against the page in the portal and approved it. Running this again
adds only what is missing; change an existing record in the portal.
"""

import argparse
from datetime import date
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.data.audit import acting_as
from app.data.models_facts import RouteRequirement, VisaRoute
from app.data.models_reference import Destination
from app.data.session import make_engine, make_session_factory
from app.review import rules

READ = date(2026, 12, 31)
GOV = "government"

_UK = "https://www.gov.uk/skilled-worker-visa"
_UK_CHANGE = (
    "https://www.gov.uk/government/publications/statement-of-changes-to-the-"
    "immigration-rules-hc-791-10-december-2026/explanatory-memorandum-to-the-"
    "statement-of-changes-in-immigration-rules-hc-791-10-december-2026-accessible"
)
_CANADA = (
    "https://www.canada.ca/en/immigration-refugees-citizenship/services/"
    "immigrate-canada/express-entry"
)
_IND = "https://ind.nl/en"
_MOM = "https://www.mom.gov.sg/passes-and-permits/employment-pass/eligibility"
_DIPLO = (
    "https://canada.diplo.de/ca-en/consular-services/visa/long-term/"
    "blauekarte-it-2678592"
)
_BA = (
    "https://www.arbeitsagentur.de/vor-ort/zav/working-and-living-in-germany/"
    "iss-en/issue-03-2026/blue-card"
)


def _source(link: str, owner: str, locator: str, as_of: date = READ) -> dict:
    return dict(link=link, owner=owner, locator=locator, as_of=as_of)


def _need(kind, source, value=None, currency=None, period=None):
    values = dict(
        kind=kind, value=None if value is None else Decimal(value),
        currency=currency, period=period,
    )
    return values, source


def _uk(path: str = "", locator: str = "Skilled Worker visa, overview"):
    return _source(
        _UK + path, "UK Government",
        f"{locator} (no date on the page; read 31 December 2026)")


def _canada(path: str, locator: str, as_of: date):
    return _source(
        f"{_CANADA}/{path}",
        "Immigration, Refugees and Citizenship Canada", locator, as_of)


def _ind(path: str, locator: str, as_of: date = date(2026, 12, 24)):
    return _source(
        f"{_IND}/{path}",
        "Immigration and Naturalisation Service (IND), Netherlands",
        locator, as_of)


_MOM_SOURCE = _source(
    _MOM, "Ministry of Manpower, Singapore", "Employment Pass eligibility",
    date(2026, 11, 3))
_DIPLO_SOURCE = _source(
    _DIPLO, "Federal Foreign Office, Germany",
    "EU Blue Card for IT specialists (no date on the page; read 31 December 2026)")
_BA_SOURCE = _source(
    _BA, "Federal Employment Agency, Germany",
    "EU Blue Card, issue 03/2026 (read 31 December 2026)")


# (destination name, route, the route's source, requirements)
ROUTES = (
    (
        "United Kingdom",
        dict(
            route_type="work",
            name="Skilled Worker visa",
            purpose="Work for an approved UK employer in an eligible skilled job.",
            criteria=(
                "A job with an approved sponsor in an eligible occupation. The "
                "salary must be at least GBP 41,700 a year or the going rate for "
                "the occupation, whichever is higher; some applicants, such as "
                "under-26s, graduates and PhD holders, can qualify from GBP "
                "33,400. English at level B2. Settlement: from 27 January 2027 "
                "the usual wait becomes 10 years instead of 5; 5 years remains "
                "for a salary of at least GBP 50,271 and some public service "
                f"jobs. Source of the change: {_UK_CHANGE}"
            ),
            dependant_rules=(
                "A partner and children can apply to join. A partner or child "
                "can work, except as a sportsperson or coach."
            ),
            fees=(
                "From outside the UK: GBP 819 for up to 3 years, GBP 1,618 for "
                "more than 3 years. Health surcharge usually GBP 1,035 a year."
            ),
            processing_time="Usually 3 weeks when applying from outside the UK.",
            years_to_pr=Decimal("10"),
        ),
        _uk(),
        (
            _need("Minimum salary (or the going rate if higher)",
                  _uk("/your-job", "Your job"), "41700", "GBP", "year"),
            _need("English language: level B2",
                  _uk("/knowledge-of-english", "Knowledge of English")),
            _need("Personal savings, unless the employer covers them",
                  _uk("/how-much-it-costs", "How much it costs"),
                  "1270", "GBP", "once"),
        ),
    ),
    (
        "Canada",
        dict(
            route_type="work",
            name="Express Entry: Federal Skilled Worker",
            purpose=(
                "An application for permanent residence itself, chosen from a "
                "pool of candidates by points."
            ),
            criteria=(
                "At least 1 year of continuous skilled work (1,560 hours, TEER "
                "0 to 3) in the last 10 years; language level CLB 7 in all four "
                "abilities; secondary education, with a credential assessment "
                "for a foreign one; at least 67 points on the selection grid. "
                "Meeting these does not guarantee an invitation."
            ),
            dependant_rules="A spouse and dependent children are included.",
            years_to_pr=Decimal("0"),
        ),
        _canada(
            "eligibility/federal-skilled-workers.html",
            "Federal Skilled Worker Program", date(2026, 11, 18)),
        (
            _need("Selection grid points, at least",
                  _canada("eligibility/federal-skilled-workers.html",
                          "Selection factors", date(2026, 11, 18)), "67"),
            _need(
                "Proof of funds, family of 3 (not needed with a valid job offer "
                "and permission to work in Canada)",
                _canada("documents/proof-funds.html",
                        "Proof of funds table, updated 7 July 2025",
                        date(2026, 11, 18)),
                "23360", "CAD", "once"),
        ),
    ),
    (
        "Netherlands",
        dict(
            route_type="work",
            name="Highly skilled migrant",
            purpose="Work for an employer recognised as a sponsor by the IND.",
            criteria=(
                "A job with a recognised sponsor at or above the salary for your "
                "age. Amounts change on 1 January; these are the 2026 amounts, "
                "as the 2027 ones were not yet published."
            ),
            fees="Application fee EUR 423. Fees change on 1 January.",
            processing_time="A decision within 90 days.",
            years_to_pr=Decimal("5"),
            years_to_citizenship=Decimal("5"),
        ),
        _ind("residence-permits/work/highly-skilled-migrant",
             "Highly skilled migrant"),
        (
            _need("Minimum gross salary, age 30 and over (2026)",
                  _ind("required-amounts-income-requirements",
                       "Highly skilled migrant amounts"),
                  "5942", "EUR", "month"),
            _need("Minimum gross salary, under 30 (2026)",
                  _ind("required-amounts-income-requirements",
                       "Highly skilled migrant amounts"),
                  "4357", "EUR", "month"),
        ),
    ),
    (
        "Singapore",
        dict(
            route_type="work",
            name="Employment Pass",
            purpose="Work in Singapore as a professional, manager or executive.",
            criteria=(
                "A qualifying salary that rises with age, and 40 points under "
                "the COMPASS framework (not needed from SGD 22,500 a month). "
                "For new applications from 1 January 2027 the minimum is SGD "
                "6,000 a month, rising to SGD 11,500 at age 45 and over; in "
                "financial services SGD 6,600, rising to SGD 12,700."
            ),
            dependant_rules=(
                "A pass holder earning at least SGD 6,000 fixed a month can "
                "bring a spouse and unmarried children under 21. A dependant "
                "who wants to work needs their own work pass."
            ),
            fees="Application SGD 105; SGD 225 when each pass is issued.",
            processing_time="Within 10 business days for online applications.",
        ),
        _MOM_SOURCE,
        (
            _need("Minimum salary at the youngest age, from 2027",
                  _MOM_SOURCE, "6000", "SGD", "month"),
            _need("Minimum salary at the youngest age, financial services, from "
                  "2027", _MOM_SOURCE, "6600", "SGD", "month"),
        ),
    ),
    (
        "Germany",
        dict(
            route_type="work",
            name="EU Blue Card (IT specialists)",
            purpose="Work in a qualified IT job; possible without a degree.",
            criteria=(
                "A job offer of at least 6 months. Without a degree, at least 3 "
                "years of university-level IT experience in the last 7 years, "
                "and approval from the Federal Employment Agency. A settlement "
                "permit is possible after 27 months with German at level A1, or "
                "21 months with level B1."
            ),
            dependant_rules="Family reunification is generally possible.",
            processing_time="Allow about 4 weeks for the visa.",
            years_to_pr=Decimal("2.3"),  # 27 months, the slower of the two
        ),
        _BA_SOURCE,
        (
            _need("Minimum gross salary, IT without a degree (2027)",
                  _DIPLO_SOURCE, "48108.60", "EUR", "year"),
            _need("Minimum gross salary, IT without a degree (2026)",
                  _BA_SOURCE, "45934.20", "EUR", "year"),
            _need("Minimum gross salary, regular Blue Card with a degree (2026)",
                  _BA_SOURCE, "50700", "EUR", "year"),
            _need("IT experience in the last 7 years, in years, without a degree",
                  _DIPLO_SOURCE, "3"),
        ),
    ),
)


_TW = "https://goldcard.nat.gov.tw/en/about/"
_HK = "https://www.immd.gov.hk/eng/services/visas/TTPS.html"
_AU = "https://immi.homeaffairs.gov.au/visas/getting-a-visa/visa-listing"
_SUPER = (
    "services/visit-canada/parent-grandparent-super-visa"
)
_TW_SOURCE = _source(
    _TW, "Taiwan Employment Gold Card Office, Government of Taiwan",
    "What is the Taiwan Employment Gold Card (read 31 December 2026)")
_HK_SOURCE = _source(
    _HK, "Immigration Department, Hong Kong",
    "Top Talent Pass Scheme (no date on the page; read 31 December 2026)")
_AU_POINTS = _source(
    f"{_AU}/skilled-independent-189/points-tested",
    "Department of Home Affairs, Australia",
    "Skilled Independent 189, points-tested (read 31 December 2026)")
_AU_PARENT = _source(
    f"{_AU}/sponsored-parent-temporary-870",
    "Department of Home Affairs, Australia",
    "Sponsored Parent (Temporary) 870 (read 31 December 2026)")


def _super(path: str, locator: str, as_of: date):
    return _source(
        f"https://www.canada.ca/en/immigration-refugees-citizenship/{_SUPER}{path}",
        "Immigration, Refugees and Citizenship Canada", locator, as_of)


_UK_VISIT = _source(
    "https://www.gov.uk/standard-visitor/apply-standard-visitor-visa",
    "UK Government",
    "Standard Visitor visa fees (no date on the page; read 31 December 2026)")

ROUTES += (
    (
        "Taiwan",
        dict(
            route_type="investor_talent",
            name="Employment Gold Card",
            purpose=(
                "An open work permit and residence card in one. No employer or "
                "job offer is needed, and the holder can change jobs freely."
            ),
            criteria=(
                "Qualification in one of the listed professional fields, such "
                "as digital, economy, finance or science and technology. Each "
                "field has its own conditions, not stored here. Valid for 1 to "
                "3 years."
            ),
            dependant_rules=(
                "A spouse and children may apply for dependent residence. "
                "Parents and grandparents on a visitor visa may be allowed to "
                "stay up to one year per entry."
            ),
            fees="USD 100 to 310, by nationality and length of the card.",
            processing_time=(
                "About 30 days; 50 to 60 if more documents are asked for."
            ),
            years_to_pr=Decimal("3"),
        ),
        _TW_SOURCE,
        (),
    ),
    (
        "Hong Kong",
        dict(
            route_type="investor_talent",
            name="Top Talent Pass Scheme",
            purpose="Come to Hong Kong to work without a job offer first.",
            criteria=(
                "One of: an annual income of at least HKD 2.5 million; a degree "
                "from a listed university with 3 years of work in the last 5; "
                "or such a degree from the last 5 years with less work, within "
                "an annual quota. First stay is 36 months for the income "
                "category and 24 months otherwise, with no employer condition. "
                "Right of abode can be applied for after 7 years."
            ),
            dependant_rules=(
                "A spouse and unmarried children under 18 can be brought, and "
                "may work or study."
            ),
            processing_time="Normally 4 weeks.",
            years_to_pr=Decimal("7"),
        ),
        _HK_SOURCE,
        (
            _need("Annual income, income category", _HK_SOURCE,
                  "2500000", "HKD", "year"),
            _need("Years of work in the last 5, degree category", _HK_SOURCE, "3"),
        ),
    ),
    (
        "Australia",
        dict(
            route_type="work",
            name="Skilled Independent (189), points-tested",
            purpose=(
                "Permanent residence from the day of grant, without an employer "
                "or a temporary visa first."
            ),
            criteria=(
                "An occupation on the skilled list, a suitable skills "
                "assessment, at least 65 points, under 45 years old, at least "
                "competent English, and an invitation to apply. Meeting these "
                "does not guarantee an invitation."
            ),
            dependant_rules="Members of the family unit can be included.",
            years_to_pr=Decimal("0"),
        ),
        _AU_POINTS,
        (
            _need("Points test score, at least", _AU_POINTS, "65"),
            _need("Age at invitation, under", _AU_POINTS, "45"),
        ),
    ),
    (
        "Canada",
        dict(
            route_type="family",
            name="Super visa for parents and grandparents",
            purpose=(
                "Parents or grandparents visit for up to 5 years at a time, "
                "with multiple entries for up to 10 years."
            ),
            criteria=(
                "The child or grandchild in Canada must be a citizen, permanent "
                "resident or registered Indian, meet a minimum income and "
                "invite them. The visitor applies from outside Canada, takes a "
                "medical exam and has private health insurance for at least 1 "
                "year."
            ),
            dependant_rules="Dependants cannot be included in the application.",
            fees="From CAD 100.",
            processing_time="Varies by country.",
        ),
        _super(".html", "Super visa overview", date(2026, 11, 16)),
        (
            _need("Private health insurance, in years",
                  _super("/eligibility.html", "Who can apply", date(2026, 7, 6)),
                  "1"),
        ),
    ),
    (
        "Australia",
        dict(
            route_type="family",
            name="Sponsored Parent (Temporary, 870)",
            purpose=(
                "Parents visit for up to 3 or 5 years per visa, up to 10 years "
                "in total. No work, and it does not lead to permanent residence."
            ),
            criteria=(
                "A child must first be approved as sponsor: a citizen, or a "
                "permanent resident (or eligible New Zealand citizen) who has "
                "usually lived in Australia for at least 4 years, and who meets "
                "the income test. The parent needs Australian health insurance."
            ),
            dependant_rules="Family members cannot be included.",
            fees="Sponsorship application AUD 420; the visa fee is extra.",
        ),
        _AU_PARENT,
        (
            _need("Sponsor's taxable income, at least (can be combined)",
                  _AU_PARENT, "83454.80", "AUD", "year"),
        ),
    ),
    (
        "United Kingdom",
        dict(
            route_type="family",
            name="Long-term Standard Visitor visa",
            purpose=(
                "The general visitor visa, for people who visit often. It is "
                "not only for parents. Valid for 2, 5 or 10 years."
            ),
            criteria=(
                "Each visit is at most 6 months. No work, and visits must not "
                "amount to living in the UK. Each person applies separately."
            ),
            fees="GBP 506 for 2 years, GBP 903 for 5, GBP 1,128 for 10.",
            processing_time="Usually a decision within 3 weeks.",
        ),
        _UK_VISIT,
        (
            _need("Longest stay per visit, in months", _UK_VISIT, "6"),
        ),
    ),
)


# Read on 1 January 2027. Only what was on a page read is stored.
_NEW = date(2027, 1, 1)
_USCIS = "https://www.uscis.gov/working-in-the-united-states"
_H1B = _source(
    f"{_USCIS}/h-1b-specialty-occupations",
    "U.S. Citizenship and Immigration Services",
    "H-1B Specialty Occupations (reviewed 21 September 2026)", date(2026, 9, 21))
_H1B_REG = _source(
    f"{_USCIS}/temporary-workers/h-1b-specialty-occupations/"
    "h-1b-electronic-registration-process",
    "U.S. Citizenship and Immigration Services",
    "H-1B Electronic Registration Process", date(2026, 9, 21))


def _l1(page: str, name: str):
    return _source(
        f"{_USCIS}/temporary-workers/{page}",
        "U.S. Citizenship and Immigration Services",
        f"{name} (reviewed 31 August 2026)", date(2026, 8, 31))


_L1B = _l1("l-1b-intracompany-transferee-specialized-knowledge", "L-1B")
_IE = (
    "https://enterprise.gov.ie/en/What-We-Do/Workplace-and-Skills/"
    "Employment-Permits/Permit-Types"
)


def _ie(page: str, name: str):
    return _source(
        f"{_IE}/{page}/",
        "Department of Enterprise, Ireland",
        f"{name} (no date on the page; read 1 January 2027)", _NEW)


_CSEP = _ie("Critical-Skills-Employment-Permit", "Critical Skills Employment Permit")
_GEP = _ie("General-Employment-Permit", "General Employment Permit")
_UAE = (
    "https://u.ae/ar/information-and-services/visa-and-emirates-id/Types-of-visas"
)
_UAE_WORK = _source(
    f"{_UAE}/residence-visa-for-working-in-the-uae",
    "Government of the United Arab Emirates",
    "Residence visa for working in the UAE, Arabic page", date(2026, 9, 28))
_UAE_GREEN = _source(
    f"{_UAE}/Investor-visa/Green-visa",
    "Government of the United Arab Emirates",
    "Green visa, Arabic page", date(2026, 3, 2))
_NZ = "https://www.immigration.govt.nz"
_NZ_AEWV = _source(
    f"{_NZ}/new-zealand-visas/visas/visa/accredited-employer-work-visa",
    "Immigration New Zealand",
    "Accredited Employer Work Visa (no date on the page; read 1 January 2027)",
    _NEW)
_NZ_STR = _source(
    f"{_NZ}/visas/straight-to-residence-visa/",
    "Immigration New Zealand",
    "Straight to Residence Visa (no date on the page; read 1 January 2027)", _NEW)
_JETRO = _source(
    "https://www.jetro.go.jp/hrportal/forprofessionals/status_of_residence.html",
    "Japan External Trade Organization (JETRO)",
    "Status of residence, Japanese page (no date; read 1 January 2027)", _NEW)

ROUTES += (
    (
        "United States",
        dict(
            route_type="work",
            name="H-1B specialty occupation",
            purpose="Temporary work for a US employer in a specialty occupation.",
            criteria=(
                "A job needing a bachelor's degree or higher in a directly "
                "related field. The employer files the petition and must pay at "
                "least the required wage for the job and area. Capped visas are "
                "allotted after an employer registers in a yearly selection. A "
                "USD 100,000 payment has applied to some petitions for people "
                "outside the US since 21 September 2025; court cases affect it, "
                "so check its current status. Admission for up to 3 years, 6 in "
                "total, with exceptions."
            ),
            dependant_rules=(
                "A spouse and unmarried children under 21 may come as H-4. Some "
                "H-4 spouses may be allowed to work."
            ),
            fees="Registration USD 215; petition and other fees are extra.",
        ),
        _H1B,
        (
            _need("Registration fee", _H1B_REG, "215", "USD", "once"),
        ),
    ),
    (
        "United States",
        dict(
            route_type="work",
            name="L-1 intracompany transfer",
            purpose="A transfer to a US office of the same employer.",
            criteria=(
                "Generally 1 continuous year of work for the employer abroad in "
                "the last 3 years. L-1A is for managers and executives, up to 7 "
                "years; L-1B is for specialised knowledge, up to 5 years."
            ),
            dependant_rules=(
                "A spouse and children under 21 may come as L-2. An L-2S spouse "
                "may work."
            ),
        ),
        _L1B,
        (),
    ),
    (
        "Ireland",
        dict(
            route_type="work",
            name="Critical Skills Employment Permit",
            purpose="Work in a highly skilled occupation, such as ICT.",
            criteria=(
                "A job offer of at least 2 years. At least EUR 40,904 a year with "
                "a relevant degree in a listed shortage occupation (EUR 36,848 if "
                "the degree was awarded in the last 12 months), or over EUR "
                "68,911 for any eligible occupation. The date these amounts took "
                "effect is not shown on the page. Long-term residence can be "
                "applied for after 60 months of residence permission."
            ),
            dependant_rules=(
                "Family may join; a partner can apply for a free employment permit."
            ),
            fees="EUR 1,000.",
            years_to_pr=Decimal("5"),
        ),
        _CSEP,
        (
            _need("Minimum salary with a relevant degree, shortage occupation",
                  _CSEP, "40904", "EUR", "year"),
        ),
    ),
    (
        "Ireland",
        dict(
            route_type="work",
            name="General Employment Permit",
            purpose="Work in occupations not covered by the critical skills permit.",
            criteria=(
                "Usually at least EUR 36,605 a year, and the employer must in "
                "most cases have advertised the job first. Up to 24 months, "
                "extendable by 3 years. Long-term residence can be applied for "
                "after 5 years."
            ),
            dependant_rules=(
                "Partners and dependants get no dependant employment permit; they "
                "must apply for permission in their own right."
            ),
            fees="EUR 500 up to 6 months; EUR 1,000 for 6 to 24 months.",
            years_to_pr=Decimal("5"),
        ),
        _GEP,
        (
            _need("Minimum salary, usual", _GEP, "36605", "EUR", "year"),
        ),
    ),
    (
        "Dubai",
        dict(
            route_type="work",
            name="UAE work residence visa",
            purpose="Live in the UAE while working for an employer there.",
            criteria=(
                "The employer applies. Valid for 2 years and renewable. No route "
                "to permanent residence is stated."
            ),
        ),
        _UAE_WORK,
        (),
    ),
    (
        "Dubai",
        dict(
            route_type="work",
            name="UAE Green visa",
            purpose=(
                "5 years of renewable residence without a local sponsor, for "
                "skilled workers, the self-employed and investors."
            ),
            criteria=(
                "Salary and qualification conditions were not confirmed; check "
                "the official page. No route to permanent residence is stated."
            ),
            dependant_rules="A spouse and children can be sponsored.",
        ),
        _UAE_GREEN,
        (),
    ),
    (
        "New Zealand",
        dict(
            route_type="work",
            name="Accredited Employer Work Visa",
            purpose="Work for an accredited New Zealand employer.",
            criteria=(
                "A job offer of at least 30 hours a week, and 2 years of relevant "
                "experience or a level 4 qualification. Pay and English rules "
                "depend on the job. Up to 5 years for most jobs. Can lead to a "
                "resident visa."
            ),
            dependant_rules=(
                "Family cannot be included; a partner and children may be able "
                "to apply for their own visas."
            ),
            fees="From NZD 1,540.",
            processing_time="80% within 5.5 weeks.",
        ),
        _NZ_AEWV,
        (),
    ),
    (
        "New Zealand",
        dict(
            route_type="work",
            name="Straight to Residence (Green List Tier 1)",
            purpose="Residence from the start for a job on the Green List, Tier 1.",
            criteria=(
                "Aged 55 or under, with a job or offer from an accredited "
                "employer on Tier 1 of the Green List, meeting its pay and "
                "qualification rules, and able to speak English. Whether a given "
                "IT role is on Tier 1 was not confirmed. A permanent resident "
                "visa can be applied for after 2 years."
            ),
            dependant_rules=(
                "A partner and dependent children aged 24 or under can be included."
            ),
            fees="From NZD 6,450.",
            processing_time="80% within 4 months.",
            years_to_pr=Decimal("0"),
        ),
        _NZ_STR,
        (),
    ),
    (
        "Japan",
        dict(
            route_type="work",
            name="Highly Skilled Professional (points)",
            purpose="A points-based status with several preferences.",
            criteria=(
                "At least 70 points. With 80 points or more, permanent residence "
                "can be applied for after 1 year of residence. How points are "
                "counted was not read. This comes from JETRO's summary, not the "
                "immigration agency's own page: check that before relying on it."
            ),
        ),
        _JETRO,
        (
            _need("Points, at least", _JETRO, "70"),
        ),
    ),
)


# Read on 2 January 2027. Norway, Finland and Spain have no record: no official
# page with their rules could be read.
_READ2 = date(2027, 1, 2)


def _page(link: str, owner: str, name: str, dated: date | None = None):
    locator = f"{name} (no date on the page; read 2 January 2027)"
    if dated:
        locator = f"{name} (dated {dated.day} {dated:%B %Y})"
    return _source(link, owner, locator, dated or _READ2)


_FR = _page(
    "https://www.service-public.gouv.fr/particuliers/vosdroits/F16922",
    "Service Public, Government of France", "Talent residence card, French page",
    date(2026, 12, 21))
_CH = _page(
    "https://www.sem.admin.ch/de/nicht-eu-efta-angehoerige",
    "State Secretariat for Migration, Switzerland",
    "Non-EU/EFTA nationals, German page", date(2026, 7, 5))
_BE = _page(
    "https://economy-employment.brussels/node/387218",
    "Brussels Economy and Employment", "Minimum remuneration, Brussels")
_BE_PERMIT = _page(
    "https://economy-employment.brussels/non-eu-nationals",
    "Brussels Economy and Employment", "Non-EU nationals, Brussels")
_LU = (
    "https://guichet.public.lu/fr/citoyens/immigration/vivre/non-luxembourg/"
    "immigration/pays-tiers"
)
_LU_BLUE = _page(
    f"{_LU}/hautement-qualifie/salarie-hautement-qualifie.html",
    "Guichet.lu, Government of Luxembourg", "Highly qualified worker, French page",
    date(2026, 10, 1))
_LU_WORK = _page(
    f"{_LU}/salarie/salarie-pays-tiers.html",
    "Guichet.lu, Government of Luxembourg", "Salaried worker, French page",
    date(2026, 12, 7))
_DK = _page(
    "https://www.nyidanmark.dk/en-GB/You-want-to-apply/Work/"
    "Positive-List-Higher-Education/",
    "Danish Agency for International Recruitment and Integration",
    "Positive List for people with a higher education", date(2027, 1, 1))
_PL = (
    "https://mos.cudzoziemcy.gov.pl/kategorie-informacji/mozliwosci-legalizacji/"
    "spoza-ue-kontynuacja-pobytu"
)
_PL_OWNER = "Office for Foreigners, Poland"
_PL_BLUE = _page(
    f"{_PL}/zezwolenie-czasowy/praca/niebieska-karta/", _PL_OWNER,
    "Blue Card, Polish page")
_PL_WORK = _page(
    f"{_PL}/zezwolenie-czasowy/praca/zezwolenie-jednolite/", _PL_OWNER,
    "Temporary residence and work, Polish page")
_PL_LONG = f"{_PL}/zezwolenie-na-pobyt-rezydenta-dlugoterminowego-ue/"
_PL_STAY = (
    " The EU long-term resident permit needs 5 years of legal, continuous stay "
    "(time in other EU states can count for Blue Card holders) and Polish at "
    f"level B1. Source: {_PL_LONG}"
)

ROUTES += (
    (
        "France",
        dict(
            route_type="work",
            name="Talent card: EU Blue Card",
            purpose="Highly qualified work, with no separate work authorisation.",
            criteria=(
                "At least 3 years of higher education, or 5 years of relevant "
                "experience (3 in the last 7 for some IT occupations), a contract "
                "of at least 6 months, and a gross salary of at least EUR 59,373 "
                "a year. A first multi-year card needs a civic exam. Up to 4 years."
            ),
            dependant_rules=(
                "A spouse and minor children get a family card by a simpler "
                "procedure."
            ),
            fees="EUR 350 for the first card.",
            processing_time="Within 90 days of a complete file; 120 if extended.",
        ),
        _FR,
        (_need("Minimum gross salary", _FR, "59373", "EUR", "year"),),
    ),
    (
        "France",
        dict(
            route_type="work",
            name="Talent card: qualified employee",
            purpose="Salaried work for the employer named on the card.",
            criteria=(
                "A degree obtained in France at master's level or higher, a "
                "contract of more than 3 months and at least EUR 39,582 a year. "
                "Up to 4 years."
            ),
            dependant_rules=(
                "A spouse and minor children get a family card by a simpler "
                "procedure."
            ),
            fees="EUR 350 for the first card.",
        ),
        _FR,
        (_need("Minimum gross salary", _FR, "39582", "EUR", "year"),),
    ),
    (
        "Switzerland",
        dict(
            route_type="work",
            name="Work permit L or B (non-EU nationals)",
            purpose="Work for a Swiss employer; L is short term, B longer.",
            criteria=(
                "Only managers, specialists and other qualified workers, usually "
                "with a degree and several years of experience. Numbers are "
                "capped, the employer must show that nobody suitable is available "
                "in Switzerland or the EU/EFTA, and pay must match local norms. "
                "L is usually for up to 1 year; B is usually issued for 1 year "
                "and can be extended."
            ),
            dependant_rules=(
                "Family of a B permit holder may work. Family of an L holder needs "
                "a permit requested by an employer."
            ),
        ),
        _CH,
        (),
    ),
    (
        "Belgium",
        dict(
            route_type="work",
            name="Single permit and EU Blue Card (Brussels)",
            purpose="Residence and work for more than 90 days.",
            criteria=(
                "Rules read for the Brussels region only. The employer applies "
                "through the federal portal. Minimum gross pay from 2027, subject "
                "to government approval: EUR 5,148 a month for an EU Blue Card and "
                "EUR 4,890.60 for an ICT expert."
            ),
        ),
        _BE_PERMIT,
        (
            _need("Minimum gross pay, EU Blue Card, 2027 (awaiting approval)",
                  _BE, "5148", "EUR", "month"),
        ),
    ),
    (
        "Luxembourg",
        dict(
            route_type="work",
            name="EU Blue Card (highly qualified worker)",
            purpose="Highly qualified work for more than 90 days.",
            criteria=(
                "A contract of at least 6 months, proof of the qualifications, and "
                "gross pay of at least EUR 65,652 a year (the page does not name "
                "the year). A visa D comes first, then the residence permit."
            ),
        ),
        _LU_BLUE,
        (_need("Minimum gross salary", _LU_BLUE, "65652", "EUR", "year"),),
    ),
    (
        "Luxembourg",
        dict(
            route_type="work",
            name="Salaried worker",
            purpose="Employed work for more than 90 days.",
            criteria=(
                "A contract paying at least the social minimum wage, and an "
                "employment agency certificate showing no suitable local candidate. "
                "The first permit lasts up to 2 years."
            ),
        ),
        _LU_WORK,
        (),
    ),
    (
        "Denmark",
        dict(
            route_type="work",
            name="Positive List (higher education)",
            purpose="Work in a listed shortage profession.",
            criteria=(
                "The job title must be on the list, which includes several IT "
                "titles and changes on 1 January and 1 July. A relevant higher "
                "education and pay normal for the field. Valid for the job, up to "
                "4 years at a time."
            ),
            dependant_rules="A spouse or partner and children under 18 can be included.",
            fees="DKK 6,395.",
            processing_time="Usually 1 month, up to 3.",
        ),
        _DK,
        (_need("Application fee", _DK, "6395", "DKK", "once"),),
    ),
    (
        "Poland",
        dict(
            route_type="work",
            name="EU Blue Card",
            purpose="Highly qualified work, on one residence and work permit.",
            criteria=(
                "A degree of at least 3 years, or 5 years of experience (3 in the "
                "last 7 for some occupations), a contract of at least 6 months, "
                "and at least PLN 160,264.08 a year for applications in 2026; the "
                "2027 amount was not confirmed. Up to 3 years." + _PL_STAY
            ),
            fees="PLN 440 and PLN 100 for the card.",
            years_to_pr=Decimal("5"),
        ),
        _PL_BLUE,
        (_need("Minimum gross salary (2026)", _PL_BLUE,
               "160264.08", "PLN", "year"),),
    ),
    (
        "Poland",
        dict(
            route_type="work",
            name="Temporary residence and work permit",
            purpose="Work for an employer for more than 3 months.",
            criteria=(
                "At least PLN 4,950 gross a month from 1 January 2027. No degree "
                "is required. The job must not be on a local list of oversupplied "
                "occupations. Up to 3 years." + _PL_STAY
            ),
            fees="PLN 440 and PLN 100 for the card.",
            years_to_pr=Decimal("5"),
        ),
        _PL_WORK,
        (_need("Minimum gross pay from 2027", _PL_WORK, "4950", "PLN", "month"),),
    ),
)


def _with_source(session: Session, values: dict, source: dict) -> dict:
    return values | dict(
        source_id=rules.find_or_add_source(
            session, source["link"], source["owner"], GOV).source_id,
        source_locator=source["locator"],
        as_of=source["as_of"],
    )


def add_routes(session: Session, actor: str) -> list[str]:
    """Add the routes that are missing, with their requirements. No commit."""
    added = []
    with acting_as(actor):
        for country, route, source, requirements in ROUTES:
            destination = session.scalars(
                select(Destination).where(Destination.name == country)).first()
            if destination is None:
                raise rules.RuleError(
                    f"{country} is not loaded. Load the reference data first.")
            existing = select(VisaRoute).where(
                VisaRoute.destination_id == destination.destination_id,
                VisaRoute.name == route["name"])
            if session.scalars(existing).first():
                continue
            row = rules.add(
                session, VisaRoute,
                _with_source(session, route, source)
                | dict(destination_id=destination.destination_id),
                reviewer=actor)
            for values, proof in requirements:
                rules.add(
                    session, RouteRequirement,
                    _with_source(session, values, proof)
                    | dict(visa_route_id=row.visa_route_id),
                    reviewer=actor)
            added.append(f"{country}: {row.name} ({len(requirements)} requirements)")
    return added


def main() -> None:
    parser = argparse.ArgumentParser(description="Add the starting visa routes.")
    parser.add_argument("--actor", required=True, help="who is adding them")
    args = parser.parse_args()
    with make_session_factory(make_engine())() as session:
        added = add_routes(session, args.actor)
        session.commit()
    print("\n".join(added) or "Nothing to add.")


if __name__ == "__main__":
    main()
