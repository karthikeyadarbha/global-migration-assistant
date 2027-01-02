"""The AI fact-check of the newer visa routes."""

from pathlib import Path

import pytest
from sqlalchemy import select

from app.data.ai_review import DECISIONS, REVIEWER, review
from app.data.audit import acting_as
from app.data.load.apply import apply
from app.data.load.read import read_all
from app.data.models_facts import RouteRequirement, VisaRoute
from app.data.visa_routes import add_routes

BASELINE = Path(__file__).parents[2] / "data" / "baseline"


@pytest.fixture(autouse=True)
def audit_log_on(monkeypatch):
    monkeypatch.setenv("AUDIT_LOG", "on")


def current(session, model):
    return session.scalars(
        select(model).where(model.superseded_at.is_(None))).all()


def test_checked_routes_are_approved_or_held_under_the_ai_name(session_factory):
    with session_factory() as session:
        with acting_as("loader:test"):
            apply(session, read_all(BASELINE))
        add_routes(session, "test")
        done = review(session)
        session.commit()
    held = [d for d in DECISIONS.values() if isinstance(d, str)]
    assert len(done) == len(DECISIONS)
    with session_factory() as session:
        routes = current(session, VisaRoute)
        approved = [r for r in routes if r.status == "verified"]
        assert len(approved) == len(DECISIONS) - len(held)
        assert {r.checked_by for r in approved} == {REVIEWER}
        assert sorted(r.review_comment for r in routes
                      if r.status == "under_review") == sorted(held)
        # Routes outside the check are left for a person.
        assert any(r.status == "unverified" for r in routes)
        assert all(r.checked_by == REVIEWER
                   for r in current(session, RouteRequirement)
                   if r.status == "verified")
        assert review(session) == []


def test_a_record_somebody_edited_is_left_alone(session_factory):
    with session_factory() as session:
        with acting_as("loader:test"):
            apply(session, read_all(BASELINE))
        add_routes(session, "test")
        with acting_as("test"):
            row = session.scalars(select(VisaRoute).where(
                VisaRoute.name == "L-1 intracompany transfer")).one()
            row.criteria = "Changed by a person."
            session.commit()
        done = review(session)
        assert not any("L-1" in line for line in done)
