"""Actors, audit columns, the audit log, and who may change it."""

import os
from datetime import date, datetime, timezone

import pytest
from sqlalchemy import inspect, select, text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import ProgrammingError

from app.data.audit import NoActorError, acting_as
from app.data.models_facts import Note
from app.data.models_ops import AccessKey, AuditLog, QuestionLog
from app.data.models_reference import Country
from app.data.session import make_engine, make_session_factory


@pytest.fixture(autouse=True)
def audit_log_on(monkeypatch):
    monkeypatch.setenv("AUDIT_LOG", "on")


def values(row):
    return {a.key: getattr(row, a.key) for a in inspect(row).mapper.column_attrs}


def log_rows(session):
    return session.scalars(select(AuditLog).order_by(AuditLog.audit_log_id)).all()


# 1
def test_write_without_actor_is_refused_and_saves_nothing(session_factory):
    with session_factory() as session:
        session.add(Country(country_code="IN", name="India"))
        with pytest.raises(NoActorError):
            session.commit()
    with session_factory() as session:
        assert session.scalars(select(Country)).all() == []
        assert log_rows(session) == []


# 2
def test_insert_fills_four_columns_and_update_changes_only_two(session_factory):
    with session_factory() as session:
        with acting_as("asha"):
            country = Country(country_code="IN", name="India")
            session.add(country)
            session.commit()
        before = values(country)
        assert before["created_by"] == before["updated_by"] == "asha"
        assert before["created_at"] == before["updated_at"] is not None

        with acting_as("ravi"):
            country.name = "Bharat"
            session.commit()
        after = values(country)
        assert after["updated_by"] == "ravi"
        assert after["updated_at"] > before["updated_at"]
        changed = {key for key in after if after[key] != before[key]}
        assert changed == {"name", "updated_at", "updated_by"}


# 3
def test_status_change_writes_one_log_row(session, reference):
    note = Note(
        record_key="n", origin_country_code="IN",
        source_id=reference["source_id"], topic="safety", text="text",
    )
    session.add(note)
    session.commit()
    count = len(log_rows(session))

    # Committed, so the old values are no longer held on the object.
    with acting_as("reviewer"):
        note.status = "verified"
        note.checked_on = date(2026, 1, 1)
        note.checked_by = "reviewer"
        session.commit()

    (entry,) = log_rows(session)[count:]
    assert (entry.table_name, entry.record_id, entry.action) == (
        "note", str(note.note_id), "update",
    )
    assert entry.old_value["status"] == "unverified"
    assert entry.new_value["status"] == "verified"
    assert entry.changed_by == "reviewer"
    assert "text" not in entry.new_value  # changed columns only


# 4
def test_rolled_back_change_leaves_no_log_row(session):
    session.add(Country(country_code="IN", name="India"))
    session.flush()
    assert len(log_rows(session)) == 1
    session.rollback()
    assert log_rows(session) == []


# 5
@pytest.mark.parametrize("setting", [None, "off"])
def test_no_log_row_when_audit_log_is_off(session, monkeypatch, setting):
    if setting is None:
        monkeypatch.delenv("AUDIT_LOG")
    else:
        monkeypatch.setenv("AUDIT_LOG", setting)
    country = Country(country_code="IN", name="India")
    session.add(country)
    session.commit()
    assert log_rows(session) == []
    assert country.created_by == "test"  # the audit columns are still filled


@pytest.fixture
def app_engine(database_url, alembic):
    """The migrated PostgreSQL database, connected as gma_app."""
    url = make_url(database_url)
    if url.get_backend_name() != "postgresql":
        pytest.skip("permissions exist only in PostgreSQL")
    password = os.environ.get("GMA_APP_PASSWORD")
    if not password:
        pytest.skip("GMA_APP_PASSWORD is not set")

    alembic("upgrade", "head")
    engine = make_engine(url.set(username="gma_app", password=password))
    yield engine
    engine.dispose()


def assert_denied(engine, *statements):
    for statement in statements:
        with engine.connect() as connection:
            with pytest.raises(ProgrammingError, match="permission denied"):
                connection.execute(text(statement))


# Integration 1 and 2
def test_app_role_can_add_to_audit_log_but_not_change_it(app_engine):
    with make_session_factory(app_engine)() as session, acting_as("app"):
        assert session.scalar(text("select current_user")) == "gma_app"
        session.add(Country(country_code="IN", name="India"))
        session.commit()
        assert [e.table_name for e in log_rows(session)] == ["country"]

    assert_denied(
        app_engine,
        "UPDATE audit_log SET changed_by = 'someone else'",
        "DELETE FROM audit_log",
        "TRUNCATE audit_log",
        "UPDATE alembic_version SET version_num = '0001'",
    )


def test_app_role_cannot_delete_an_access_key(app_engine):
    with make_session_factory(app_engine)() as session, acting_as("app"):
        key = AccessKey(
            name="Asha", role="reviewer", key_hash="a" * 64,
            expires_at=datetime.now(timezone.utc),
        )
        session.add(key)
        session.commit()
        key.revoked_at = datetime.now(timezone.utc)
        session.commit()

    assert_denied(
        app_engine, "DELETE FROM access_key", "TRUNCATE access_key"
    )


def test_app_role_can_remove_a_logged_question_but_not_change_it(app_engine):
    with make_session_factory(app_engine)() as session:
        entry = QuestionLog(
            asked_at=datetime.now(timezone.utc), visitor_id="a" * 16,
            role="guest", question="Savings in Germany?", outcome="facts")
        session.add(entry)
        session.commit()  # no actor: it is outside the audit trail
        assert log_rows(session) == []
        session.delete(entry)
        session.commit()
        assert log_rows(session) == []

    assert_denied(
        app_engine,
        "UPDATE question_log SET question = 'something else'",
        "TRUNCATE question_log",
        "UPDATE answer_report SET question = 'something else'",
        "TRUNCATE answer_report",
    )
