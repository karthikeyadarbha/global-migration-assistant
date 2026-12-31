"""The first skilled-work visa route for five popular countries.

Run with: python -m app.data.visa_routes --actor "Your name"

The figures were read from official pages on or before 31 December 2026. Every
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
