"""new_version adds a version and leaves the old one as it was."""

from datetime import date

import pytest
from sqlalchemy import inspect, select

from app.data.audit import acting_as
from app.data.models_facts import (
    ItDomain,
    Note,
    NoteDestination,
    RoleTrack,
    RoleTrackItDomain,
    RouteRequirement,
    VisaRoute,
)
from app.data.versioning import VersioningError, new_version

REVIEWED = dict(
    status="verified",
    checked_on=date(2026, 1, 1),
    checked_by="reviewer",
    review_due=date(2026, 2, 1),
)
# The only columns that superseding a row may touch.
SUPERSEDING = {"superseded_at", "updated_at", "updated_by"}


def values(row):
    return {a.key: getattr(row, a.key) for a in inspect(row).mapper.column_attrs}


def changed(before, row):
    return {key for key, value in values(row).items() if value != before[key]}


def assert_fresh(row, version):
    """A new version: current, unverified and not yet checked."""
    assert row.version == version
    assert row.superseded_at is None
    assert row.status == "unverified"
    assert (row.checked_on, row.checked_by, row.review_due) == (None, None, None)


@pytest.fixture
def fact(reference):
    def columns(record_key):
        return dict(
            record_key=record_key, origin_country_code="IN",
            source_id=reference["source_id"], **REVIEWED,
        )

    return columns


@pytest.fixture
def route(session, reference, fact):
    """A verified route with one verified requirement."""
    route = VisaRoute(
        **fact("route"), destination_id=reference["destination_id"],
        route_type="work", name="Old name",
    )
    session.add(route)
    session.flush()
    requirement = RouteRequirement(
        **fact("requirement"), visa_route_id=route.visa_route_id,
        kind="salary", value=10,
    )
    session.add(requirement)
    session.commit()
    return route, requirement


# 6 and 8
def test_new_route_version_copies_requirements(session, route):
    old, old_requirement = route
    before = values(old)
    requirement_before = values(old_requirement)

    with acting_as("editor"):
        new = new_version(session, old, {"name": "New name"})
        session.commit()

    assert changed(before, old) == SUPERSEDING
    assert changed(requirement_before, old_requirement) == SUPERSEDING
    assert old.superseded_at is not None
    assert old_requirement.superseded_at is not None

    assert_fresh(new, version=2)
    assert (new.record_key, new.name, new.created_by) == (
        "route", "New name", "editor",
    )
    copy = session.scalars(
        select(RouteRequirement).where(
            RouteRequirement.visa_route_id == new.visa_route_id
        )
    ).one()
    assert_fresh(copy, version=2)
    assert (copy.record_key, copy.kind, copy.value) == ("requirement", "salary", 10)


# 7 and 8
def test_new_note_version_copies_countries(session, reference, fact):
    note = Note(**fact("note"), topic="safety", text="Old text")
    session.add(note)
    session.flush()
    destination = reference["destination_id"]
    session.add(NoteDestination(note_id=note.note_id, destination_id=destination))
    session.commit()
    before = values(note)

    with acting_as("editor"):
        new = new_version(session, note, {"text": "New text"})
        session.commit()

    assert changed(before, note) == SUPERSEDING
    assert_fresh(new, version=2)
    links = session.scalars(select(NoteDestination)).all()
    assert {(link.note_id, link.destination_id) for link in links} == {
        (note.note_id, destination),
        (new.note_id, destination),
    }


@pytest.fixture
def linked(session, reference, fact):
    """A role track and an IT domain with a verified link."""
    track = RoleTrack(**fact("track"), name="Analyst", role_group="Data")
    domain = ItDomain(
        **fact("domain"), destination_id=reference["destination_id"],
        name="FinTech", list_order=1,
    )
    session.add_all([track, domain])
    session.flush()
    session.add(
        RoleTrackItDomain(
            role_track_id=track.role_track_id,
            it_domain_id=domain.it_domain_id,
            source_id=reference["source_id"],
            status="verified",
        )
    )
    session.commit()
    return track, domain


def link(session, track, domain):
    return session.get(
        RoleTrackItDomain, (track.role_track_id, domain.it_domain_id)
    )


# 7 and 8
def test_new_domain_version_copies_role_links(session, linked):
    track, domain = linked
    new = new_version(session, domain, {})
    session.commit()

    assert_fresh(new, version=2)
    assert link(session, track, new).status == "unverified"
    assert link(session, track, domain).status == "verified"


def test_new_role_version_skips_superseded_domains(session, linked):
    track, domain = linked
    new_domain = new_version(session, domain, {})
    session.commit()
    new_track = new_version(session, track, {})
    session.commit()

    assert_fresh(new_track, version=2)
    assert link(session, new_track, new_domain).status == "unverified"
    assert link(session, new_track, domain) is None


def test_superseded_row_is_refused(session, route):
    old, _ = route
    new_version(session, old, {})
    session.commit()
    with pytest.raises(VersioningError, match="superseded"):
        new_version(session, old, {})


def test_rollback_undoes_the_new_version(session, route):
    old, requirement = route
    new_version(session, old, {})
    session.rollback()

    assert session.scalars(select(VisaRoute)).all() == [old]
    assert session.scalars(select(RouteRequirement)).all() == [requirement]
    assert old.superseded_at is None and requirement.superseded_at is None


def test_new_version_of_a_rejected_row_has_no_comment(session, route):
    old, old_requirement = route
    for row in (old, old_requirement):
        row.status, row.review_comment = "rejected", "wrong"
    session.commit()

    new = new_version(session, old, {})
    session.commit()

    copy = session.scalars(
        select(RouteRequirement).where(
            RouteRequirement.visa_route_id == new.visa_route_id
        )
    ).one()
    for row in (new, copy):
        assert_fresh(row, version=2)
        assert row.review_comment is None
    assert old.review_comment == old_requirement.review_comment == "wrong"
