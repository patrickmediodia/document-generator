"""Checks a database, and settles one that is to be replaced."""

import contextlib
import pathlib
import sqlite3
import typing

from app import errors
from app.database import sqlite
from app.database import sqlite_connection
from app.database import sqlite_format


class Listing(typing.NamedTuple):
    """What a sound database holds.

    Attributes:
        templates: How many templates it has.
        files: The files that they use.
    """

    templates: int
    files: list[sqlite.StoredFile]


def _problem(connection: sqlite3.Connection) -> str:
    """Looks for what keeps a database from being a sound library.

    Returns:
        What is wrong, or nothing.
    """
    version = sqlite_format.read_version(connection)
    if version > sqlite_format.SCHEMA_VERSION:
        return "a newer version of the app made it"
    if version != sqlite_format.SCHEMA_VERSION:
        return "it is not a library of this version of the app"
    if not sqlite_format.has_only_its_tables(connection):
        return "it is not a library that the app made"
    if (
        connection.execute("PRAGMA integrity_check").fetchall() != [("ok",)]
        or connection.execute("PRAGMA foreign_key_check").fetchall()
    ):
        return "its database is damaged"
    return ""


def read(path: pathlib.Path, *, writable: bool = False) -> Listing:
    """Checks a database and reads what it holds.

    Args:
        path: The database.
        writable: True for the library itself, where SQLite may first have to
            undo an interrupted change.

    Returns:
        What it holds.

    Raises:
        BackupError: It is damaged, not a library of this version, or holds a
            template that cannot be read.
    """
    try:
        with sqlite_connection.transaction(
            path, writable=writable
        ) as connection:
            problem = _problem(connection)
            if problem:
                raise errors.BackupError(problem)
            # Details that the app could not show.
            unreadable = sqlite.unreadable_templates(connection)
            if unreadable:
                rows = ", ".join(unreadable)
                raise errors.BackupError(
                    f"these templates cannot be read: {rows}"
                )
            return Listing(
                sqlite.count_templates(connection),
                sqlite.used_files(connection),
            )
    except errors.StorageError as error:
        raise errors.BackupError(f"its database is damaged: {error}") from error


def settle(path: pathlib.Path) -> int | None:
    """Leaves a database that is to be replaced without a journal.

    A journal that stayed would be applied to the database that takes its
    place. SQLite finishes it first, if the database can still be opened, so
    that stopping now leaves the old library whole.

    Returns:
        How many templates it has, or None if it cannot be read.
    """
    templates = None if path.exists() else 0
    if path.exists():
        with (
            contextlib.suppress(errors.StorageError),
            sqlite_connection.transaction(path) as connection,
        ):
            templates = sqlite.count_templates(connection)
    path.with_name(f"{path.name}-journal").unlink(missing_ok=True)
    return templates
