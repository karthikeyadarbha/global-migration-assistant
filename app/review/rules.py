"""The only way a fact changes status, or is changed by a reviewer.

Every action takes the row and "seen", the row's updated_at as the reviewer
saw it. Each records the reviewer's name, flushes, and leaves the commit to
the caller. RuleError messages are written to be shown to the reviewer.
"""

import calendar
import re
import unicodedata
from datetime import date, datetime, timezone
from decimal import Decimal

from sqlalchemy import Integer, Numeric, inspect, select
from sqlalchemy.orm import Session

from app.data.audit import acting_as
from app.data.base import FactColumns
from app.data.load.read import MEASURE_UNITS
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
from app.data.models_reference import Destination, Source
from app.data.versioning import new_version

EDITABLE = {
    MoneyFigure: ("low", "high", "unit", "currency", "rate_date", "flag"),
    Note: ("text", "safety_score", "states_visa_rule"),
    ItDomain: ("name", "list_order"),
    RoleTrack: ("name", "role_group", "description"),
    VisaRoute: (
        "route_type", "name", "purpose", "criteria", "dependant_rules", "fees",
        "processing_time", "years_to_pr", "years_to_citizenship",
    ),
    RouteRequirement: ("kind", "value", "currency", "period"),
    Citizenship: (
        "years_by_route", "dual_citizenship_rule", "dependants_path", "benefits",
    ),
}
PROVENANCE = ("source_id", "source_locator", "as_of")
ADDABLE = (VisaRoute, RouteRequirement, Citizenship)
ORIGIN = "IN"
SOURCE_TYPES = ("government", "other web page")
ROUTE_TYPES = ("work", "job_seeker", "investor_talent", "family")
# Visa facts change quickly; everything else is looked at once a year.
_MONTHLY = (VisaRoute, RouteRequirement, Citizenship)


class RuleError(ValueError):
    pass


class StaleRecord(Exception):
    """The record changed after the reviewer opened it."""


def is_web_link(link: str) -> bool:
    return link.lower().startswith(("http://", "https://"))


def _today() -> date:
    return datetime.now(timezone.utc).date()


def _add_months(day: date, months: int) -> date:
    """The same day months later, or the last day of a shorter month."""
    year, month = divmod(day.year * 12 + day.month - 1 + months, 12)
    month += 1
    return date(year, month, min(day.day, calendar.monthrange(year, month)[1]))


def default_review_due(row: FactColumns, today: date | None = None) -> date:
    today = today or _today()
    if isinstance(row, _MONTHLY):
        return _add_months(today, 1)
    if isinstance(row, MoneyFigure):
        if row.as_of is None:
            raise RuleError(
                "This money figure has no source date. Edit it and add one first."
            )
        return _add_months(row.as_of, 12)
    return _add_months(today, 12)


def _current(session: Session, row: FactColumns, seen: datetime) -> None:
    """Reload and lock the row, and refuse if it is not what the reviewer saw."""
    if type(row) not in EDITABLE:
        raise RuleError("This is not a record that can be reviewed.")
    session.refresh(row, with_for_update=True)
    if row.superseded_at is not None or row.updated_at != seen:
        raise StaleRecord("This record changed after you opened it. Reload it.")


def _not_rejected(row: FactColumns) -> None:
    if row.status == "rejected":
        raise RuleError("This record is rejected. Edit it to start a new version.")


def _reason(reason: str | None) -> str:
    if not reason or not reason.strip():
        raise RuleError("Write a reason.")
    return reason.strip()


def approve(
    session: Session,
    row: FactColumns,
    *,
    reviewer: str,
    seen: datetime,
    review_due: date | None = None,
) -> None:
    with acting_as(reviewer):
        _current(session, row, seen)
        _not_rejected(row)
        if not is_web_link(session.get(Source, row.source_id).link):
            raise RuleError(
                "The source is not a web address. Edit the record and give one."
            )
        if isinstance(row, Note) and row.states_visa_rule is None:
            raise RuleError("Edit the note and say whether it states a visa rule.")
        default = default_review_due(row)  # also refuses an undated money figure
        review_due = review_due or default
        if review_due <= _today():
            raise RuleError(
                f"The next review date ({review_due}) must be after today."
            )
        row.status = "verified"
        row.checked_on = _today()
        row.checked_by = reviewer
        row.review_due = review_due
        row.review_comment = None
        session.flush()


def needs_work(
    session: Session,
    row: FactColumns,
    *,
    reviewer: str,
    seen: datetime,
    reason: str,
) -> None:
    with acting_as(reviewer):
        _current(session, row, seen)
        _not_rejected(row)
        # The checked fields stay: they show the record was verified before.
        row.review_comment = _reason(reason)
        row.status = "under_review"
        session.flush()


def reject(
    session: Session,
    row: FactColumns,
    *,
    reviewer: str,
    seen: datetime,
    reason: str,
) -> None:
    with acting_as(reviewer):
        _current(session, row, seen)
        _not_rejected(row)
        row.review_comment = _reason(reason)
        row.status = "rejected"
        row.checked_on = row.checked_by = row.review_due = None
        session.flush()


def _check_fits(model, values: dict) -> None:
    """Refuse a missing or oversized value before the database has to."""
    columns = inspect(model).columns
    for name, value in values.items():
        column = columns[name]
        label = name.replace("_", " ")
        if value is None or value == "":
            if not column.nullable:
                raise RuleError(f"{label} is required.")
        elif isinstance(column.type, Numeric):
            scale = column.type.scale
            limit = Decimal(10) ** (column.type.precision - scale)
            if not Decimal(value).is_finite() or abs(value) >= limit:
                raise RuleError(f"{label} is too large.")
            if value != round(Decimal(value), scale):
                raise RuleError(f"{label} allows {scale} decimal places at most.")
        elif isinstance(column.type, Integer) and abs(value) >= 2**31:
            raise RuleError(f"{label} is too large.")
        elif (length := getattr(column.type, "length", None)) and len(value) > length:
            raise RuleError(f"{label} allows {length} characters at most.")


def _check_values(row: FactColumns, values: dict) -> None:
    """Rules about the values the new version would hold."""
    if isinstance(row, MoneyFigure):
        low, high, currency = values["low"], values["high"], values["currency"]
        if values["unit"] != MEASURE_UNITS[row.measure]:
            raise RuleError(f"The unit of this figure is {MEASURE_UNITS[row.measure]}.")
        if low > high:
            raise RuleError("Low must not be more than high.")
        if row.measure == "tax_rate":
            if low < 0 or high > 100:
                raise RuleError("A tax rate is from 0 to 100.")
            if currency is not None:
                raise RuleError("A tax rate has no currency.")
        elif currency != "INR":
            raise RuleError("Money is stored in INR.")
    elif isinstance(row, Note) and values["safety_score"] is not None:
        if row.topic != "safety":
            raise RuleError("Only a safety note has a safety score.")
        if not 0 <= values["safety_score"] <= 10:
            raise RuleError("A safety score is from 0 to 10.")
    elif isinstance(row, VisaRoute) and values["route_type"] not in ROUTE_TYPES:
        raise RuleError(f"Route type must be one of: {', '.join(ROUTE_TYPES)}.")


def _links(session: Session, note: Note) -> dict[int, NoteDestination]:
    query = select(NoteDestination).where(NoteDestination.note_id == note.note_id)
    return {link.destination_id: link for link in session.scalars(query)}


def edit(
    session: Session,
    row: FactColumns,
    *,
    reviewer: str,
    seen: datetime,
    changes: dict,
    destination_ids: set[int] | None = None,
) -> FactColumns:
    """Make a new, unverified version and return it.

    changes holds editable fields and the provenance: source_locator always,
    and as_of whenever source_id changes. destination_ids, for notes only,
    replaces the named countries.
    """
    with acting_as(reviewer):
        _current(session, row, seen)
        editable = EDITABLE[type(row)]
        if refused := set(changes) - set(editable) - set(PROVENANCE):
            raise RuleError(f"These cannot be edited: {', '.join(sorted(refused))}.")
        if not (changes.get("source_locator") or "").strip():
            raise RuleError("Say which page or section of the source this is from.")
        source_id = changes.get("source_id", row.source_id)
        if source_id != row.source_id:
            if session.get(Source, source_id) is None:
                raise RuleError("That source does not exist.")
            if changes.get("as_of") is None:
                raise RuleError("A new source needs the date it states.")

        _check_fits(type(row), changes)
        _check_values(row, {n: changes.get(n, getattr(row, n)) for n in editable})

        if destination_ids is not None:
            if not isinstance(row, Note):
                raise RuleError("Only a note names countries.")
            for destination_id in destination_ids:
                if session.get(Destination, destination_id) is None:
                    raise RuleError("That country does not exist.")

        changed = {k: v for k, v in changes.items() if getattr(row, k) != v}
        links_change = (
            destination_ids is not None
            and set(destination_ids) != set(_links(session, row))
        )
        if not (changed or links_change):
            raise RuleError("Nothing was changed.")

        new = new_version(session, row, changed)
        if links_change:
            links = _links(session, new)  # copied from the old version
            for destination_id, link in links.items():
                if destination_id not in destination_ids:
                    session.delete(link)
            session.add_all(
                NoteDestination(note_id=new.note_id, destination_id=destination_id)
                for destination_id in sorted(set(destination_ids) - set(links))
            )
        session.flush()
        return new


def find_or_add_source(
    session: Session, link: str, owner: str | None, type: str | None
) -> Source:
    """The source with this link, or a new one. The caller needs an actor."""
    link = (link or "").strip()
    if not is_web_link(link):
        raise RuleError("The source must start with http:// or https://.")
    query = select(Source).where(Source.link == link).order_by(Source.source_id)
    if source := session.scalars(query).first():
        return source
    if not (owner or "").strip():
        raise RuleError("A new source needs an owner.")
    if type not in SOURCE_TYPES:
        raise RuleError(f"A new source is one of: {', '.join(SOURCE_TYPES)}.")
    source = Source(
        link=link, owner=owner.strip(), type=type, check_frequency="monthly"
    )
    session.add(source)
    session.flush()
    return source


def _slug(text: str) -> str:
    """Lower case letters and digits, joined by hyphens."""
    plain = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    slug = re.sub(r"[^a-z0-9]+", "-", plain.lower()).strip("-")
    if not slug:
        raise RuleError(f"Use some English letters or digits in {text!r}.")
    return slug


def _requirement_key(session: Session, values: dict) -> str:
    route = session.get(VisaRoute, values.get("visa_route_id") or 0)
    if route is None:
        raise RuleError("That visa route does not exist.")
    # Locked, so two people cannot take the same number.
    session.refresh(route, with_for_update=True)
    if route.superseded_at is not None:
        raise StaleRecord("The route changed after you opened it. Reload it.")

    current = select(RouteRequirement).where(
        RouteRequirement.visa_route_id == route.visa_route_id,
        RouteRequirement.superseded_at.is_(None),
    )
    for row in session.scalars(current):
        if all(getattr(row, n) == values.get(n) for n in EDITABLE[RouteRequirement]):
            raise RuleError("This route already has that requirement.")

    prefix = f"{route.record_key}-req-{_slug(values['kind'])}-"
    keys = session.scalars(select(RouteRequirement.record_key).where(
        RouteRequirement.record_key.startswith(prefix, autoescape=True)))
    numbers = [int(k[len(prefix):]) for k in keys if k[len(prefix):].isdecimal()]
    return f"{prefix}{max(numbers, default=0) + 1}"


def _destination_key(session: Session, model, values: dict) -> str:
    destination = session.get(Destination, values.get("destination_id") or 0)
    if destination is None:
        raise RuleError("Choose a destination.")
    if destination.is_baseline:
        raise RuleError(f"{destination.name} is the baseline, not a destination.")
    parts = [destination.country_code.lower(), _slug(destination.name)]
    if model is VisaRoute:
        key = "-".join(["visa", *parts, _slug(values["name"])])
    else:
        key = "-".join(["citizenship", *parts])
    # Any version counts, rejected ones too: that record is edited instead.
    if session.scalars(select(model).where(model.record_key == key)).first():
        raise RuleError("This record already exists. Edit it instead.")
    return key


def add(session: Session, model, values: dict, *, reviewer: str) -> FactColumns:
    """A new visa route, requirement or citizenship record, unverified.

    values holds the editable fields, the provenance, and destination_id or,
    for a requirement, visa_route_id.
    """
    if model not in ADDABLE:
        raise RuleError("Records of this kind cannot be added here.")
    parent = "visa_route_id" if model is RouteRequirement else "destination_id"
    if refused := set(values) - set(EDITABLE[model]) - set(PROVENANCE) - {parent}:
        raise RuleError(f"These cannot be set: {', '.join(sorted(refused))}.")
    with acting_as(reviewer):
        source = session.get(Source, values.get("source_id") or 0)
        if source is None or not is_web_link(source.link):
            raise RuleError("Give the web address this comes from.")
        if not (values.get("source_locator") or "").strip():
            raise RuleError("Say which page or section of the source this is from.")
        if values.get("as_of") is None:
            raise RuleError("Give the date the source states.")
        own = {name: values.get(name) for name in EDITABLE[model]}
        _check_fits(model, own)
        row = model(**values, origin_country_code=ORIGIN, version=1)
        _check_values(row, own)
        row.record_key = (
            _requirement_key(session, values) if model is RouteRequirement
            else _destination_key(session, model, values)
        )
        session.add(row)
        session.flush()
        return row
