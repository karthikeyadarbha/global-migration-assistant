"""Read the records for the portal's pages. Nothing here writes."""

from dataclasses import dataclass
from datetime import datetime, timezone
from urllib.parse import urlencode

from sqlalchemy import func, inspect, or_, select
from sqlalchemy.orm import Session

from app.data.models_facts import (
    Note,
    NoteDestination,
    RoleTrack,
    RouteRequirement,
    VisaRoute,
)
from app.data.models_ops import AuditLog
from app.data.models_reference import Destination, Source
from app.web.forms import CONTEXT, TABLES, as_text, fields, label

PAGE_SIZE = 50
STATUSES = ("unverified", "verified", "under_review", "rejected")
_MAX_ID = 2**31 - 1


def to_id(text) -> int | None:
    """An id from the address, or None if it cannot be one."""
    text = str(text or "")
    if text.isascii() and text.isdigit() and len(text) <= 10:
        value = int(text)
        return value if 0 < value <= _MAX_ID else None
    return None


@dataclass(frozen=True)
class Filters:
    """The known filters; anything else in the address is dropped."""

    type: str | None = None
    destination: int | None = None
    status: str | None = None
    overdue: bool = False
    # Where "next record" counts from, once an edit has made a higher id.
    after: int | None = None

    @classmethod
    def read(cls, params) -> "Filters":
        kind, status = params.get("type"), params.get("status")
        return cls(
            type=kind if kind in TABLES else None,
            destination=to_id(params.get("destination")),
            status=status if status in STATUSES else None,
            overdue=params.get("overdue") == "1",
            after=to_id(params.get("after")),
        )

    def query_string(self, **extra) -> str:
        values = dict(
            type=self.type, destination=self.destination, status=self.status,
            overdue="1" if self.overdue else None, after=self.after,
        )
        values.update(extra)
        text = urlencode({k: v for k, v in values.items() if v is not None})
        return f"?{text}" if text else ""


def _id_column(model):
    return inspect(model).primary_key[0]


def record_id(row) -> int:
    return inspect(row).mapper.primary_key_from_instance(row)[0]


def get(session: Session, kind: str, number: str):
    model, key = TABLES.get(kind), to_id(number)
    return session.get(model, key) if model and key else None


def _current(model, filters: Filters, *, status=True):
    """Current versions of one table that match the filters."""
    query = select(model).where(model.superseded_at.is_(None))
    if status and filters.status:
        query = query.where(model.status == filters.status)
    if filters.overdue:
        query = query.where(model.review_due < datetime.now(timezone.utc).date())
    if (destination := filters.destination) is not None:
        if model is RoleTrack:
            query = query.where(model.role_track_id.is_(None))  # has no country
        elif model is RouteRequirement:
            query = query.where(model.visa_route_id.in_(
                select(VisaRoute.visa_route_id).where(
                    VisaRoute.destination_id == destination)
            ))
        elif model is Note:
            query = query.where(or_(
                model.destination_id == destination,
                model.note_id.in_(select(NoteDestination.note_id).where(
                    NoteDestination.destination_id == destination)),
            ))
        else:
            query = query.where(model.destination_id == destination)
    return query


def _models(filters: Filters):
    return [TABLES[filters.type]] if filters.type else list(TABLES.values())


def status_counts(session: Session, filters: Filters) -> dict[str, int]:
    """Counts by status, under every filter except status itself."""
    counts = dict.fromkeys(STATUSES, 0)
    for model in _models(filters):
        matching = _current(model, filters, status=False).subquery()
        query = select(matching.c.status, func.count()).group_by(matching.c.status)
        for status, count in session.execute(query):
            counts[status] += count
    return counts


def page(session: Session, filters: Filters, number: int) -> tuple[list, int]:
    """One page of matching rows, table after table, and the total."""
    rows, total, skip = [], 0, (number - 1) * PAGE_SIZE
    for model in _models(filters):
        query = _current(model, filters)
        count = session.scalar(select(func.count()).select_from(query.subquery()))
        total += count
        if skip >= count:
            skip -= count
        elif len(rows) < PAGE_SIZE:
            query = query.order_by(_id_column(model))
            rows += session.scalars(query.offset(skip).limit(PAGE_SIZE - len(rows)))
            skip = 0
    return rows, total


def next_record(session: Session, row, filters: Filters):
    model = type(row)
    start = filters.after or record_id(row)
    query = _current(model, filters).where(
        _id_column(model) > start, _id_column(model) != record_id(row))
    return session.scalars(query.order_by(_id_column(model)).limit(1)).first()


def destinations(session: Session, *, moving_to=False) -> dict[int, str]:
    """Names by id; moving_to leaves out the baseline."""
    query = select(Destination).order_by(Destination.name)
    if moving_to:
        query = query.where(Destination.is_baseline.is_(False))
    return {d.destination_id: d.name for d in session.scalars(query)}


def named_destinations(session: Session, note: Note) -> set[int]:
    query = select(NoteDestination.destination_id).where(
        NoteDestination.note_id == note.note_id)
    return set(session.scalars(query))


def requirements(session: Session, route: VisaRoute) -> list:
    query = select(RouteRequirement).where(
        RouteRequirement.visa_route_id == route.visa_route_id,
        RouteRequirement.superseded_at.is_(None),
    ).order_by(RouteRequirement.route_requirement_id)
    return list(session.scalars(query))


def title(session: Session, row, names: dict[int, str]) -> str:
    if isinstance(row, RouteRequirement):
        route = session.get(VisaRoute, row.visa_route_id)
        return f"{names.get(route.destination_id)} · {route.name} · {row.kind}"
    if isinstance(row, RoleTrack):
        return row.name
    country = names.get(row.destination_id, "All destinations")
    if isinstance(row, Note):
        short = row.text if len(row.text) <= 80 else row.text[:80] + "…"
        return f"{country} · {row.topic} · {short}"
    for name in ("measure", "name"):
        if value := getattr(row, name, None):
            return f"{country} · {value}"
    return country


def shown_values(session: Session, row, names: dict[int, str]) -> dict[str, str]:
    """Label and text for everything a reviewer compares with the source."""
    values = {}
    if not isinstance(row, RoleTrack):
        if isinstance(row, RouteRequirement):
            route = session.get(VisaRoute, row.visa_route_id)
            values["Route"] = route.name
            values["Destination"] = names.get(route.destination_id, "")
        else:
            values["Destination"] = names.get(row.destination_id, "All destinations")
    model = type(row)
    for name in CONTEXT.get(row.__tablename__, ()):
        values[label(name)] = as_text(getattr(row, name))
    for field in fields(model):
        name = "Visa-rule mark" if field.name == "states_visa_rule" else field.label
        values[name] = as_text(getattr(row, field.name))
    if isinstance(row, Note):
        values["Countries named"] = ", ".join(sorted(
            names[i] for i in named_destinations(session, row)))
    return values


def current_version(session: Session, row):
    model = type(row)
    query = select(model).where(
        model.record_key == row.record_key, model.superseded_at.is_(None))
    return session.scalars(query).first()


def history(session: Session, row, names) -> tuple[list, list]:
    """Every version with what differs from the one before, and the log."""
    model = type(row)
    query = select(model).where(model.record_key == row.record_key)
    versions, previous = [], None
    for version in session.scalars(query.order_by(model.version)):
        values = {
            **shown_values(session, version, names),
            "Status": version.status,
            "Comment": version.review_comment or "",
            "Source": session.get(Source, version.source_id).link,
            "Source page or section": version.source_locator or "",
            "Source date": as_text(version.as_of),
        }
        differs = [] if previous is None else [
            (name, previous.get(name, ""), value)
            for name, value in values.items() if previous.get(name, "") != value
        ]
        versions.append((version, record_id(version), differs))
        previous = values
    log = select(AuditLog).where(
        AuditLog.table_name == row.__tablename__,
        AuditLog.record_id.in_([str(i) for _, i, _ in versions]),
    ).order_by(AuditLog.audit_log_id)
    return versions, list(session.scalars(log))
