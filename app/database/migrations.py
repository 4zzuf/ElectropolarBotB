from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timezone

from sqlalchemy import Column, DateTime, Integer, MetaData, String, Table, inspect, insert, select
from sqlalchemy.engine import Connection, Engine

from app.database.models import Base

SCHEMA_VERSION = 2

metadata = MetaData()

schema_migrations = Table(
    "schema_migrations",
    metadata,
    Column("version", Integer, primary_key=True),
    Column("name", String(160), nullable=False),
    Column("applied_at", DateTime(timezone=True), nullable=False),
)


@dataclass(frozen=True)
class Migration:
    version: int
    name: str
    up: Callable[[Connection], None]


def run_migrations(engine: Engine) -> None:
    with engine.begin() as connection:
        schema_migrations.create(connection, checkfirst=True)
        applied = set(connection.execute(select(schema_migrations.c.version)).scalars())

    for migration in MIGRATIONS:
        if migration.version in applied:
            continue
        with engine.begin() as connection:
            migration.up(connection)
            connection.execute(
                insert(schema_migrations).values(
                    version=migration.version,
                    name=migration.name,
                    applied_at=datetime.now(timezone.utc),
                )
            )


def current_schema_version(engine: Engine) -> int:
    with engine.begin() as connection:
        schema_migrations.create(connection, checkfirst=True)
        value = connection.execute(select(schema_migrations.c.version).order_by(schema_migrations.c.version.desc())).scalar()
    return int(value or 0)


def _create_initial_schema(connection: Connection) -> None:
    Base.metadata.create_all(bind=connection)


def _add_opportunity_action_urls(connection: Connection) -> None:
    columns = {column["name"] for column in inspect(connection).get_columns("opportunities")}
    if "requirement_url" not in columns:
        connection.exec_driver_sql("ALTER TABLE opportunities ADD COLUMN requirement_url TEXT")
    if "quote_url" not in columns:
        connection.exec_driver_sql("ALTER TABLE opportunities ADD COLUMN quote_url TEXT")


MIGRATIONS: tuple[Migration, ...] = (
    Migration(1, "create_initial_schema", _create_initial_schema),
    Migration(2, "add_opportunity_action_urls", _add_opportunity_action_urls),
)
