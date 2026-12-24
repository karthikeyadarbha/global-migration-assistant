"""The migration applies, matches the models, and can be undone and redone."""

from sqlalchemy import create_engine, inspect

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
