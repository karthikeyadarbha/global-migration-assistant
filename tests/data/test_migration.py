"""The migration applies, matches the models, and can be undone and redone."""

from sqlalchemy import create_engine, inspect, text

from app.data import models_facts, models_ops, models_reference  # noqa: F401
from app.data.base import Base


def tables(url):
    engine = create_engine(url)
    try:
        return set(inspect(engine).get_table_names()) - {"alembic_version"}
    finally:
        engine.dispose()


def test_upgrade_head_creates_every_table(database_url, alembic):
    alembic("upgrade", "head")
    assert tables(database_url) == set(Base.metadata.tables)


def test_alembic_check_reports_no_difference(alembic):
    alembic("upgrade", "head")
    alembic("check")  # raises if the models and the migration differ


def test_downgrade_then_upgrade_again(database_url, alembic):
    alembic("upgrade", "head")
    alembic("downgrade", "base")
    assert tables(database_url) == set()
    alembic("upgrade", "head")
    assert tables(database_url) == set(Base.metadata.tables)
    alembic("check")


def test_downgrade_keeps_a_rejected_row_as_under_review(database_url, alembic):
    alembic("upgrade", "head")
    stamp = "'2026-01-01 00:00:00+00', 'test'"
    engine = create_engine(database_url)
    try:
        with engine.begin() as connection:
            for statement in (
                "INSERT INTO country (country_code, name, created_at, created_by, "
                f"updated_at, updated_by) VALUES ('IN', 'India', {stamp}, {stamp})",
                "INSERT INTO source (source_id, type, link, owner, check_frequency, "
                "created_at, created_by, updated_at, updated_by) "
                f"VALUES (1, 'api', 'link', 'owner', 'daily', {stamp}, {stamp})",
                "INSERT INTO role_track (role_track_id, name, role_group, record_key, "
                "origin_country_code, source_id, status, review_comment, created_at, "
                "created_by, updated_at, updated_by) VALUES (1, 'role', 'group', "
                f"'key', 'IN', 1, 'rejected', 'why', {stamp}, {stamp})",
            ):
                connection.execute(text(statement))

        alembic("downgrade", "0005")
        with engine.begin() as connection:
            status = connection.scalar(text("SELECT status FROM role_track"))
            assert status == "under_review"
            # Empty the tables so the fixture can downgrade to base.
            for table in ("role_track", "source", "country"):
                connection.execute(text(f"DELETE FROM {table}"))
    finally:
        engine.dispose()
