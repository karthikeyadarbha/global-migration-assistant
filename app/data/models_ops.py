"""Operational tables from docs/stage-3-data-model.md."""

from datetime import datetime

from sqlalchemy import JSON, CheckConstraint, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.data.base import AuditColumns, Base, UTCDateTime


class ChangeItem(AuditColumns, Base):
    __tablename__ = "change_item"
    __table_args__ = (CheckConstraint("tier IN (1, 2, 3)", name="tier_valid"),)

    change_item_id: Mapped[int] = mapped_column(primary_key=True)
    source_id: Mapped[int] = mapped_column(ForeignKey("source.source_id"))
    tier: Mapped[int | None]
    detected_at: Mapped[datetime] = mapped_column(UTCDateTime)
    due_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    state: Mapped[str] = mapped_column(String)
    reviewer: Mapped[str | None] = mapped_column(String)
    decision: Mapped[str | None] = mapped_column(Text)


class AuditLog(Base):
    """One change to one record. No foreign keys: it covers any table."""

    __tablename__ = "audit_log"

    audit_log_id: Mapped[int] = mapped_column(primary_key=True)
    table_name: Mapped[str] = mapped_column(String)
    record_id: Mapped[str] = mapped_column(String)
    action: Mapped[str] = mapped_column(String)
    # none_as_null: a missing value is SQL NULL, not the JSON text "null".
    old_value: Mapped[dict | None] = mapped_column(JSON(none_as_null=True))
    new_value: Mapped[dict | None] = mapped_column(JSON(none_as_null=True))
    changed_by: Mapped[str] = mapped_column(String)
    changed_at: Mapped[datetime] = mapped_column(UTCDateTime)


class AccessKey(AuditColumns, Base):
    """A personal invite key. Only its hash is stored; revoked, never deleted."""

    __tablename__ = "access_key"
    __table_args__ = (
        CheckConstraint("role IN ('reviewer', 'tester')", name="role_valid"),
    )

    access_key_id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String)
    role: Mapped[str] = mapped_column(String(20))
    key_hash: Mapped[str] = mapped_column(String(64), unique=True)
    expires_at: Mapped[datetime] = mapped_column(UTCDateTime)
    revoked_at: Mapped[datetime | None] = mapped_column(UTCDateTime)


class QuestionLog(Base):
    """One question asked. Removed after a while, so it is never audited."""

    __tablename__ = "question_log"
    audited = False

    question_log_id: Mapped[int] = mapped_column(primary_key=True)
    asked_at: Mapped[datetime] = mapped_column(UTCDateTime)
    # A random number for one browser session: not who the person is.
    visitor_id: Mapped[str] = mapped_column(String(16))
    role: Mapped[str] = mapped_column(String(20))
    question: Mapped[str] = mapped_column(Text)
    outcome: Mapped[str] = mapped_column(String(40))


class AnswerReport(Base):
    """An answer somebody said was wrong. Removed after a while, as questions are."""

    __tablename__ = "answer_report"
    audited = False

    answer_report_id: Mapped[int] = mapped_column(primary_key=True)
    reported_at: Mapped[datetime] = mapped_column(UTCDateTime)
    visitor_id: Mapped[str] = mapped_column(String(16))
    role: Mapped[str] = mapped_column(String(20))
    question: Mapped[str] = mapped_column(Text)
    shown: Mapped[str] = mapped_column(Text)
    # What the person says the answer should be; may be empty. Never a fact.
    suggested: Mapped[str] = mapped_column(Text)
