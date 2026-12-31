"""The starting visa routes."""

from pathlib import Path

import pytest
from sqlalchemy import select

from app.core.facts import destination_facts
from app.data.audit import acting_as
from app.data.load.apply import apply
from app.data.load.read import read_all
from app.data.models_facts import RouteRequirement, VisaRoute
from app.data.models_reference import Destination
from app.data.visa_routes import ROUTES, add_routes

BASELINE = Path(__file__).parents[2] / "data" / "baseline"


@pytest.fixture(autouse=True)
def audit_log_on(monkeypatch):
    monkeypatch.setenv("AUDIT_LOG", "on")


def test_routes_are_added_unverified_once_and_hidden(session_factory):
    with session_factory() as session:
        with acting_as("loader:test"):
            apply(session, read_all(BASELINE))
        assert len(add_routes(session, "test")) == len(ROUTES)
        session.commit()

    with session_factory() as session:
        assert add_routes(session, "test") == []
        routes = session.scalars(select(VisaRoute)).all()
        needs = session.scalars(select(RouteRequirement)).all()
        assert len(routes) == len(ROUTES)
        assert len(needs) == sum(len(r[3]) for r in ROUTES)
        assert {row.status for row in [*routes, *needs]} == {"unverified"}
        # An unverified visa fact is shown to nobody.
        for destination in session.scalars(select(Destination)):
            assert destination_facts(session, destination.destination_id).routes == ()
