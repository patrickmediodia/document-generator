"""Runs something before each statement that reaches a library's database."""

from collections.abc import Callable, Iterable
import pathlib
import sqlite3

import pytest

type _Before = Callable[[sqlite3.Connection, str], None]


def _watched(before: _Before) -> type[sqlite3.Connection]:
    """Makes the class of a connection that tells of what it runs.

    Returns:
        The class.
    """

    class WatchedCursor(sqlite3.Cursor):
        """A cursor that tells of each statement first."""

        # The app passes tuples and lists, which is narrower than what SQLite
        # takes.
        def execute(  # type: ignore[override]
            self, sql: str, parameters: tuple[str | int, ...] = ()
        ) -> sqlite3.Cursor:
            before(self.connection, sql)
            return super().execute(sql, parameters)

        def executemany(  # type: ignore[override]
            self, sql: str, parameters: Iterable[tuple[str | int, ...]]
        ) -> sqlite3.Cursor:
            before(self.connection, sql)
            return super().executemany(sql, parameters)

    class Watched(sqlite3.Connection):
        """A connection that tells of each statement first.

        `execute` of a connection does not go through `cursor`, so both are
        watched, and neither tells of a statement twice.
        """

        def cursor(  # type: ignore[override]
            self, factory: type[sqlite3.Cursor] | None = None
        ) -> sqlite3.Cursor:
            return super().cursor(factory or WatchedCursor)

        def execute(  # type: ignore[override]
            self, sql: str, parameters: tuple[str | int, ...] = ()
        ) -> sqlite3.Cursor:
            before(self, sql)
            return super().execute(sql, parameters)

        def executemany(  # type: ignore[override]
            self, sql: str, parameters: Iterable[tuple[str | int, ...]]
        ) -> sqlite3.Cursor:
            before(self, sql)
            return super().executemany(sql, parameters)

        def commit(self) -> None:
            if self.in_transaction:
                before(self, "COMMIT")
            super().commit()

    return Watched


def before_each(patch: pytest.MonkeyPatch, before: _Before) -> None:
    """Calls a function before every statement of every database file.

    That includes the statements of a cursor, which is how SQLAlchemy runs
    them, and each saving, which it does without a statement.

    Args:
        patch: Undoes this.
        before: Takes the connection and the statement, which is "COMMIT" for
            a saving. What it raises is raised in place of the statement.
    """
    real_connect = sqlite3.connect
    watched = _watched(before)

    def connect(
        database: str | pathlib.Path,
        *,
        timeout: float = 5.0,
        uri: bool = False,
        isolation_level: str | None = "",
        autocommit: int = sqlite3.LEGACY_TRANSACTION_CONTROL,
    ) -> sqlite3.Connection:
        # The stubs know neither the values that SQLite takes nor the old
        # transaction control.
        return real_connect(  # type: ignore[call-overload, no-any-return]
            database,
            timeout=timeout,
            uri=uri,
            isolation_level=isolation_level,
            autocommit=autocommit,
            factory=sqlite3.Connection if database == ":memory:" else watched,
        )

    patch.setattr(sqlite3, "connect", connect)
