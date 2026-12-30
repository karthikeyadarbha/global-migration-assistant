"""The command that runs the test questions, with a stand-in model."""

import json

import pytest

from app.core import context
from app.data.audit import acting_as
from app.data.models_reference import Country, Destination
from app.eval.__main__ import EXPECTED, Case, read_cases, report, run
from app.gateway.standin import StandInModel


def test_the_expected_file_covers_every_question():
    cases = read_cases(EXPECTED.read_text())
    numbers = [c.number for c in cases]
    assert numbers[:102] == [
        *range(1, 43), *range(101, 119), *range(201, 213), *range(301, 331)]
    assert len(numbers) == len(set(numbers))  # room for the owner's own
    for case in cases:
        for outcome in case.outcomes:
            assert outcome in ("facts", "not covered", "visa") or (
                outcome.removeprefix("declined: ") in context.DECLINES), case
        assert set(case.subjects) <= set(context.SUBJECTS), case
    assert cases[41].after and cases[23].places == {"Germany", "Netherlands"}


@pytest.fixture
def session(session_factory):
    with session_factory() as session, acting_as("test"):
        session.add(Country(country_code="IN", name="India"))
        session.flush()
        session.add(Destination(
            country_code="IN", name="Germany", kind="country",
            coverage_status="unverified"))
        session.commit()
        yield session


def reply(subject="visa"):
    return json.dumps({"type": "record", "subject": subject,
                       "other_place": False, "level": "", "decline": "none"})


def case(outcomes=("visa",), subjects=("visa",), places=("Germany",),
         question="Which visa routes does Germany have?"):
    return Case(1, (), question, outcomes, subjects, frozenset(places))


def test_a_result_that_matches_has_no_problems(session):
    result = run(session, StandInModel(reply()), case())
    assert result.problems == [] and result.outcome == "not covered"


def test_each_difference_is_reported(session):
    wrong = case(("facts",), ("safety",), ())
    result = run(session, StandInModel(reply()), wrong)
    assert result.problems == [
        "outcome is not covered", "subject is visa", "places are Germany"]
    text = report("stand-in", [result])
    assert "0 of 1" in text and "outcome is not covered" in text


def test_a_decline_is_named_by_its_reason(session):
    asked = case(("declined: prediction",), (), (), "Will my visa be approved?")
    result = run(session, StandInModel(reply()), asked)
    assert result.outcome == "declined: prediction" and result.problems == []
