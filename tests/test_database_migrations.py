from sqlalchemy import create_engine, inspect

from app.database.migrations import SCHEMA_VERSION, current_schema_version, run_migrations


def test_run_migrations_creates_schema_and_version_table():
    engine = create_engine("sqlite:///:memory:", future=True)

    run_migrations(engine)

    inspector = inspect(engine)
    assert "opportunities" in inspector.get_table_names()
    assert "schema_migrations" in inspector.get_table_names()
    assert current_schema_version(engine) == SCHEMA_VERSION


def test_run_migrations_is_idempotent():
    engine = create_engine("sqlite:///:memory:", future=True)

    run_migrations(engine)
    run_migrations(engine)

    assert current_schema_version(engine) == SCHEMA_VERSION
