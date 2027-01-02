"""Apply an AI fact-check of visa records added on 1 and 2 January 2027.

Run with: python -m app.data.ai_review

Each record was compared with its official page by a second, separate AI
reading. Records that matched, once corrected, are approved under a name that
says an AI checked them. The others are held back with a review comment.
A record is touched only while it is unverified and still holds the text that
was checked, so nobody's own review or edit is changed.
"""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.data.models_facts import RouteRequirement, VisaRoute
from app.data.models_reference import Destination
from app.data.session import make_engine, make_session_factory
from app.data.visa_routes import ROUTES
from app.review import rules

REVIEWER = "Claude (AI check)"

# (destination, route): {field: (text to replace, corrected text)} to approve,
# where an empty first text adds to the end; or a string, the reason to hold.
DECISIONS = {
    ("United States", "L-1 intracompany transfer"): {
        "criteria": ("", " The first stay is up to 3 years, or 1 year for a new "
                         "office."),
        "dependant_rules": ("children under 21", "unmarried children under 21"),
    },
    ("Ireland", "Critical Skills Employment Permit"): {
        "criteria": ("for any eligible occupation",
                     "for any occupation not on the ineligible list. Without a "
                     "degree, relevant experience is needed. The holder is "
                     "expected to stay at least 9 months with the first employer, "
                     "and should apply at least 12 weeks before the start date"),
        "dependant_rules": (
            "a partner can apply for a free employment permit",
            "a partner already resident in Ireland can apply for an employment "
            "permit, currently free"),
    },
    ("Ireland", "General Employment Permit"): {
        "criteria": ("Usually at least EUR 36,605 a year",
                     "Generally at least EUR 36,605 a year (lower rates apply to "
                     "some roles and recent Irish graduates)"),
    },
    ("New Zealand", "Accredited Employer Work Visa"): {
        "criteria": ("Up to 5 years for most jobs.",
                     "Up to 5 years for most jobs, or 3 for jobs at skill level "
                     "4 or 5."),
        "dependant_rules": (
            "a partner and children may be able to apply for their own visas",
            "depending on pay and skill level, the worker may be able to support "
            "a partner's visitor or work visa and children's visitor or student "
            "visas"),
    },
    ("New Zealand", "Straight to Residence (Green List Tier 1)"): {
        "criteria": ("", " The job must be permanent or for at least 12 months, "
                         "or contracts totalling at least 6 months."),
        "dependant_rules": ("can be included.",
                            "can be included; a partner must have lived with the "
                            "applicant for 12 months."),
    },
    ("France", "Talent card: EU Blue Card"): {
        "criteria": ("A first multi-year card needs a civic exam. Up to 4 years.",
                     "A first multi-year card needs a civic exam unless over 65. "
                     "The card lasts as long as a contract of 2 years or more, up "
                     "to 4 years; for a shorter one, the contract plus 3 months, "
                     "up to 2 years."),
        "processing_time": ("; 120 if extended", ""),
    },
    ("France", "Talent card: qualified employee"): {
        "criteria": ("Up to 4 years.",
                     "The card lasts as long as the contract, up to 4 years. A "
                     "first multi-year card needs a civic exam. Other degrees and "
                     "other talent routes also exist."),
    },
    ("Switzerland", "Work permit L or B (non-EU nationals)"): {
        "criteria": ("", " A job offer alone is not enough. Also see "
                         "https://www.sem.admin.ch/de/faq-arbeit and "
                         "https://www.sem.admin.ch/de/"
                         "grundlagen-zur-arbeitsmarktzulassung"),
        "dependant_rules": ("Family of a B permit holder may work.",
                            "A B permit holder's spouse and children may work "
                            "while the permit is valid."),
    },
    ("Luxembourg", "EU Blue Card (highly qualified worker)"): {
        "criteria": ("A visa D comes first, then the residence permit.",
                     "A visa D must be applied for before entry, and the "
                     "residence permit before that visa expires."),
    },
    ("Luxembourg", "Salaried worker"): {
        "criteria": ("at least the social minimum wage",
                     "at least the monthly social minimum wage"),
        "purpose": ("", " The employer cannot usually be changed in the first "
                        "6 months."),
    },
    ("Poland", "EU Blue Card"): {
        "criteria": ("(time in other EU states can count for Blue Card holders)",
                     "(a Blue Card holder may count 3 years in other EU states if "
                     "the last 2 are in Poland), income and health insurance,"),
    },
    ("Poland", "Temporary residence and work permit"): {
        "criteria": ("No degree is required.",
                     "No education requirement is listed, and pay must not be "
                     "below that of comparable workers."),
    },
    ("Dubai", "UAE work residence visa"): {
        "criteria": ("Valid for 2 years and renewable.",
                     "Valid for 2 years and renewable on the authorities' terms. "
                     "The page directs skilled workers to the Green visa."),
    },
    ("Dubai", "UAE Green visa"):
        "Held: the salary and qualification conditions for skilled workers are "
        "not on the page. Read https://icp.gov.ae/green-residency/ and add them.",
    ("Denmark", "Positive List (higher education)"):
        "Held: the duration and family rules were read only from a summary, and "
        "the list may predate the 1 January 2027 update. Check the live page.",
    ("Japan", "Highly Skilled Professional (points)"):
        "Held: the source is JETRO's summary, which does not state 70 points as "
        "the qualifying mark. Check the immigration agency's own page.",
    ("Belgium", "Single permit and EU Blue Card (Brussels)"):
        "Held: the 2027 pay figures await government approval, the permit "
        "wording is from https://economy-employment.brussels/authorisation-work "
        "and only Brussels was read.",
}


def _changed(old: str, change: tuple[str, str]) -> str:
    find, put = change
    if not find:
        return old + put
    if old.count(find) != 1:
        raise rules.RuleError(f"The checked text is not as expected: {find!r}")
    return old.replace(find, put)


def _requirements(session: Session, route: VisaRoute):
    return session.scalars(select(RouteRequirement).where(
        RouteRequirement.visa_route_id == route.visa_route_id,
        RouteRequirement.superseded_at.is_(None))).all()


def review(session: Session) -> list[str]:
    """Apply each decision that still fits. No commit."""
    done = []
    for country, route, _, needs in ROUTES:
        decision = DECISIONS.get((country, route["name"]))
        if decision is None:
            continue
        row = session.scalars(select(VisaRoute).join(
            Destination, Destination.destination_id == VisaRoute.destination_id
        ).where(
            Destination.name == country, VisaRoute.name == route["name"],
            VisaRoute.superseded_at.is_(None))).first()
        if row is None or row.status != "unverified" or any(
                getattr(row, field) != value for field, value in route.items()):
            continue
        if isinstance(decision, str):
            rules.needs_work(
                session, row, reviewer=REVIEWER, seen=row.updated_at,
                reason=decision)
            done.append(f"held: {country}: {route['name']}")
            continue
        changes = {f: _changed(getattr(row, f), c) for f, c in decision.items()}
        row = rules.edit(
            session, row, reviewer=REVIEWER, seen=row.updated_at,
            changes=changes | {"source_locator": row.source_locator})
        rules.approve(session, row, reviewer=REVIEWER, seen=row.updated_at)
        checked = [values for values, _ in needs]
        for need in _requirements(session, row):
            if need.status == "unverified" and any(
                    all(getattr(need, k) == v for k, v in values.items())
                    for values in checked):
                rules.approve(
                    session, need, reviewer=REVIEWER, seen=need.updated_at)
        done.append(f"approved: {country}: {route['name']}")
    return done


def main() -> None:
    with make_session_factory(make_engine())() as session:
        done = review(session)
        session.commit()
    print("\n".join(done) if done else "Nothing to review.")


if __name__ == "__main__":
    main()
