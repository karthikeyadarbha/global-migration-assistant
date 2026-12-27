"""Update a fact by adding a new version, never by overwriting it."""

from datetime import datetime, timezone

from sqlalchemy import inspect, select
from sqlalchemy.orm import Session

from app.data.base import AuditColumns, FactColumns
from app.data.models_facts import (
    ItDomain,
    Note,
    NoteDestination,
    RoleTrack,
    RoleTrackItDomain,
    RouteRequirement,
    VisaRoute,
)

# A new version has not been checked yet.
_RESET = dict(
    status="unverified",
    checked_on=None,
    checked_by=None,
    review_due=None,
    superseded_at=None,
    review_comment=None,
)
_AUDIT = {"created_at", "created_by", "updated_at", "updated_by"}
_MANAGED = _AUDIT | set(_RESET) | {"record_key", "version"}


class VersioningError(ValueError):
    pass


def new_version(session: Session, row: FactColumns, changes: dict) -> FactColumns:
    """Supersede row and return its successor, with changes applied.

    Current dependants are carried over to the new version. Everything happens
    inside a savepoint; the caller commits.
    """
    if not isinstance(row, FactColumns):
        raise VersioningError(f"{type(row).__name__} is not a fact table")
    if row not in session or not inspect(row).persistent:
        raise VersioningError("the row must already be saved, in this session")
    if session.is_modified(row):
        raise VersioningError("the row has unsaved edits; pass them in changes")

    mapper = inspect(row).mapper
    keys = {attr.key for attr in mapper.column_attrs}
    managed = _MANAGED | {column.key for column in mapper.primary_key}
    if unknown := set(changes) - keys:
        raise VersioningError(f"no such column: {', '.join(sorted(unknown))}")
    if refused := set(changes) & managed:
        raise VersioningError(f"cannot be changed: {', '.join(sorted(refused))}")

    with session.begin_nested():
        # Reload and lock, so two callers cannot both version the same row.
        session.refresh(row, with_for_update=True)
        if row.superseded_at is not None:
            raise VersioningError("the row is already superseded")
        now = datetime.now(timezone.utc)
        new = _replace(session, [row], now, changes)[0]
        _copy_dependants(session, row, new, now)
    return new


def _values(row) -> dict:
    """Column values to copy: all but the primary key and audit columns."""
    mapper = inspect(row).mapper
    skip = _AUDIT | {column.key for column in mapper.primary_key}
    return {
        attr.key: getattr(row, attr.key)
        for attr in mapper.column_attrs
        if attr.key not in skip
    }


def _replace(session, rows, now, changes) -> list:
    copies = [
        type(row)(
            **{**_values(row), **changes, **_RESET, "version": row.version + 1}
        )
        for row in rows
    ]
    for row in rows:
        row.superseded_at = now
    # The old rows must stop being current before the new ones are inserted.
    session.flush()
    session.add_all(copies)
    session.flush()
    return copies


def _locked(session, query) -> list:
    query = query.with_for_update().execution_options(populate_existing=True)
    return list(session.scalars(query))


def _copy_dependants(session, old, new, now) -> None:
    if isinstance(old, VisaRoute):
        current = _locked(
            session,
            select(RouteRequirement).where(
                RouteRequirement.visa_route_id == old.visa_route_id,
                RouteRequirement.superseded_at.is_(None),
            ),
        )
        _replace(session, current, now, {"visa_route_id": new.visa_route_id})

    elif isinstance(old, Note):
        links = _locked(
            session,
            select(NoteDestination).where(NoteDestination.note_id == old.note_id),
        )
        session.add_all(
            NoteDestination(note_id=new.note_id, destination_id=link.destination_id)
            for link in links
        )
        session.flush()

    elif isinstance(old, (ItDomain, RoleTrack)):
        if isinstance(old, ItDomain):
            own, other, other_model = "it_domain_id", "role_track_id", RoleTrack
        else:
            own, other, other_model = "role_track_id", "it_domain_id", ItDomain
        # Skip links whose other end is an old version.
        links = _locked(
            session,
            select(RoleTrackItDomain)
            .join(
                other_model,
                getattr(other_model, other) == getattr(RoleTrackItDomain, other),
            )
            .where(
                getattr(RoleTrackItDomain, own) == getattr(old, own),
                other_model.superseded_at.is_(None),
            ),
        )
        session.add_all(
            RoleTrackItDomain(
                **{own: getattr(new, own), other: getattr(link, other)},
                source_id=link.source_id,
                status="unverified",
            )
            for link in links
        )
        session.flush()
