"""Approve, needs work, reject and edit."""

import shutil
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path

import pytest
from sqlalchemy import select

from app.data.audit import acting_as
from app.data.load.apply import apply
from app.data.load.read import read_all
from app.data.models_facts import (
    Citizenship,
    ItDomain,
    MoneyFigure,
    Note,
    NoteDestination,
    RoleTrack,
    RouteRequirement,
    VisaRoute,
)
from app.data.models_ops import AuditLog
from app.data.models_reference import Destination, Source
from app.review.rules import (
    RuleError,
    StaleRecord,
    add as add_record,
    approve,
    default_review_due,
    edit,
    find_or_add_source,
    needs_work,
    reject,
)

FIXTURES = Path(__file__).parents[1] / "data" / "fixtures" / "baseline"
TODAY = datetime.now(timezone.utc).date()


@pytest.fixture
def web_source(session):
    source = find_or_add_source(
        session, "https://example.org/rules", "Owner", "government"
    )
    session.commit()
    return source.source_id


@pytest.fixture
def add(session, reference, web_source):
    """Save one record; keyword arguments override the defaults."""

    def make(model, **changes):
        destination = dict(destination_id=reference["destination_id"])
        own = {
            MoneyFigure: dict(
                **destination,
                household_profile_id=reference["household_profile_id"],
                measure="savings", low=Decimal("1"), high=Decimal("2"),
                unit="per_month", currency="INR", as_of=TODAY,
            ),
            Note: dict(topic="safety", text="text", states_visa_rule=False),
            ItDomain: dict(**destination, name="domain", list_order=1),
            RoleTrack: dict(name="role", role_group="group"),
            VisaRoute: dict(**destination, route_type="work", name="route"),
            Citizenship: dict(**destination),
        }[model]
        row = model(**{
            **dict(record_key=model.__tablename__, origin_country_code="IN",
                   source_id=web_source, source_locator="p1"),
            **own, **changes,
        })
        session.add(row)
        session.commit()
        return row

    return make


def by(row, reviewer="asha"):
    return dict(reviewer=reviewer, seen=row.updated_at)


def checked(row):
    return (row.checked_on, row.checked_by, row.review_due)


# 1
def test_approve_with_a_web_source_sets_the_review_fields(session, add):
    row = add(MoneyFigure, review_comment="old comment")
    approve(session, row, **by(row))
    session.commit()
    assert row.status == "verified"
    assert checked(row) == (TODAY, "asha", default_review_due(row))
    assert row.review_comment is None
    assert row.updated_by == "asha"


def test_approve_with_the_pdf_source_is_refused(session, add, reference):
    row = add(MoneyFigure, source_id=reference["source_id"])  # link is "link"
    with pytest.raises(RuleError, match="web address"):
        approve(session, row, **by(row))
    session.commit()
    assert (row.status, checked(row)) == ("unverified", (None, None, None))


# 2
def test_approve_note_without_visa_mark_is_refused(session, add):
    row = add(Note, states_visa_rule=None)
    with pytest.raises(RuleError, match="visa rule"):
        approve(session, row, **by(row))
    assert row.status == "unverified"


# 3
@pytest.mark.parametrize(
    "model, expected",
    [
        (VisaRoute, date(2027, 2, 15)),
        (RouteRequirement, date(2027, 2, 15)),
        (Citizenship, date(2027, 2, 15)),
        (MoneyFigure, date(2027, 6, 1)),
        (Note, date(2028, 1, 15)),
        (ItDomain, date(2028, 1, 15)),
        (RoleTrack, date(2028, 1, 15)),
    ],
    ids=lambda value: getattr(value, "__tablename__", ""),
)
def test_default_review_date(model, expected):
    row = model(as_of=date(2026, 6, 1))
    assert default_review_due(row, date(2027, 1, 15)) == expected


def test_a_month_after_31_january_is_the_end_of_february():
    assert default_review_due(VisaRoute(), date(2027, 1, 31)) == date(2027, 2, 28)
    assert default_review_due(VisaRoute(), date(2028, 1, 31)) == date(2028, 2, 29)


# 4
def test_old_money_figure_needs_a_later_review_date(session, add):
    row = add(MoneyFigure, as_of=TODAY - timedelta(days=500))
    with pytest.raises(RuleError, match="after today"):
        approve(session, row, **by(row))
    approve(session, row, **by(row), review_due=TODAY + timedelta(days=30))
    assert row.status == "verified"


def test_money_figure_without_source_date_is_refused(session, add):
    row = add(MoneyFigure, as_of=None)
    with pytest.raises(RuleError, match="source date"):
        approve(session, row, **by(row), review_due=TODAY + timedelta(days=30))


# 5
@pytest.mark.parametrize("action", [needs_work, reject])
def test_blank_reason_is_refused(session, add, action):
    row = add(Note)
    with pytest.raises(RuleError, match="reason"):
        action(session, row, **by(row), reason="  ")
    assert row.status == "unverified"


def test_needs_work_keeps_the_checked_fields_and_reject_clears_them(session, add):
    row = add(Note)
    approve(session, row, **by(row))
    before = checked(row)
    needs_work(session, row, **by(row), reason="check again")
    assert (row.status, row.review_comment) == ("under_review", "check again")
    assert checked(row) == before
    reject(session, row, **by(row), reason="wrong")
    assert (row.status, row.review_comment) == ("rejected", "wrong")
    assert checked(row) == (None, None, None)


@pytest.mark.parametrize("action", [approve, needs_work, reject])
def test_rejected_record_can_only_be_edited(session, add, action):
    row = add(Note)
    reject(session, row, **by(row), reason="wrong")
    extra = {} if action is approve else {"reason": "again"}
    with pytest.raises(RuleError, match="rejected"):
        action(session, row, **by(row), **extra)
    new = edit(session, row, **by(row),
               changes=dict(text="better", source_locator="p1"))
    assert (new.status, new.review_comment) == ("unverified", None)


# 6
def test_stale_or_superseded_record_is_refused(session, add):
    row = add(Note)
    seen = row.updated_at
    needs_work(session, row, reviewer="ravi", seen=seen, reason="hm")
    with pytest.raises(StaleRecord):
        approve(session, row, reviewer="asha", seen=seen)
    edit(session, row, **by(row), changes=dict(text="new", source_locator="p1"))
    with pytest.raises(StaleRecord):
        approve(session, row, **by(row))


# 7
def test_edit_makes_a_new_version_and_leaves_the_old_one(session, add):
    row = add(MoneyFigure)
    approve(session, row, **by(row))
    new = edit(session, row, **by(row, "ravi"),
               changes=dict(high=Decimal("5"), source_locator="p9"))
    session.commit()
    assert (new.version, new.status, new.high) == (2, "unverified", 5)
    assert (new.source_locator, new.updated_by) == ("p9", "ravi")
    assert (row.status, row.high, row.source_locator) == ("verified", 2, "p1")
    assert row.superseded_at is not None


def test_editing_a_route_copies_its_requirements(session, add):
    route = add(VisaRoute)
    requirement = RouteRequirement(
        record_key="req", origin_country_code="IN", source_id=route.source_id,
        visa_route_id=route.visa_route_id, kind="salary",
    )
    session.add(requirement)
    session.commit()
    new = edit(session, route, **by(route),
               changes=dict(name="renamed", source_locator="p2"))
    copy = session.scalars(select(RouteRequirement).where(
        RouteRequirement.visa_route_id == new.visa_route_id)).one()
    assert (copy.version, copy.status) == (2, "unverified")


def test_new_source_needs_its_date(session, add):
    row = add(ItDomain)
    source = find_or_add_source(
        session, "http://example.org/new", "Owner", "other web page"
    )
    changes = dict(source_id=source.source_id, source_locator="p2")
    with pytest.raises(RuleError, match="date"):
        edit(session, row, **by(row), changes=changes)
    new = edit(session, row, **by(row), changes={**changes, "as_of": TODAY})
    assert (new.source_id, new.as_of) == (source.source_id, TODAY)


def test_source_is_reused_by_link_and_checked(session, web_source):
    assert find_or_add_source(
        session, " https://example.org/rules ", None, None
    ).source_id == web_source
    for link, owner, kind in (
        ("ftp://example.org", "Owner", "government"),
        ("https://example.org/x", "", "government"),
        ("https://example.org/x", "Owner", "blog"),
    ):
        with pytest.raises(RuleError):
            find_or_add_source(session, link, owner, kind)
    assert len(session.scalars(select(Source)).all()) == 1  # nothing added


# 8
def test_countries_only_edit_is_kept_by_a_reload(session_factory, tmp_path):
    folder = shutil.copytree(FIXTURES, tmp_path / "baseline")

    def load():
        with session_factory() as session, acting_as("loader:test"):
            report = apply(session, read_all(folder))
            session.commit()
        return report

    load()
    with session_factory() as session:
        note = session.scalars(
            select(Note).where(Note.record_key == "note-schools")
        ).one()
        links = select(NoteDestination.destination_id)
        before = set(session.scalars(
            links.where(NoteDestination.note_id == note.note_id)))
        keep = {min(before)}
        new = edit(session, note, **by(note),
                   changes=dict(source_locator=note.source_locator or "p1"),
                   destination_ids=keep)
        session.commit()
        assert (new.version, new.status) == (2, "unverified")
        assert set(session.scalars(
            links.where(NoteDestination.note_id == new.note_id))) == keep
        assert set(session.scalars(
            links.where(NoteDestination.note_id == note.note_id))) == before

    table = load().tables["note"]
    assert ("note-schools", "edited by asha") in table.skipped
    assert table.changed == 0


# 9
@pytest.mark.parametrize(
    "model, saved, changes, message",
    [
        (MoneyFigure, {}, {"low": Decimal("3")}, "Low"),
        (MoneyFigure, {}, {"currency": "EUR"}, "INR"),
        (MoneyFigure, {}, {"unit": "per month"}, "per_month"),
        (MoneyFigure, {}, {"low": None}, "required"),
        (MoneyFigure, {}, {"high": Decimal("1.005")}, "decimal places"),
        (MoneyFigure, {}, {"high": Decimal("1e30")}, "too large"),
        (MoneyFigure, {"measure": "tax_rate", "unit": "percent", "currency": None},
         {"high": Decimal("101")}, "0 to 100"),
        (MoneyFigure, {"measure": "tax_rate", "unit": "percent", "currency": None},
         {"currency": "INR"}, "no currency"),
        (Note, {}, {"safety_score": Decimal("11")}, "0 to 10"),
        (Note, {"topic": "health"}, {"safety_score": Decimal("5")}, "safety note"),
        (Note, {}, {"text": ""}, "required"),
        (VisaRoute, {}, {"route_type": "holiday"}, "Route type"),
        (Note, {}, {"topic": "health"}, "cannot be edited"),
        (Note, {}, {}, "Nothing was changed"),
        (Note, {}, {"source_locator": " "}, "page or section"),
    ],
)
def test_bad_edit_is_refused(session, add, model, saved, changes, message):
    row = add(model, **saved)
    with pytest.raises(RuleError, match=message):
        edit(session, row, **by(row),
             changes={"source_locator": "p1", **changes})
    session.commit()
    assert session.scalars(select(model)).all() == [row]
    assert row.superseded_at is None


# 10
def test_each_action_is_logged_with_the_reviewer(session, add, monkeypatch):
    row = add(Note)
    monkeypatch.setenv("AUDIT_LOG", "on")

    def actors_since(count):
        entries = session.scalars(
            select(AuditLog).order_by(AuditLog.audit_log_id)).all()[count:]
        assert entries
        return {e.changed_by for e in entries}, len(entries) + count

    count = len(session.scalars(select(AuditLog)).all())  # from the setup
    for name, action, extra in (
        ("asha", approve, {}),
        ("ravi", needs_work, {"reason": "hm"}),
        ("meera", reject, {"reason": "no"}),
        ("john", edit, {"changes": {"text": "new", "source_locator": "p1"}}),
    ):
        action(session, row, **by(row, name), **extra)
        actors, count = actors_since(count)
        assert actors == {name}


# Task 5: adding visa records
@pytest.fixture
def new_values(session, reference, web_source):
    """Valid values for add; the reference destination is not the baseline."""
    provenance = dict(source_id=web_source, source_locator="s1", as_of=TODAY)
    destination = dict(destination_id=reference["destination_id"])

    def make(model, **changes):
        own = {
            VisaRoute: dict(**destination, route_type="work", name="Tech Pass (A)"),
            Citizenship: dict(**destination),
            RouteRequirement: dict(kind="Salary threshold", value=Decimal("10")),
        }[model]
        return {**own, **provenance, **changes}

    return make


def new_route(session, new_values):
    return add_record(session, VisaRoute, new_values(VisaRoute), reviewer="asha")


def assert_new(row, key):
    assert (row.record_key, row.version, row.status) == (key, 1, "unverified")
    assert (row.origin_country_code, row.created_by) == ("IN", "asha")


def test_add_builds_the_record_key(session, new_values):
    route = new_route(session, new_values)
    assert_new(route, "visa-in-india-tech-pass-a")
    citizenship = add_record(
        session, Citizenship, new_values(Citizenship), reviewer="asha")
    assert_new(citizenship, "citizenship-in-india")

    for number, value in ((1, "10"), (2, "20")):
        requirement = add_record(
            session, RouteRequirement,
            new_values(RouteRequirement, visa_route_id=route.visa_route_id,
                       value=Decimal(value)),
            reviewer="asha",
        )
        assert_new(
            requirement,
            f"visa-in-india-tech-pass-a-req-salary-threshold-{number}",
        )


@pytest.mark.parametrize("model", [VisaRoute, Citizenship])
def test_duplicate_is_refused_even_when_rejected(session, new_values, model):
    row = add_record(session, model, new_values(model), reviewer="asha")
    reject(session, row, **by(row), reason="wrong")
    with pytest.raises(RuleError, match="already exists"):
        add_record(session, model, new_values(model), reviewer="ravi")


def test_exact_copy_of_a_requirement_is_refused(session, new_values):
    route = new_route(session, new_values)
    values = new_values(RouteRequirement, visa_route_id=route.visa_route_id)
    add_record(session, RouteRequirement, values, reviewer="asha")
    with pytest.raises(RuleError, match="already has"):
        add_record(session, RouteRequirement, values, reviewer="asha")


def test_requirement_for_an_old_route_version_is_refused(session, new_values):
    route = new_route(session, new_values)
    edit(session, route, **by(route),
         changes=dict(name="New", source_locator="s2"))
    with pytest.raises(StaleRecord):
        add_record(
            session, RouteRequirement,
            new_values(RouteRequirement, visa_route_id=route.visa_route_id),
            reviewer="asha",
        )


@pytest.mark.parametrize("changes, message", [
    ({"source_id": None}, "web address"),
    ({"source_locator": ""}, "page or section"),
    ({"as_of": None}, "date"),
    ({"name": None}, "required"),
    ({"route_type": "holiday"}, "Route type"),
    ({"destination_id": None}, "destination"),
])
def test_incomplete_record_is_refused(session, new_values, changes, message):
    with pytest.raises(RuleError, match=message):
        add_record(session, VisaRoute, new_values(VisaRoute, **changes),
                   reviewer="asha")
    assert session.scalars(select(VisaRoute)).all() == []


def test_the_pdf_is_not_a_web_source(session, new_values, reference):
    with pytest.raises(RuleError, match="web address"):
        add_record(
            session, VisaRoute,
            new_values(VisaRoute, source_id=reference["source_id"]),
            reviewer="asha",
        )


def test_the_baseline_is_not_a_destination(session, new_values, reference):
    session.get(Destination, reference["destination_id"]).is_baseline = True
    session.commit()
    with pytest.raises(RuleError, match="baseline"):
        new_route(session, new_values)


@pytest.mark.parametrize("model", [Note, MoneyFigure, ItDomain, RoleTrack])
def test_other_tables_cannot_be_added(session, model):
    with pytest.raises(RuleError, match="cannot be added"):
        add_record(session, model, {}, reviewer="asha")
