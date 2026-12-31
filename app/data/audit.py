"""Who changed what: an actor context and SQLAlchemy session hooks.

The hooks see ORM flushes only. Bulk statements and raw SQL skip them, so
write through ORM objects.
"""

import os
from contextlib import contextmanager
from contextvars import ContextVar
from datetime import date, datetime, timezone
from decimal import Decimal

from sqlalchemy import and_, event, inspect, select
from sqlalchemy.orm import Session

from app.data.base import AuditColumns
from app.data.models_ops import AuditLog

_actor: ContextVar[str | None] = ContextVar("actor", default=None)
_PENDING = "audit_pending"


class NoActorError(RuntimeError):
    """A change was flushed outside "with acting_as(...)"."""


@contextmanager
def acting_as(name: str):
    if not name or not name.strip():
        raise ValueError("the actor needs a name")
    token = _actor.set(name)
    try:
        yield
    finally:
        _actor.reset(token)


def register(target) -> None:
    """Attach the hooks to a sessionmaker or Session class."""
    event.listen(target, "before_flush", _before_flush)
    event.listen(target, "after_flush", _after_flush)


def _logging_on() -> bool:
    return os.environ.get("AUDIT_LOG") == "on"


def _read_row(session: Session, obj, key) -> dict | None:
    """The row as the database holds it now, locked where that is supported."""
    mapper = inspect(obj).mapper
    query = select(mapper.local_table).where(
        and_(*(column == value for column, value in zip(mapper.primary_key, key)))
    )
    row = session.connection().execute(query.with_for_update()).mappings().first()
    return None if row is None else dict(row)


def _audited(objects) -> list:
    """A model says "audited = False" to stay out of the audit trail."""
    return [o for o in objects if getattr(o, "audited", True)]


def _before_flush(session: Session, flush_context, instances) -> None:
    new = _audited(session.new)
    deleted = _audited(session.deleted)
    modified = [
        obj
        for obj in _audited(session.dirty)
        if obj not in session.deleted
        and session.is_modified(obj, include_collections=False)
    ]
    session.info.pop(_PENDING, None)
    if not (new or modified or deleted):
        return

    actor = _actor.get()
    if actor is None:
        raise NoActorError('no actor: wrap the change in "with acting_as(name)"')

    now = datetime.now(timezone.utc)
    for obj in new:
        if isinstance(obj, AuditColumns):
            obj.created_at, obj.created_by = now, actor
            obj.updated_at, obj.updated_by = now, actor
    for obj in modified:
        if isinstance(obj, AuditColumns):
            obj.updated_at, obj.updated_by = now, actor

    if not _logging_on():
        return
    # Old values come from the database: an expired object no longer has them.
    before = []
    for action, objects in (("update", modified), ("delete", deleted)):
        for obj in objects:
            if not isinstance(obj, AuditLog):
                key = inspect(obj).identity
                before.append((action, obj, _read_row(session, obj, key)))
    session.info[_PENDING] = (actor, now, before)


def _json_value(value):
    if isinstance(value, (date, datetime)):
        return value.isoformat()
    if isinstance(value, Decimal):
        return str(value)
    return value


def _entry(obj, key, action, old, new, actor, now) -> dict:
    """One audit_log row, holding the changed columns only."""
    old, new = old or {}, new or {}
    changed = [c for c in (old or new) if old.get(c) != new.get(c)]

    def pick(row):
        return {c: _json_value(row[c]) for c in changed} if row else None

    return dict(
        table_name=inspect(obj).mapper.local_table.name,
        record_id=":".join(str(part) for part in key),
        action=action,
        old_value=pick(old),
        new_value=pick(new),
        changed_by=actor,
        changed_at=now,
    )


def _after_flush(session: Session, flush_context) -> None:
    pending = session.info.pop(_PENDING, None)
    if pending is None:
        return
    actor, now, before = pending
    entries = []

    for obj in _audited(session.new):  # primary keys are assigned by now
        if isinstance(obj, AuditLog):
            continue
        key = inspect(obj).mapper.primary_key_from_instance(obj)
        row = _read_row(session, obj, key)
        entries.append(_entry(obj, key, "insert", None, row, actor, now))

    for action, obj, old in before:
        if action == "delete":
            key, row = inspect(obj).identity, None
        else:
            key = inspect(obj).mapper.primary_key_from_instance(obj)
            row = _read_row(session, obj, key)
        if old != row:
            # The id is the one the row had before the change.
            key = inspect(obj).identity
            entries.append(_entry(obj, key, action, old, row, actor, now))

    if entries:
        # A Core insert: same transaction, and it cannot trigger these hooks.
        session.connection().execute(AuditLog.__table__.insert(), entries)
