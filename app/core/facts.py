"""The facts a tester may see, as plain values.

Nothing here returns a database row, a hidden record, a reviewer's name or a
reviewer's comment. Screens, and later the chat, read through this module.
"""

from dataclasses import dataclass
from datetime import date, datetime, timezone
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.visibility import describe, is_web_link
from app.data.models_facts import (
    Citizenship,
    ItDomain,
    MoneyFigure,
    Note,
    NoteDestination,
    RoleTrack,
    RouteRequirement,
    VisaRoute,
)
from app.data.models_reference import (
    Destination,
    ExchangeRate,
    HouseholdProfile,
    Source,
    Term,
)


@dataclass(frozen=True)
class Evidence:
    """Where a fact came from and how far it can be trusted."""

    label: str
    warnings: tuple[str, ...]
    link: str
    clickable: bool
    owner: str
    locator: str | None
    as_of: date | None


@dataclass(frozen=True)
class Place:
    destination_id: int
    name: str
    coverage: str


@dataclass(frozen=True)
class Money:
    measure: str
    low: Decimal
    high: Decimal
    unit: str
    currency: str | None
    flag: str | None
    household: str
    evidence: Evidence


@dataclass(frozen=True)
class Domain:
    name: str
    evidence: Evidence


@dataclass(frozen=True)
class NoteFact:
    topic: str
    text: str
    safety_score: Decimal | None
    evidence: Evidence


@dataclass(frozen=True)
class Requirement:
    kind: str
    value: Decimal | None
    currency: str | None
    period: str | None
    evidence: Evidence


@dataclass(frozen=True)
class Route:
    route_type: str
    name: str
    details: tuple[tuple[str, str], ...]  # label and text, filled ones only
    requirements: tuple[Requirement, ...]
    evidence: Evidence


@dataclass(frozen=True)
class CitizenshipFact:
    details: tuple[tuple[str, str], ...]
    evidence: Evidence


@dataclass(frozen=True)
class Role:
    name: str
    group: str
    description: str | None
    evidence: Evidence


@dataclass(frozen=True)
class DestinationFacts:
    money: tuple[Money, ...]
    baseline_name: str | None
    baseline_money: tuple[Money, ...]
    domains: tuple[Domain, ...]
    notes: tuple[NoteFact, ...]
    routes: tuple[Route, ...]
    citizenship: tuple[CitizenshipFact, ...]


@dataclass(frozen=True)
class Safety:
    place: Place
    note: NoteFact | None  # None where no score may be shown


ROUTE_DETAILS = (
    "purpose", "criteria", "dependant_rules", "fees", "processing_time",
    "years_to_pr", "years_to_citizenship",
)
CITIZENSHIP_DETAILS = (
    "years_by_route", "dual_citizenship_rule", "dependants_path", "benefits",
)
MEASURES = (
    "gross_pay", "tax_rate", "take_home", "savings", "upfront_cash", "total_cash",
)


def _today() -> date:
    return datetime.now(timezone.utc).date()


def _visible(session: Session, model, today: date, *where, order=None):
    """(row, evidence) for each current row of one table that may be shown."""
    key = order if order is not None else model.__mapper__.primary_key[0]
    query = (
        select(model, Source)
        .join(Source, Source.source_id == model.source_id)
        .where(model.superseded_at.is_(None), *where)
        .order_by(key, model.__mapper__.primary_key[0])
    )
    for row, source in session.execute(query):
        if shown := describe(row, source.link, today):
            yield row, Evidence(
                shown.label, shown.warnings, source.link,
                is_web_link(source.link), source.owner, row.source_locator,
                row.as_of,
            )


def _details(row, names) -> tuple[tuple[str, str], ...]:
    return tuple(
        (name.replace("_", " ").capitalize(), str(value))
        for name in names
        if (value := getattr(row, name)) not in (None, "")
    )


def _place(row: Destination) -> Place:
    return Place(row.destination_id, row.name, row.coverage_status)


def destinations(session: Session) -> list[Place]:
    """Places a person can move to, alphabetically; the baseline is not one."""
    query = select(Destination).where(Destination.is_baseline.is_(False))
    return [_place(d) for d in session.scalars(query.order_by(Destination.name))]


def destination(session: Session, destination_id: int) -> Place | None:
    row = session.get(Destination, destination_id)
    return None if row is None or row.is_baseline else _place(row)


def _household(profile: HouseholdProfile) -> str:
    def count(number, one, many):
        return f"{number} {one if number == 1 else many}"

    return ", ".join([
        count(profile.earners, "earner", "earners"),
        count(profile.adults, "adult", "adults"),
        count(profile.children, "child", "children"),
        profile.housing,
        profile.schooling,
    ])


def _money(session: Session, destination_id: int, today: date):
    found = [
        Money(
            row.measure, row.low, row.high, row.unit, row.currency, row.flag,
            _household(session.get(HouseholdProfile, row.household_profile_id)),
            evidence,
        )
        for row, evidence in _visible(
            session, MoneyFigure, today,
            MoneyFigure.destination_id == destination_id)
    ]
    return tuple(sorted(found, key=lambda m: MEASURES.index(m.measure)))


def _note(row: Note, evidence: Evidence) -> NoteFact:
    return NoteFact(row.topic, row.text, row.safety_score, evidence)


def _notes(session: Session, destination_id: int, today: date):
    """Notes about this place or naming it, and general ones naming nowhere."""
    naming = select(NoteDestination.note_id).where(
        NoteDestination.destination_id == destination_id)
    relevant = (
        (Note.destination_id == destination_id)
        | Note.note_id.in_(naming)
        | (Note.destination_id.is_(None)
           & Note.note_id.not_in(select(NoteDestination.note_id)))
    )
    return tuple(
        _note(row, evidence)
        for row, evidence in _visible(
            session, Note, today, relevant, order=Note.topic)
    )


def _routes(session: Session, destination_id: int, today: date):
    routes = []
    for route, evidence in _visible(
        session, VisaRoute, today, VisaRoute.destination_id == destination_id,
        order=VisaRoute.name,
    ):
        requirements = tuple(
            Requirement(r.kind, r.value, r.currency, r.period, proof)
            for r, proof in _visible(
                session, RouteRequirement, today,
                RouteRequirement.visa_route_id == route.visa_route_id)
        )
        routes.append(Route(
            route.route_type, route.name, _details(route, ROUTE_DETAILS),
            requirements, evidence,
        ))
    return tuple(routes)


def destination_facts(
    session: Session, destination_id: int, today: date | None = None
) -> DestinationFacts:
    today = today or _today()
    baseline = session.scalars(
        select(Destination).where(Destination.is_baseline.is_(True))
        .order_by(Destination.destination_id)
    ).first()
    return DestinationFacts(
        money=_money(session, destination_id, today),
        baseline_name=baseline.name if baseline else None,
        baseline_money=(
            _money(session, baseline.destination_id, today) if baseline else ()),
        domains=tuple(
            Domain(row.name, evidence)
            for row, evidence in _visible(
                session, ItDomain, today,
                ItDomain.destination_id == destination_id,
                order=ItDomain.list_order)
        ),
        notes=_notes(session, destination_id, today),
        routes=_routes(session, destination_id, today),
        citizenship=tuple(
            CitizenshipFact(_details(row, CITIZENSHIP_DETAILS), evidence)
            for row, evidence in _visible(
                session, Citizenship, today,
                Citizenship.destination_id == destination_id)
        ),
    )


def role_tracks(session: Session, today: date | None = None) -> list[Role]:
    return [
        Role(row.name, row.role_group, row.description, evidence)
        for row, evidence in _visible(
            session, RoleTrack, today or _today(), order=RoleTrack.name)
    ]


def safety_scores(session: Session, today: date | None = None) -> list[Safety]:
    """Highest score first, then by name; places with no score come last."""
    notes = {}
    for row, evidence in _visible(
        session, Note, today or _today(),
        Note.topic == "safety", Note.safety_score.is_not(None),
    ):
        notes[row.destination_id] = _note(row, evidence)  # the newest wins
    found = [
        Safety(place, notes.get(place.destination_id))
        for place in destinations(session)
    ]
    return sorted(found, key=lambda s: (
        s.note is None,
        -s.note.safety_score if s.note else 0,
        s.place.name,
    ))


def latest_rates(session: Session) -> dict[str, ExchangeRate]:
    """The newest stored rate of each currency."""
    query = select(ExchangeRate).order_by(
        ExchangeRate.currency, ExchangeRate.rate_date,
        ExchangeRate.exchange_rate_id)
    return {rate.currency: rate for rate in session.scalars(query)}


def rate_rows(session: Session, currency: str) -> list[ExchangeRate]:
    """Every stored rate of one currency published by date, oldest first."""
    query = select(ExchangeRate).where(ExchangeRate.currency == currency).order_by(
        ExchangeRate.rate_date, ExchangeRate.exchange_rate_id)
    return list(session.scalars(query))


def source_link(session: Session, source_id: int) -> str:
    return session.get(Source, source_id).link


def exchange_rates(session: Session) -> dict[str, tuple[Decimal, date]]:
    """For each currency, rupees per unit and the date, from the latest rate."""
    return {
        currency: (rate.inr_per_unit, rate.rate_date)
        for currency, rate in latest_rates(session).items()
    }


def general_notes(session: Session, today: date | None = None) -> list[NoteFact]:
    """Notes that are about no destination in particular and name none."""
    general = (Note.destination_id.is_(None)
               & Note.note_id.not_in(select(NoteDestination.note_id)))
    return [
        _note(row, evidence)
        for row, evidence in _visible(
            session, Note, today or _today(), general, order=Note.topic)
    ]


def vocabulary(session: Session) -> list[tuple[str, str, int | None]]:
    """(concept, word, destination id if the word belongs to one place)."""
    query = select(Term).order_by(Term.concept, Term.word)
    return [(t.concept, t.word, t.destination_id) for t in session.scalars(query)]
