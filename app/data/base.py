"""Declarative base and shared columns, portable across SQLite and PostgreSQL."""

from datetime import date, datetime, timezone

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    MetaData,
    String,
    Text,
    UniqueConstraint,
    event,
    text,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column
from sqlalchemy.types import TypeDecorator

NAMING_CONVENTION = {
    "ix": "ix_%(table_name)s_%(column_0_N_name)s",
    "uq": "uq_%(table_name)s_%(column_0_N_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_N_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}


class Base(DeclarativeBase):
    metadata = MetaData(naming_convention=NAMING_CONVENTION)


class UTCDateTime(TypeDecorator):
    """A timezone-aware timestamp that is always UTC in Python.

    SQLite stores no timezone, so values are converted to UTC on the way in
    and marked as UTC on the way out. Naive datetimes are rejected.
    """

    impl = DateTime(timezone=True)
    cache_ok = True

    def process_bind_param(self, value, dialect):
        if value is None:
            return None
        if value.utcoffset() is None:
            raise ValueError("naive datetime: give it a timezone")
        return value.astimezone(timezone.utc)

    def process_result_value(self, value, dialect):
        if value is None:
            return None
        if value.utcoffset() is None:
            return value.replace(tzinfo=timezone.utc)
        return value.astimezone(timezone.utc)


class AuditColumns:
    created_at: Mapped[datetime] = mapped_column(UTCDateTime)
    created_by: Mapped[str] = mapped_column(String)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime)
    updated_by: Mapped[str] = mapped_column(String)


class FactColumns:
    record_key: Mapped[str] = mapped_column(String)
    version: Mapped[int] = mapped_column(default=1, server_default=text("1"))
    origin_country_code: Mapped[str] = mapped_column(
        String(2), ForeignKey("country.country_code")
    )
    source_id: Mapped[int] = mapped_column(ForeignKey("source.source_id"))
    source_locator: Mapped[str | None] = mapped_column(String)
    as_of: Mapped[date | None]
    checked_on: Mapped[date | None]
    checked_by: Mapped[str | None] = mapped_column(String)
    review_due: Mapped[date | None]
    status: Mapped[str] = mapped_column(
        String(20), default="unverified", server_default="unverified"
    )
    superseded_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    review_comment: Mapped[str | None] = mapped_column(Text)


# Added by an event, not __table_args__, so that a model declaring its own
# __table_args__ cannot silently drop these rules.
@event.listens_for(FactColumns, "instrument_class", propagate=True)
def _add_fact_constraints(mapper, cls):
    table = mapper.local_table
    # Inheritance subclasses reuse the parent's table or lack these columns.
    if table is None or "record_key" not in table.c or getattr(table, "_fact_rules", False):
        return
    table._fact_rules = True

    current = text("superseded_at IS NULL")
    table.append_constraint(UniqueConstraint("record_key", "version"))
    table.append_constraint(
        CheckConstraint(
            "status IN ('unverified', 'verified', 'under_review', 'rejected')",
            name="status_valid",
        )
    )
    table.append_constraint(
        CheckConstraint(
            "status <> 'verified' "
            "OR (checked_on IS NOT NULL AND checked_by IS NOT NULL)",
            name="verified_is_checked",
        )
    )
    Index(
        None,
        table.c.record_key,
        unique=True,
        sqlite_where=current,
        postgresql_where=current,
    )
