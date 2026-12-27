"""Constraints on the migrated database."""

from datetime import date, datetime, timezone
from decimal import Decimal

import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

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
from app.data.models_ops import AccessKey
from app.data.models_reference import Destination

FACT_MODELS = [
    VisaRoute,
    RouteRequirement,
    Citizenship,
    RoleTrack,
    ItDomain,
    MoneyFigure,
    Note,
]


def assert_rejected(session, row, postgres_name, sqlite_message):
    """The row must be refused, and by the expected constraint."""
    session.add(row)
    with pytest.raises(IntegrityError) as error:
        session.commit()
    session.rollback()
    if session.get_bind().dialect.name == "postgresql":
        assert error.value.orig.diag.constraint_name == postgres_name
    else:
        assert sqlite_message in str(error.value.orig)


@pytest.fixture(params=FACT_MODELS, ids=lambda model: model.__tablename__)
def make_fact(request, session, reference, audit):
    """Build a valid row of one fact table; keyword arguments override it."""
    model = request.param
    common = dict(
        record_key="key", origin_country_code="IN",
        source_id=reference["source_id"], **audit,
    )
    destination = dict(destination_id=reference["destination_id"])

    def route_id():
        route = VisaRoute(
            **{**common, "record_key": "parent"},
            **destination, route_type="work", name="route",
        )
        session.add(route)
        session.commit()
        return route.visa_route_id

    own = {
        VisaRoute: lambda: dict(**destination, route_type="work", name="route"),
        RouteRequirement: lambda: dict(visa_route_id=route_id(), kind="salary"),
        Citizenship: lambda: dict(**destination),
        RoleTrack: lambda: dict(name="role", role_group="group"),
        ItDomain: lambda: dict(**destination, name="domain", list_order=1),
        MoneyFigure: lambda: dict(
            **destination,
            household_profile_id=reference["household_profile_id"],
            measure="savings", low=Decimal("1"), high=Decimal("2"), unit="month",
        ),
        Note: lambda: dict(topic="safety", text="text"),
    }[model]()

    return lambda **changes: model(**{**common, **own, **changes})


# 1
def test_unknown_country_code_is_rejected(session, reference, audit):
    row = Destination(
        country_code="ZZ", name="Nowhere", kind="country",
        coverage_status="verified", **audit,
    )
    assert_rejected(
        session, row,
        "fk_destination_country_code_country", "FOREIGN KEY constraint failed",
    )


# 2
def test_two_current_rows_with_one_record_key_are_rejected(session, make_fact):
    table = make_fact().__tablename__
    session.add(make_fact(version=1))
    session.commit()
    assert_rejected(
        session, make_fact(version=2),
        f"ix_{table}_record_key",
        f"UNIQUE constraint failed: {table}.record_key",
    )


def test_superseded_row_may_share_record_key(session, make_fact):
    session.add(make_fact(version=1, superseded_at=datetime.now(timezone.utc)))
    session.add(make_fact(version=2))
    session.commit()


# 3
def test_repeated_record_key_and_version_is_rejected(session, make_fact):
    table = make_fact().__tablename__
    old = datetime.now(timezone.utc)
    session.add(make_fact(superseded_at=old))
    session.commit()
    # Both rows are superseded, so only the unique constraint can refuse this.
    assert_rejected(
        session, make_fact(superseded_at=old),
        f"uq_{table}_record_key_version",
        f"UNIQUE constraint failed: {table}.record_key, {table}.version",
    )


# 4
@pytest.mark.parametrize(
    "review",
    [{}, {"checked_on": date(2026, 1, 1)}, {"checked_by": "reviewer"}],
    ids=["neither", "no checked_by", "no checked_on"],
)
def test_verified_without_review_is_rejected(session, make_fact, review):
    row = make_fact(status="verified", **review)
    name = f"ck_{row.__tablename__}_verified_is_checked"
    assert_rejected(session, row, name, f"CHECK constraint failed: {name}")


def test_verified_with_review_is_accepted(session, make_fact):
    session.add(
        make_fact(
            status="verified", checked_on=date(2026, 1, 1), checked_by="reviewer"
        )
    )
    session.commit()


def _note(reference, audit, **changes):
    return Note(
        record_key="note", origin_country_code="IN",
        source_id=reference["source_id"], topic="safety", text="text",
        **audit, **changes,
    )


# 5
@pytest.mark.parametrize("value", [True, False, None])
def test_note_states_visa_rule_accepts(session, reference, audit, value):
    session.add(_note(reference, audit, states_visa_rule=value))
    session.commit()
    session.expire_all()
    assert session.scalars(select(Note)).one().states_visa_rule is value


# 6
def test_duplicate_note_destination_is_rejected(session, reference, audit):
    note = _note(reference, audit)
    session.add(note)
    session.commit()
    pair = dict(
        note_id=note.note_id, destination_id=reference["destination_id"], **audit
    )
    session.add(NoteDestination(**pair))
    session.commit()
    session.expunge_all()  # so the database, not the session, refuses it
    assert_rejected(
        session, NoteDestination(**pair),
        "pk_note_destination",
        "UNIQUE constraint failed: note_destination.note_id",
    )


def test_rejected_status_with_a_comment_is_accepted(session, make_fact):
    session.add(make_fact(status="rejected", review_comment="wrong figure"))
    session.commit()


def test_unknown_status_is_rejected(session, make_fact):
    row = make_fact(status="bogus")
    name = f"ck_{row.__tablename__}_status_valid"
    assert_rejected(session, row, name, f"CHECK constraint failed: {name}")


def _key(audit, **changes):
    values = dict(
        name="Asha", role="reviewer", key_hash="a" * 64,
        expires_at=datetime.now(timezone.utc),
    )
    return AccessKey(**{**values, **audit, **changes})


def test_access_key_with_unknown_role_is_rejected(session, audit):
    assert_rejected(
        session, _key(audit, role="admin"),
        "ck_access_key_role_valid",
        "CHECK constraint failed: ck_access_key_role_valid",
    )


def test_repeated_key_hash_is_rejected(session, audit):
    session.add(_key(audit))
    session.commit()
    assert_rejected(
        session, _key(audit, name="Ravi"),
        "uq_access_key_key_hash",
        "UNIQUE constraint failed: access_key.key_hash",
    )
