"""Databases for the data tests: SQLite, and PostgreSQL if TEST_POSTGRES_URL is set.

Each test gets an empty database and leaves it empty.
"""

import os
from datetime import datetime, timezone
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, inspect

from app.data.audit import acting_as
from app.data.models_reference import Country, Destination, HouseholdProfile, Source
from app.data.session import make_engine, make_session_factory

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(params=["sqlite", "postgresql"])
def database_url(request, tmp_path):
    if request.param == "sqlite":
        url = f"sqlite:///{tmp_path / 'test.db'}"
    else:
        url = os.environ.get("TEST_POSTGRES_URL")
        if not url:
            pytest.skip("TEST_POSTGRES_URL is not set")
    engine = create_engine(url)
    try:
        existing = set(inspect(engine).get_table_names()) - {"alembic_version"}
    finally:
        engine.dispose()
    if existing:
        # Never downgrade a database that somebody else filled.
        pytest.fail(f"{engine.url!r} is not empty: {sorted(existing)}", pytrace=False)
    return url


@pytest.fixture
def alembic(database_url, monkeypatch):
    """Run an Alembic command against the test database."""
    monkeypatch.setenv("MIGRATION_DATABASE_URL", database_url)
    config = Config(str(ROOT / "alembic.ini"))
    config.set_main_option("script_location", str(ROOT / "migrations"))

    def run(name, *args):
        getattr(command, name)(config, *args)

    yield run
    run("downgrade", "base")


@pytest.fixture
def audit():
    now = datetime.now(timezone.utc)
    return dict(created_at=now, created_by="test", updated_at=now, updated_by="test")


@pytest.fixture
def session_factory(database_url, alembic):
    """Sessions on the migrated database, with no actor set."""
    alembic("upgrade", "head")
    engine = make_engine(database_url)
    yield make_session_factory(engine)
    # Release every connection before the downgrade drops the tables.
    engine.dispose()


@pytest.fixture
def session(session_factory):
    with session_factory() as session, acting_as("test"):
        yield session


@pytest.fixture
def reference(session, audit):
    """The rows that facts point to."""
    session.add(Country(country_code="IN", name="India", **audit))
    session.flush()
    destination = Destination(
        country_code="IN",
        name="India",
        kind="country",
        coverage_status="verified",
        **audit,
    )
    source = Source(
        type="api", link="link", owner="owner", check_frequency="daily", **audit
    )
    household = HouseholdProfile(
        earners=1, adults=2, children=1, housing="flat", schooling="private", **audit
    )
    session.add_all([destination, source, household])
    session.commit()
    return dict(
        destination_id=destination.destination_id,
        source_id=source.source_id,
        household_profile_id=household.household_profile_id,
    )
