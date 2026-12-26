"""Runs something before each statement that reaches a library's database."""

from collections.abc import Callable, Iterable
import sqlite3

import pytest

type _Before = Callable[[sqlite3.Connection, str], None]


def before_each(patch: pytest.MonkeyPatch, before: _Before) -> None:
    """Calls a function before every statement of every database file.

    Args:
        patch: Undoes this.
        before: Takes the connection and the statement. What it raises is
            raised in place of the statement.
    """
    real_connect = sqlite3.connect

    class Watched(sqlite3.Connection):
        """A connection that tells of each statement first."""

        # The app passes tuples and generators of them, which is narrower
        # than what SQLite takes.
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

    def connect(
        database: str,
        *,
        timeout: float = 5.0,
        uri: bool = False,
        autocommit: bool = True,
    ) -> sqlite3.Connection:
        return real_connect(
            database,
            timeout=timeout,
            uri=uri,
            autocommit=autocommit,
            factory=sqlite3.Connection if database == ":memory:" else Watched,
        )

    patch.setattr(sqlite3, "connect", connect)
