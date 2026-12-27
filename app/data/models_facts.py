"""Fact and link tables from docs/stage-3-data-model.md."""

from datetime import date
from decimal import Decimal

from sqlalchemy import CheckConstraint, ForeignKey, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.data.base import AuditColumns, Base, FactColumns


class VisaRoute(FactColumns, AuditColumns, Base):
    __tablename__ = "visa_route"
    __table_args__ = (
        CheckConstraint(
            "route_type IN ('work', 'job_seeker', 'investor_talent', 'family')",
            name="route_type_valid",
        ),
    )

    visa_route_id: Mapped[int] = mapped_column(primary_key=True)
    destination_id: Mapped[int] = mapped_column(
        ForeignKey("destination.destination_id")
    )
    route_type: Mapped[str] = mapped_column(String(20))
    name: Mapped[str] = mapped_column(String)
    purpose: Mapped[str | None] = mapped_column(Text)
    criteria: Mapped[str | None] = mapped_column(Text)
    dependant_rules: Mapped[str | None] = mapped_column(Text)
    fees: Mapped[str | None] = mapped_column(Text)
    processing_time: Mapped[str | None] = mapped_column(Text)
    years_to_pr: Mapped[Decimal | None] = mapped_column(Numeric(4, 1))
    years_to_citizenship: Mapped[Decimal | None] = mapped_column(Numeric(4, 1))


class RouteRequirement(FactColumns, AuditColumns, Base):
    __tablename__ = "route_requirement"

    route_requirement_id: Mapped[int] = mapped_column(primary_key=True)
    visa_route_id: Mapped[int] = mapped_column(ForeignKey("visa_route.visa_route_id"))
    kind: Mapped[str] = mapped_column(String)
    value: Mapped[Decimal | None] = mapped_column(Numeric(18, 2))
    currency: Mapped[str | None] = mapped_column(String(3))
    period: Mapped[str | None] = mapped_column(String)


class Citizenship(FactColumns, AuditColumns, Base):
    __tablename__ = "citizenship"

    citizenship_id: Mapped[int] = mapped_column(primary_key=True)
    destination_id: Mapped[int] = mapped_column(
        ForeignKey("destination.destination_id")
    )
    years_by_route: Mapped[str | None] = mapped_column(Text)
    dual_citizenship_rule: Mapped[str | None] = mapped_column(Text)
    dependants_path: Mapped[str | None] = mapped_column(Text)
    benefits: Mapped[str | None] = mapped_column(Text)


class RoleTrack(FactColumns, AuditColumns, Base):
    __tablename__ = "role_track"

    role_track_id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String)
    role_group: Mapped[str] = mapped_column(String)
    description: Mapped[str | None] = mapped_column(Text)


class ItDomain(FactColumns, AuditColumns, Base):
    __tablename__ = "it_domain"

    it_domain_id: Mapped[int] = mapped_column(primary_key=True)
    destination_id: Mapped[int] = mapped_column(
        ForeignKey("destination.destination_id")
    )
    name: Mapped[str] = mapped_column(String)
    list_order: Mapped[int]


class MoneyFigure(FactColumns, AuditColumns, Base):
    __tablename__ = "money_figure"
    __table_args__ = (
        CheckConstraint(
            "measure IN ('gross_pay', 'tax_rate', 'take_home', 'savings', "
            "'upfront_cash', 'total_cash')",
            name="measure_valid",
        ),
    )

    money_figure_id: Mapped[int] = mapped_column(primary_key=True)
    destination_id: Mapped[int] = mapped_column(
        ForeignKey("destination.destination_id")
    )
    household_profile_id: Mapped[int] = mapped_column(
        ForeignKey("household_profile.household_profile_id")
    )
    measure: Mapped[str] = mapped_column(String(20))
    low: Mapped[Decimal] = mapped_column(Numeric(18, 2))
    high: Mapped[Decimal] = mapped_column(Numeric(18, 2))
    unit: Mapped[str] = mapped_column(String)
    currency: Mapped[str | None] = mapped_column(String(3))
    rate_date: Mapped[date | None]
    flag: Mapped[str | None] = mapped_column(Text)


class Note(FactColumns, AuditColumns, Base):
    __tablename__ = "note"

    note_id: Mapped[int] = mapped_column(primary_key=True)
    destination_id: Mapped[int | None] = mapped_column(
        ForeignKey("destination.destination_id")
    )
    topic: Mapped[str] = mapped_column(String)
    text: Mapped[str] = mapped_column(Text)
    safety_score: Mapped[Decimal | None] = mapped_column(Numeric(3, 1))
    states_visa_rule: Mapped[bool | None]


class RoleTrackItDomain(AuditColumns, Base):
    __tablename__ = "role_track_it_domain"
    __table_args__ = (
        CheckConstraint(
            "status IN ('unverified', 'verified', 'under_review')",
            name="status_valid",
        ),
    )

    role_track_id: Mapped[int] = mapped_column(
        ForeignKey("role_track.role_track_id"), primary_key=True
    )
    it_domain_id: Mapped[int] = mapped_column(
        ForeignKey("it_domain.it_domain_id"), primary_key=True
    )
    source_id: Mapped[int] = mapped_column(ForeignKey("source.source_id"))
    status: Mapped[str] = mapped_column(
        String(20), default="unverified", server_default="unverified"
    )


class NoteDestination(AuditColumns, Base):
    __tablename__ = "note_destination"

    note_id: Mapped[int] = mapped_column(
        ForeignKey("note.note_id"), primary_key=True
    )
    destination_id: Mapped[int] = mapped_column(
        ForeignKey("destination.destination_id"), primary_key=True
    )
