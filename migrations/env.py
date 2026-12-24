"""Alembic environment. Connects with MIGRATION_DATABASE_URL (schema owner)."""

import os
from logging.config import fileConfig

from alembic import context
from sqlalchemy import create_engine, pool

from app.data import models_facts, models_ops, models_reference  # noqa: F401
from app.data.base import Base, UTCDateTime

config = context.config
if config.config_file_name is not None:
    fileConfig(config.config_file_name, disable_existing_loggers=False)


def render_item(type_, obj, autogen_context):
    # Keep migrations independent of application code.
    if type_ == "type" and isinstance(obj, UTCDateTime):
        return "sa.DateTime(timezone=True)"
    return False


def run(**kwargs):
    context.configure(
        target_metadata=Base.metadata, render_item=render_item, **kwargs
    )
    with context.begin_transaction():
        context.run_migrations()


url = os.environ.get("MIGRATION_DATABASE_URL")
if not url:
    raise RuntimeError("Set MIGRATION_DATABASE_URL before running Alembic.")

if context.is_offline_mode():
    run(url=url, literal_binds=True, render_as_batch=url.startswith("sqlite"))
else:
    # Not session.make_engine: with SQLite foreign keys on, rebuilding a table
    # in batch mode can delete or reject the rows that refer to it.
    engine = create_engine(url, poolclass=pool.NullPool)
    with engine.connect() as connection:
        run(
            connection=connection,
            render_as_batch=connection.dialect.name == "sqlite",
        )
