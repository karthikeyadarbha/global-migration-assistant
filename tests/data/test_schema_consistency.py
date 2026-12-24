"""The migrated schema must match the models, on SQLite and PostgreSQL.

PostgreSQL runs when TEST_POSTGRES_URL points at an empty database that the
schema owner can use, on a server that has the gma_app role.
"""

import os
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, inspect

from app.data import models_facts, models_ops, models_reference  # noqa: F401
from app.data.base import Base

ROOT = Path(__file__).resolve().parents[2]
IGNORED_TABLES = {"alembic_version"}

# A schema is described as {object: detail}, so every difference names an object.


def _columns(names):
    return ", ".join(names)


def describe_models():
    schema = {}
    for table in Base.metadata.tables.values():
        t = table.name
        schema[f"table {t}"] = "present"
        for column in table.columns:
            null = "nullable" if column.nullable else "not null"
            schema[f"column {t}.{column.name}"] = null

        pk = table.primary_key
        schema[f"primary key of {t}"] = (
            f"{pk.name} ({_columns(c.name for c in pk.columns)})"
        )
        for fk in table.foreign_key_constraints:
            local = _columns(c.name for c in fk.columns)
            target = _columns(e.column.name for e in fk.elements)
            schema[f"foreign key {t}({local})"] = (
                f"{fk.name} -> {fk.referred_table.name}({target})"
            )
        for constraint in table.constraints:
            kind = constraint.__visit_name__
            if kind == "unique_constraint":
                cols = _columns(c.name for c in constraint.columns)
                schema[f"unique constraint {t}({cols})"] = str(constraint.name)
            elif kind in ("check_constraint", "table_or_column_check_constraint"):
                schema[f"check constraint {t}.{constraint.name}"] = "present"
        for index in table.indexes:
            schema[f"index {t}.{index.name}"] = "present"
    return schema


def describe_database(engine):
    inspector = inspect(engine)
    schema = {}
    for t in inspector.get_table_names():
        if t in IGNORED_TABLES:
            continue
        schema[f"table {t}"] = "present"
        for column in inspector.get_columns(t):
            null = "nullable" if column["nullable"] else "not null"
            schema[f"column {t}.{column['name']}"] = null

        pk = inspector.get_pk_constraint(t)
        schema[f"primary key of {t}"] = (
            f"{pk['name']} ({_columns(pk['constrained_columns'])})"
        )
        for fk in inspector.get_foreign_keys(t):
            local = _columns(fk["constrained_columns"])
            target = _columns(fk["referred_columns"])
            schema[f"foreign key {t}({local})"] = (
                f"{fk['name']} -> {fk['referred_table']}({target})"
            )
        for unique in inspector.get_unique_constraints(t):
            cols = _columns(unique["column_names"])
            schema[f"unique constraint {t}({cols})"] = str(unique["name"])
        for check in inspector.get_check_constraints(t):
            # By name only: PostgreSQL rewrites the SQL text.
            schema[f"check constraint {t}.{check['name']}"] = "present"
        for index in inspector.get_indexes(t):
            # PostgreSQL also lists the index behind each unique constraint.
            if "duplicates_constraint" not in index:
                schema[f"index {t}.{index['name']}"] = "present"
    return schema


def assert_same(left, right, left_name, right_name):
    problems = []
    for key in sorted(left.keys() | right.keys()):
        if key not in right:
            problems.append(f"{key}: in {left_name}, missing from {right_name}")
        elif key not in left:
            problems.append(f"{key}: in {right_name}, missing from {left_name}")
        elif left[key] != right[key]:
            problems.append(
                f"{key}: {left_name} has [{left[key]}], "
                f"{right_name} has [{right[key]}]"
            )
    if problems:
        pytest.fail("Schemas differ:\n  " + "\n  ".join(problems), pytrace=False)


def migrate_and_describe(url):
    """Upgrade an empty database to head, describe it, then empty it again."""
    engine = create_engine(url)
    try:
        existing = set(inspect(engine).get_table_names()) - IGNORED_TABLES
        if existing:
            # Never downgrade a database that somebody else filled.
            pytest.fail(
                f"{engine.url!r} is not empty: {sorted(existing)}", pytrace=False
            )
        config = Config(str(ROOT / "alembic.ini"))
        config.set_main_option("script_location", str(ROOT / "migrations"))
        with pytest.MonkeyPatch.context() as patch:
            patch.setenv("MIGRATION_DATABASE_URL", url)
            try:
                command.upgrade(config, "head")
                return describe_database(engine)
            finally:
                command.downgrade(config, "base")
    finally:
        engine.dispose()


@pytest.fixture(scope="module")
def sqlite_schema(tmp_path_factory):
    path = tmp_path_factory.mktemp("schema") / "empty.db"
    return migrate_and_describe(f"sqlite:///{path}")


@pytest.fixture(scope="module")
def postgres_schema():
    url = os.environ.get("TEST_POSTGRES_URL")
    if not url:
        pytest.skip("TEST_POSTGRES_URL is not set")
    return migrate_and_describe(url)


def test_sqlite_matches_models(sqlite_schema):
    assert_same(describe_models(), sqlite_schema, "models", "SQLite")


def test_postgres_matches_models(postgres_schema):
    assert_same(describe_models(), postgres_schema, "models", "PostgreSQL")


def test_sqlite_matches_postgres(sqlite_schema, postgres_schema):
    assert_same(sqlite_schema, postgres_schema, "SQLite", "PostgreSQL")
