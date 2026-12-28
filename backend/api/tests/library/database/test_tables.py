"""Compares the mapped classes with the tables that SQLite's text creates."""

import contextlib
import sqlite3

import sqlalchemy as sa

from app.library.database import tables
from app.library.database.sqlite import table_format


def _references(engine: sa.Engine, table: str) -> list[tuple[str, ...]]:
    """Asks SQLite itself, as reflection misses some `ON DELETE`.

    Returns:
        For each column that refers to another: that table, both columns and
        what a removal does.
    """
    with engine.connect() as connection:
        rows = connection.exec_driver_sql(f"PRAGMA foreign_key_list({table})")
        return sorted(
            (str(row.table), str(row[3]), str(row.to), str(row.on_delete))
            for row in rows
        )


def _described(engine: sa.Engine) -> dict[str, dict[str, object]]:
    """Reads what each table of a database has.

    Returns:
        For each table, its columns, keys, references, indexes and checks.
    """
    inspector = sa.inspect(engine)
    return {
        table: {
            "columns": [
                (column["name"], str(column["type"]), column["nullable"])
                for column in inspector.get_columns(table)
            ],
            "primary key": inspector.get_pk_constraint(table)[
                "constrained_columns"
            ],
            "references": _references(engine, table),
            "deferred": sorted(
                repr((key["constrained_columns"], options))
                for key in inspector.get_foreign_keys(table)
                if (options := key.get("options", {}).get("initially"))
            ),
            "indexes": sorted(
                repr(
                    (
                        index["name"],
                        index["column_names"],
                        bool(index["unique"]),
                        # The condition of a partial index.
                        str(
                            index.get("dialect_options", {}).get("sqlite_where")
                        ),
                    )
                )
                for index in inspector.get_indexes(table)
            ),
            "checks": sorted(
                " ".join(check["sqltext"].split())
                for check in inspector.get_check_constraints(table)
            ),
        }
        for table in inspector.get_table_names()
    }


def test_the_classes_describe_the_created_tables() -> None:
    """The classes and SQLite's fixed text name the same tables."""
    mapped = sa.create_engine("sqlite://")
    # A copy, because creating the tables on Postgres changes how SQLAlchemy
    # would create them again.
    classes = sa.MetaData()
    for table in tables.Base.metadata.tables.values():
        table.to_metadata(classes)
    classes.create_all(mapped)
    with contextlib.closing(sqlite3.connect(":memory:")) as connection:
        table_format.create(connection)
        created = sa.create_engine(
            "sqlite://", creator=lambda: connection, poolclass=sa.StaticPool
        )

        assert _described(mapped) == _described(created)
