"""What was asked, kept for a short time so that bad answers can be found.

Entries are outside the audit trail: audit_log is append-only, so a copy
there could never be removed. Messages with personal details or signs of
distress are never written.
"""

from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core import context, guard
from app.data.models_ops import AnswerReport, QuestionLog

KEEP = timedelta(days=30)
NOTICE = (
    f"Questions are recorded for {KEEP.days} days to improve this beta. "
    "Please don't include names, phone numbers or ID numbers."
)


def outcome(packet: context.Packet) -> str:
    """How the question was dealt with, such as "facts" or "declined: ranking"."""
    if packet.status == "declined":
        reason = next((k for k, v in context.DECLINES.items()
                       if v[0] == packet.message), "other")
        return f"declined: {reason}"
    return packet.status


def _remove_old(session: Session, now: datetime) -> None:
    for model, when in ((QuestionLog, QuestionLog.asked_at),
                        (AnswerReport, AnswerReport.reported_at)):
        for entry in session.scalars(select(model).where(when < now - KEEP)):
            session.delete(entry)


def report(session: Session, visitor_id: str, role: str, question: str,
           shown: str, suggested: str) -> None:
    """Keep one report of a wrong answer. The caller has checked the text for
    personal details and distress, and commits."""
    now = datetime.now(timezone.utc)
    _remove_old(session, now)
    session.add(AnswerReport(
        reported_at=now, visitor_id=visitor_id, role=role, question=question,
        shown=shown, suggested=suggested))


def reports(session: Session) -> list[AnswerReport]:
    """The reports still kept, newest first."""
    since = datetime.now(timezone.utc) - KEEP
    return list(session.scalars(
        select(AnswerReport).where(AnswerReport.reported_at >= since).order_by(
            AnswerReport.reported_at.desc(), AnswerReport.answer_report_id.desc())))


def record(session: Session, visitor_id: str, role: str, question: str,
           packet: context.Packet) -> None:
    """Add one entry and remove those past their time. The caller commits."""
    now = datetime.now(timezone.utc)
    _remove_old(session, now)
    if guard.personal(question) or guard.distress(question):
        return
    session.add(QuestionLog(
        asked_at=now, visitor_id=visitor_id, role=role, question=question,
        outcome=outcome(packet)))
