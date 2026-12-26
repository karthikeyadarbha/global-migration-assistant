"""Engine and session factory. Its sessions carry the audit hooks."""

import os

from sqlalchemy import Engine, create_engine, event
from sqlalchemy.orm import Session, sessionmaker

from app.data import audit


def _prepare_sqlite_connection(dbapi_connection, connection_record):
    # The driver's own transaction handling lets releasing a savepoint commit,
    # so turn it off and let _begin_sqlite start each transaction.
    dbapi_connection.isolation_level = None
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.close()


def _begin_sqlite(connection):
    connection.exec_driver_sql("BEGIN")


def make_engine(url: str | None = None) -> Engine:
    """Build an engine for url, or for DATABASE_URL when no url is given."""
    engine = create_engine(url or os.environ["DATABASE_URL"])
    if engine.dialect.name == "sqlite":
        event.listen(engine, "connect", _prepare_sqlite_connection)
        event.listen(engine, "begin", _begin_sqlite)
    return engine


def make_session_factory(engine: Engine | None = None) -> sessionmaker[Session]:
    factory = sessionmaker(bind=engine if engine is not None else make_engine())
    audit.register(factory)
    return factory
