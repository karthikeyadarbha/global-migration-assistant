"""Loading the baseline files into the database."""

import shutil
from decimal import Decimal
from pathlib import Path

import pytest
from sqlalchemy import func, select

from app.data.audit import acting_as
from app.data.base import Base
from app.data.load.__main__ import main
from app.data.load.apply import apply
from app.data.load.read import read_all
from app.data.models_facts import (
    ItDomain,
    MoneyFigure,
    Note,
    NoteDestination,
    RoleTrack,
)
from app.data.models_reference import Country, Destination, Source

FIXTURES = Path(__file__).parent / "fixtures" / "baseline"
FACTS = [RoleTrack, ItDomain, MoneyFigure, Note]
ADDED = dict(
    source=1, country=2, destination=2, household_profile=1, exchange_rate=1,
    term=2, role_track=1, it_domain=1, money_figure=2, note=3,
)
GROSS = "money-ta-gross"


@pytest.fixture(autouse=True)
def audit_log_on(monkeypatch):
    monkeypatch.setenv("AUDIT_LOG", "on")


@pytest.fixture
def folder(tmp_path):
    return shutil.copytree(FIXTURES, tmp_path / "baseline")


def edit(folder, name, old, new):
    path = folder / name
    text = path.read_text(encoding="utf-8")
    assert old in text, f"{old!r} is not in {name}"
    path.write_text(text.replace(old, new, 1), encoding="utf-8")


def load(session_factory, folder):
    with session_factory() as session, acting_as("loader:test"):
        report = apply(session, read_all(folder))
        session.commit()
    return report


def versions(session, model, record_key):
    query = select(model).where(model.record_key == record_key)
    return session.scalars(query.order_by(model.version)).all()


def row_counts(session_factory):
    """Rows in every table, the audit log included."""
    with session_factory() as session:
        return {
            name: session.scalar(select(func.count()).select_from(table))
            for name, table in Base.metadata.tables.items()
        }


def destination_names(session, note):
    query = (
        select(Destination.name)
        .join(NoteDestination,
              NoteDestination.destination_id == Destination.destination_id)
        .where(NoteDestination.note_id == note.note_id)
    )
    return set(session.scalars(query))


# 1
def test_first_load_adds_every_row_unverified(session_factory, folder):
    report = load(session_factory, folder)
    assert {n: t.added for n, t in report.tables.items()} == ADDED
    with session_factory() as session:
        for model in FACTS:
            for row in session.scalars(select(model)):
                assert (row.status, row.version, row.origin_country_code) == (
                    "unverified", 1, "IN",
                )
                assert row.created_by == "loader:test"
        assert session.scalar(select(func.count()).select_from(NoteDestination)) == 2


# 2
def test_second_load_adds_and_changes_nothing(session_factory, folder):
    load(session_factory, folder)
    before = row_counts(session_factory)
    report = load(session_factory, folder)
    for name, table in report.tables.items():
        assert (table.added, table.changed, table.skipped) == (0, 0, []), name
        assert table.unchanged == ADDED[name], name
    assert row_counts(session_factory) == before  # no audit rows either


# 3
def test_changed_figure_and_changed_source_make_new_versions(session_factory, folder):
    load(session_factory, folder)

    edit(folder, "money_figures.csv", "1340000", "1500000")
    assert load(session_factory, folder).tables["money_figure"].changed == 1

    with (folder / "sources.csv").open("a") as handle:
        handle.write("https://example.org/better,other,Better Owner,monthly\n")
    edit(folder, "role_tracks.csv", "example.org/report", "example.org/better")
    assert load(session_factory, folder).tables["role_track"].changed == 1

    with session_factory() as session:
        old, new = versions(session, MoneyFigure, GROSS)
        assert (old.high, new.high) == (Decimal("1340000"), Decimal("1500000"))
        assert old.superseded_at is not None and new.superseded_at is None
        assert new.version == 2

        old, new = versions(session, RoleTrack, "role-analyst")
        links = {s.source_id: s.link for s in session.scalars(select(Source))}
        assert links[old.source_id].endswith("/report")
        assert links[new.source_id].endswith("/better")


# 4
def test_changed_note_keeps_links_and_changed_list_updates_them(session_factory, folder):
    load(session_factory, folder)

    edit(folder, "notes.csv", "Made-up schooling note.", "New text.")
    load(session_factory, folder)
    with session_factory() as session:
        _, second = versions(session, Note, "note-schools")
        assert destination_names(session, second) == {"Testland", "India"}

    edit(folder, "notes.csv", "ta;hb", "ta")
    assert load(session_factory, folder).tables["note"].changed == 1
    with session_factory() as session:
        first, second, third = versions(session, Note, "note-schools")
        assert destination_names(session, third) == {"Testland"}
        # Earlier versions keep the list they had.
        assert destination_names(session, second) == {"Testland", "India"}
        assert destination_names(session, first) == {"Testland", "India"}


# 5
@pytest.mark.parametrize("status", ["verified", "under_review", "rejected"])
def test_reviewed_record_is_skipped(session_factory, folder, status):
    load(session_factory, folder)
    # Set by a loader actor, so only the status rule can protect the row.
    with session_factory() as session, acting_as("loader:test"):
        (row,) = versions(session, MoneyFigure, GROSS)
        row.status = status
        row.checked_on, row.checked_by = row.as_of, "reviewer"
        session.commit()

    edit(folder, "money_figures.csv", "1340000", "1500000")
    table = load(session_factory, folder).tables["money_figure"]
    assert table.skipped == [(GROSS, f"status is {status}")]
    assert table.changed == 0
    with session_factory() as session:
        (row,) = versions(session, MoneyFigure, GROSS)
        assert row.high == Decimal("1340000")


# 6
def test_record_edited_by_a_person_is_skipped(session_factory, folder):
    load(session_factory, folder)
    with session_factory() as session, acting_as("asha"):
        (row,) = versions(session, MoneyFigure, GROSS)
        row.flag = "checked by hand"
        session.get(Country, "XA").name = "Renamed by hand"
        session.commit()

    edit(folder, "money_figures.csv", "1340000", "1500000")
    report = load(session_factory, folder)
    assert report.tables["money_figure"].skipped == [(GROSS, "edited by asha")]
    assert report.tables["country"].skipped == [("XA", "edited by asha")]
    with session_factory() as session:
        (row,) = versions(session, MoneyFigure, GROSS)
        assert (row.flag, row.high) == ("checked by hand", Decimal("1340000"))
        assert session.get(Country, "XA").name == "Renamed by hand"


# 7
def test_row_removed_from_a_file_is_reported_and_kept(session_factory, folder):
    load(session_factory, folder)
    path = folder / "it_domains.csv"
    path.write_text(path.read_text().splitlines()[0] + "\n")

    table = load(session_factory, folder).tables["it_domain"]
    assert table.not_in_files == ["domain-ta-1"]
    with session_factory() as session:
        (row,) = versions(session, ItDomain, "domain-ta-1")
        assert row.superseded_at is None


def run_command(database_url, monkeypatch, folder, *extra):
    monkeypatch.setenv("DATABASE_URL", database_url)
    return main(["--actor", "test", "--folder", str(folder), *extra])


# 8
def test_dry_run_writes_nothing(
    session_factory, database_url, folder, monkeypatch, capsys
):
    assert run_command(database_url, monkeypatch, folder, "--dry-run") == 0
    assert "Dry run: nothing was written." in capsys.readouterr().out
    assert set(row_counts(session_factory).values()) == {0}


# 9
def test_failure_part_way_leaves_the_database_unchanged(
    session_factory, database_url, folder, monkeypatch, capsys
):
    # Without India, the first fact fails after six tables have been written.
    edit(folder, "countries.csv", "IN,India", "XC,India")
    edit(folder, "destinations.csv", ",IN,", ",XC,")
    assert run_command(database_url, monkeypatch, folder) == 1
    assert "Nothing was written." in capsys.readouterr().err
    assert set(row_counts(session_factory).values()) == {0}


def test_command_writes_and_reports(
    session_factory, database_url, folder, monkeypatch, capsys
):
    assert run_command(database_url, monkeypatch, folder) == 0
    assert "money_figure" in capsys.readouterr().out
    with session_factory() as session:
        actors = set(session.scalars(select(MoneyFigure.created_by)))
    assert actors == {"loader:test"}


def test_command_stops_on_a_bad_file(folder, capsys):
    edit(folder, "money_figures.csv", "1340000", "lots")
    assert main(["--actor", "test", "--folder", str(folder)]) == 1
    assert "money_figures.csv:2: high: bad number 'lots'" in capsys.readouterr().err
