"""Reference tables from docs/stage-3-data-model.md."""

from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import CheckConstraint, ForeignKey, Numeric, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.data.base import AuditColumns, Base, UTCDateTime


class Country(AuditColumns, Base):
    __tablename__ = "country"

    country_code: Mapped[str] = mapped_column(String(2), primary_key=True)
    name: Mapped[str] = mapped_column(String)


class Destination(AuditColumns, Base):
    __tablename__ = "destination"
    __table_args__ = (
        CheckConstraint("kind IN ('country', 'city')", name="kind_valid"),
        CheckConstraint(
            "coverage_status IN ('verified', 'unverified', 'not_covered')",
            name="coverage_status_valid",
        ),
    )

    destination_id: Mapped[int] = mapped_column(primary_key=True)
    country_code: Mapped[str] = mapped_column(
        String(2), ForeignKey("country.country_code")
    )
    name: Mapped[str] = mapped_column(String)
    kind: Mapped[str] = mapped_column(String(20))
    is_baseline: Mapped[bool] = mapped_column(default=False)
    # The local currency; money figures themselves are stored in INR.
    currency: Mapped[str | None] = mapped_column(String(3))
    coverage_status: Mapped[str] = mapped_column(String(20))


class Source(AuditColumns, Base):
    __tablename__ = "source"

    source_id: Mapped[int] = mapped_column(primary_key=True)
    type: Mapped[str] = mapped_column(String)
    link: Mapped[str] = mapped_column(String)
    owner: Mapped[str] = mapped_column(String)
    terms_reviewed: Mapped[date | None]
    check_frequency: Mapped[str] = mapped_column(String)
    fingerprint: Mapped[str | None] = mapped_column(String)
    last_fetched: Mapped[datetime | None] = mapped_column(UTCDateTime)


class HouseholdProfile(AuditColumns, Base):
    __tablename__ = "household_profile"

    household_profile_id: Mapped[int] = mapped_column(primary_key=True)
    earners: Mapped[int]
    adults: Mapped[int]
    children: Mapped[int]
    housing: Mapped[str] = mapped_column(String)
    schooling: Mapped[str] = mapped_column(String)


class ExchangeRate(AuditColumns, Base):
    __tablename__ = "exchange_rate"
    __table_args__ = (UniqueConstraint("currency", "rate_date", "provider"),)

    exchange_rate_id: Mapped[int] = mapped_column(primary_key=True)
    currency: Mapped[str] = mapped_column(String(3))
    rate_date: Mapped[date]
    inr_per_unit: Mapped[Decimal] = mapped_column(Numeric(18, 6))
    provider: Mapped[str] = mapped_column(String)
    source_id: Mapped[int] = mapped_column(ForeignKey("source.source_id"))


class Term(AuditColumns, Base):
    __tablename__ = "term"

    term_id: Mapped[int] = mapped_column(primary_key=True)
    destination_id: Mapped[int | None] = mapped_column(
        ForeignKey("destination.destination_id")
    )
    concept: Mapped[str] = mapped_column(String)
    word: Mapped[str] = mapped_column(String)
