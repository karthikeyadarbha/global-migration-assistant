"""The question log: what is kept, what is left out, and for how long."""

from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import select

from app.core import context, question_log
from app.data.models_ops import AuditLog, QuestionLog


@pytest.fixture(autouse=True)
def audit_log_on(monkeypatch):
    monkeypatch.setenv("AUDIT_LOG", "on")


def entries(session):
    return session.scalars(
        select(QuestionLog).order_by(QuestionLog.question_log_id)).all()


def test_a_question_is_kept_with_its_outcome_and_not_audited(session):
    packet = context.Packet(
        "declined", message=context.DECLINES["ranking"][0])
    question_log.record(session, "v1", "guest", "Which is best?", packet)
    session.commit()
    [entry] = entries(session)
    assert (entry.visitor_id, entry.role, entry.question, entry.outcome) == (
        "v1", "guest", "Which is best?", "declined: ranking")
    assert session.scalars(select(AuditLog)).all() == []


@pytest.mark.parametrize("question", [
    "I want to end my life",
    "My number is 98765 43210, call me",
])
def test_distress_and_personal_details_are_never_written(session, question):
    question_log.record(
        session, "v1", "guest", question, context.Packet("facts"))
    session.commit()
    assert entries(session) == []


def test_entries_past_thirty_days_are_removed(session):
    now = datetime.now(timezone.utc)
    for days, text in ((31, "old"), (29, "recent")):
        session.add(QuestionLog(
            asked_at=now - timedelta(days=days), visitor_id="v1",
            role="guest", question=text, outcome="facts"))
    session.commit()
    question_log.record(
        session, "v2", "tester", "new", context.Packet("facts"))
    session.commit()
    assert [e.question for e in entries(session)] == ["recent", "new"]
