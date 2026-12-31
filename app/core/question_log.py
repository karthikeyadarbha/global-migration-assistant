"""What was asked, kept for a short time so that bad answers can be found.

Entries are outside the audit trail: audit_log is append-only, so a copy
there could never be removed. Messages with personal details or signs of
distress are never written.
"""

from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core import context, guard
from app.data.models_ops import QuestionLog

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


def record(session: Session, visitor_id: str, role: str, question: str,
           packet: context.Packet) -> None:
    """Add one entry and remove those past their time. The caller commits."""
    now = datetime.now(timezone.utc)
    old = select(QuestionLog).where(QuestionLog.asked_at < now - KEEP)
    for entry in session.scalars(old):
        session.delete(entry)
    if guard.personal(question) or guard.distress(question):
        return
    session.add(QuestionLog(
        asked_at=now, visitor_id=visitor_id, role=role, question=question,
        outcome=outcome(packet)))
