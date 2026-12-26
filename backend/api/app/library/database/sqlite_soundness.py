"""Says whether a database can be believed."""

import sqlite3

from app import errors


def is_whole(connection: sqlite3.Connection) -> bool:
    """Compares each index with its table. It reads the whole database.

    Returns:
        False if anything does not agree.
    """
    rows = connection.execute("PRAGMA integrity_check").fetchall()
    return rows == [("ok",)]


def is_sound(connection: sqlite3.Connection) -> bool:
    """Compares each index with its table, and follows each reference.

    Returns:
        False if anything does not agree.

    Raises:
        DatabaseError: The database is too damaged to compare.
    """
    return (
        is_whole(connection)
        and connection.execute("PRAGMA foreign_key_check").fetchone() is None
    )


def require(connection: sqlite3.Connection) -> None:
    """Refuses a database that is not sound.

    Raises:
        UnreadableDatabaseError: It is damaged.
    """
    if not is_sound(connection):
        raise errors.UnreadableDatabaseError(
            "its tables and indexes do not agree"
        )
