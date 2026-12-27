"""Write checked baseline rows to the database.

Runs inside the caller's session, which already has an actor, and never commits.
"""

from dataclasses import dataclass, field

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.data.load.read import Baseline
from app.data.models_facts import (
    ItDomain,
    MoneyFigure,
    Note,
    NoteDestination,
    RoleTrack,
)
from app.data.models_reference import (
    Country,
    Destination,
    ExchangeRate,
    HouseholdProfile,
    Source,
    Term,
)
from app.data.versioning import new_version

LOADER_PREFIX = "loader:"
ORIGIN = "IN"
REVIEWED = ("verified", "under_review", "rejected")


@dataclass
class TableReport:
    added: int = 0
    changed: int = 0
    unchanged: int = 0
    skipped: list[tuple[str, str]] = field(default_factory=list)  # key, reason
    not_in_files: list[str] = field(default_factory=list)


@dataclass
class Report:
    tables: dict[str, TableReport] = field(default_factory=dict)

    def table(self, name: str) -> TableReport:
        return self.tables.setdefault(name, TableReport())

    def __str__(self) -> str:
        lines = [
            f"{'table':<20}{'added':>7}{'changed':>9}{'unchanged':>11}"
            f"{'skipped':>9}{'not in files':>14}"
        ]
        for name, t in self.tables.items():
            lines.append(
                f"{name:<20}{t.added:>7}{t.changed:>9}{t.unchanged:>11}"
                f"{len(t.skipped):>9}{len(t.not_in_files):>14}"
            )
        for name, t in self.tables.items():
            lines += [f"skipped {name} {key}: {why}" for key, why in t.skipped]
            lines += [
                f"in database but not in files: {name} {key}"
                for key in t.not_in_files
            ]
        return "\n".join(lines)


def _index(rows, key) -> dict:
    """{key(row): row}, refusing a database where two rows share a key."""
    found = {}
    for row in rows:
        if found.setdefault(key(row), row) is not row:
            raise ValueError(
                f"two rows in {row.__tablename__} match {key(row)!r}; "
                "the loader cannot tell which to use"
            )
    return found


def _edited_by_person(row) -> str | None:
    if not row.updated_by.startswith(LOADER_PREFIX):
        return f"edited by {row.updated_by}"
    return None


def _differences(row, values: dict) -> dict:
    return {k: v for k, v in values.items() if getattr(row, k) != v}


def _label(key) -> str:
    return " / ".join(map(str, key)) if isinstance(key, tuple) else str(key)


def _upsert(session, report, model, key_columns, items) -> list:
    """Reference tables: add, or update in place. Returns one row per item."""
    table = report.table(model.__tablename__)

    def key_of(row):
        return tuple(getattr(row, column) for column in key_columns)

    existing = _index(session.scalars(select(model)), key_of)
    rows, seen = [], set()
    for values in items:
        key = tuple(values[column] for column in key_columns)
        seen.add(key)
        row = existing.get(key)
        if row is None:
            row = model(**values)
            session.add(row)
            table.added += 1
        elif reason := _edited_by_person(row):
            table.skipped.append((_label(key), reason))
        elif changes := _differences(row, values):
            for column, value in changes.items():
                setattr(row, column, value)
            table.changed += 1
        else:
            table.unchanged += 1
        rows.append(row)
    table.not_in_files += [_label(k) for k in existing if k not in seen]
    session.flush()  # assigns the ids that later tables refer to
    return rows


def _links(session, note) -> dict[int, NoteDestination]:
    query = select(NoteDestination).where(NoteDestination.note_id == note.note_id)
    return {link.destination_id: link for link in session.scalars(query)}


def _set_links(session, note, destination_ids: set[int]) -> None:
    links = _links(session, note)
    for destination_id, link in links.items():
        if destination_id not in destination_ids:
            session.delete(link)
    session.add_all(
        NoteDestination(note_id=note.note_id, destination_id=destination_id)
        for destination_id in sorted(destination_ids - set(links))
    )
    session.flush()


def _load_facts(session, report, model, items) -> None:
    """items: (record_key, column values, note destination ids or None)."""
    table = report.table(model.__tablename__)
    current = _index(
        session.scalars(select(model).where(model.superseded_at.is_(None))),
        lambda row: row.record_key,
    )
    for record_key, values, named in items:
        row = current.get(record_key)
        if row is None:
            row = model(record_key=record_key, origin_country_code=ORIGIN, **values)
            session.add(row)
            session.flush()
            if named:
                _set_links(session, row, named)
            table.added += 1
            continue

        links = {} if named is None else _links(session, row)
        person = next(filter(None, map(_edited_by_person, [row, *links.values()])), None)
        if row.status in REVIEWED:
            table.skipped.append((record_key, f"status is {row.status}"))
        elif person:
            table.skipped.append((record_key, person))
        else:
            changes = _differences(row, values)
            if changes or (named is not None and named != set(links)):
                # A new version even for links alone: the old one keeps its own.
                successor = new_version(session, row, changes)
                if named is not None:
                    _set_links(session, successor, named)
                table.changed += 1
            else:
                table.unchanged += 1
    keys = {record_key for record_key, _, _ in items}
    table.not_in_files += [k for k in current if k not in keys]


def apply(session: Session, data: Baseline) -> Report:
    report = Report()

    rows = _upsert(session, report, Source, ["link"], [
        dict(link=r.link, type=r.type, owner=r.owner,
             check_frequency=r.check_frequency)
        for r in data.sources
    ])
    source_ids = {r.link: row.source_id for r, row in zip(data.sources, rows)}

    _upsert(session, report, Country, ["country_code"], [
        dict(country_code=r.country_code, name=r.name) for r in data.countries
    ])

    rows = _upsert(session, report, Destination, ["country_code", "name"], [
        dict(country_code=r.country_code, name=r.name, kind=r.kind,
             is_baseline=r.is_baseline, coverage_status=r.coverage_status,
             currency=r.currency)
        for r in data.destinations
    ])
    destination_ids = {
        r.dest_key: row.destination_id for r, row in zip(data.destinations, rows)
    }

    profile = ["earners", "adults", "children", "housing", "schooling"]
    rows = _upsert(session, report, HouseholdProfile, profile, [
        {column: getattr(r, column) for column in profile}
        for r in data.household_profiles
    ])
    profile_ids = {
        r.profile_key: row.household_profile_id
        for r, row in zip(data.household_profiles, rows)
    }

    _upsert(session, report, ExchangeRate, ["currency", "rate_date", "provider"], [
        dict(currency=r.currency, rate_date=r.rate_date, provider=r.provider,
             inr_per_unit=r.inr_per_unit, source_id=source_ids[r.source_link])
        for r in data.exchange_rates
    ])

    _upsert(session, report, Term, ["concept", "word", "destination_id"], [
        dict(concept=r.concept, word=r.word,
             destination_id=destination_ids.get(r.dest_key))
        for r in data.terms
    ])

    def sourced(r, **values):
        return dict(source_id=source_ids[r.source_link],
                    source_locator=r.source_locator, as_of=r.as_of, **values)

    _load_facts(session, report, RoleTrack, [
        (r.record_key, sourced(r, name=r.name, role_group=r.role_group), None)
        for r in data.role_tracks
    ])
    _load_facts(session, report, ItDomain, [
        (r.record_key, sourced(
            r, destination_id=destination_ids[r.dest_key], name=r.name,
            list_order=r.list_order), None)
        for r in data.it_domains
    ])
    _load_facts(session, report, MoneyFigure, [
        (r.record_key, sourced(
            r, destination_id=destination_ids[r.dest_key],
            household_profile_id=profile_ids[r.profile_key],
            measure=r.measure, low=r.low, high=r.high, unit=r.unit,
            currency=r.currency, rate_date=r.rate_date, flag=r.flag), None)
        for r in data.money_figures
    ])
    _load_facts(session, report, Note, [
        (r.record_key, sourced(
            r, destination_id=destination_ids.get(r.dest_key), topic=r.topic,
            text=r.text, safety_score=r.safety_score,
            states_visa_rule=r.states_visa_rule),
         {destination_ids[key] for key in r.named_dest_keys})
        for r in data.notes
    ])
    return report
