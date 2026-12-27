"""What a tester may see."""

from dataclasses import asdict
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

import pytest

from app.core import facts
from app.core.visibility import describe
from app.data.models_facts import (
    Citizenship,
    ItDomain,
    MoneyFigure,
    Note,
    NoteDestination,
    RouteRequirement,
    VisaRoute,
)
from app.data.models_reference import Destination

TODAY = date(2027, 1, 15)
CHECKED = dict(checked_on=date(2027, 1, 1), checked_by="Meera",
               review_due=date(2027, 2, 1))
WEB, PDF = "https://example.org/x", "book.pdf"

KINDS = {
    "visa route": lambda **kw: VisaRoute(**kw),
    "visa-rule note": lambda **kw: Note(states_visa_rule=True, **kw),
    "ordinary note": lambda **kw: Note(states_visa_rule=False, **kw),
    "money figure": lambda **kw: MoneyFigure(**kw),
}
VISA_LIKE = ("visa route", "visa-rule note")


# 1
@pytest.mark.parametrize("kind", KINDS)
@pytest.mark.parametrize("status, before, visa, other", [
    ("unverified", False, None, "from PDF, not yet verified"),
    ("verified", True, "verified, checked on 2027-01-01",
     "verified, checked on 2027-01-01"),
    ("under_review", True, "being rechecked", "being rechecked"),
    ("under_review", False, None, None),
    ("rejected", False, None, None),
])
def test_every_status(kind, status, before, visa, other):
    row = KINDS[kind](status=status, **(CHECKED if before else {}))
    shown = describe(row, PDF, TODAY)
    expected = visa if kind in VISA_LIKE else other
    assert (shown.label if shown else None) == expected


@pytest.mark.parametrize("model", [RouteRequirement, Citizenship])
def test_requirement_and_citizenship_follow_the_visa_rule(model):
    assert describe(model(status="unverified"), WEB, TODAY) is None
    assert describe(model(status="verified", **CHECKED), WEB, TODAY)


def test_label_for_an_unverified_web_source():
    row = ItDomain(status="unverified")
    assert describe(row, WEB, TODAY).label == "not yet verified"


def test_verified_past_its_review_date_is_flagged():
    row = MoneyFigure(status="verified", **CHECKED)
    assert describe(row, WEB, date(2027, 2, 1)).warnings == ()
    assert describe(row, WEB, date(2027, 2, 2)).warnings == (
        "may be out of date",)


# 2
@pytest.mark.parametrize(
    "status", ["unverified", "verified", "under_review", "rejected"])
def test_unmarked_note_is_always_hidden(status):
    assert describe(Note(status=status, **CHECKED), WEB, TODAY) is None


@pytest.fixture
def places(session, reference):
    """Two destinations; the reference one stands in for a third."""
    two = [
        Destination(country_code="IN", name=name, kind="city",
                    coverage_status="unverified")
        for name in ("Alpha", "Beta")
    ]
    session.add_all(two)
    session.commit()
    return [d.destination_id for d in two]


@pytest.fixture
def add(session, reference):
    number = iter(range(1000))

    def make(model, **values):
        row = model(**{
            "record_key": f"k{next(number)}", "origin_country_code": "IN",
            "source_id": reference["source_id"], **values,
        })
        session.add(row)
        session.commit()
        return row

    return make


VERIFIED = dict(status="verified", **CHECKED)


# 3
def test_requirement_of_a_hidden_route_is_not_returned(session, places, add):
    alpha = places[0]
    hidden = add(VisaRoute, destination_id=alpha, route_type="work", name="Old")
    shown = add(VisaRoute, destination_id=alpha, route_type="work",
                name="New", **VERIFIED)
    add(RouteRequirement, visa_route_id=hidden.visa_route_id, kind="salary",
        **VERIFIED)
    add(RouteRequirement, visa_route_id=shown.visa_route_id, kind="age",
        **VERIFIED)
    add(RouteRequirement, visa_route_id=shown.visa_route_id, kind="degree")

    (route,) = facts.destination_facts(session, alpha, TODAY).routes
    assert route.name == "New"
    assert [r.kind for r in route.requirements] == ["age"]


# 4
def test_superseded_version_is_not_returned(session, places, add):
    alpha = places[0]
    common = dict(destination_id=alpha, list_order=1, record_key="same")
    add(ItDomain, name="Old", superseded_at=datetime.now(timezone.utc),
        **common)
    add(ItDomain, name="New", version=2, **common)
    domains = facts.destination_facts(session, alpha, TODAY).domains
    assert [d.name for d in domains] == ["New"]


# 5
def test_general_notes(session, places, add):
    alpha, beta = places
    note = dict(states_visa_rule=False, topic="housing")
    add(Note, text="everywhere", **note)
    named = add(Note, text="only alpha", **note)
    add(Note, text="about beta", destination_id=beta, **note)
    session.add(NoteDestination(note_id=named.note_id, destination_id=alpha))
    session.commit()

    def texts(destination_id):
        found = facts.destination_facts(session, destination_id, TODAY).notes
        return {n.text for n in found}

    assert texts(alpha) == {"everywhere", "only alpha"}
    assert texts(beta) == {"everywhere", "about beta"}


# 6
def test_no_comment_or_reviewer_name_is_returned(session, places, add):
    alpha = places[0]
    add(Note, destination_id=alpha, topic="safety", text="t",
        states_visa_rule=False, safety_score=Decimal("7"),
        review_comment="secret remark", status="under_review", **CHECKED)
    add(Citizenship, destination_id=alpha, benefits="passport", **VERIFIED)
    found = facts.destination_facts(session, alpha, TODAY)
    everything = repr(asdict(found)) + repr(facts.safety_scores(session, TODAY))
    assert "passport" in everything
    assert "secret remark" not in everything and "Meera" not in everything


def test_safety_order_is_by_score_then_name_with_blanks_last(
    session, places, add
):
    alpha, beta = places
    gamma = Destination(country_code="IN", name="Gamma", kind="city",
                        coverage_status="unverified")
    session.add(gamma)
    session.commit()
    for destination_id, score in ((beta, "9"), (gamma.destination_id, "9")):
        add(Note, destination_id=destination_id, topic="safety", text="t",
            states_visa_rule=False, safety_score=Decimal(score))
    found = facts.safety_scores(session, TODAY)
    assert [s.place.name for s in found] == ["Beta", "Gamma", "Alpha", "India"]
    assert found[-1].note is None
