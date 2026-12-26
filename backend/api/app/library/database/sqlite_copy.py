"""Checks a database, and settles one that is to be replaced."""

import pathlib
import sqlite3
import typing

from app import errors
from app.library.database import sqlite
from app.library.database import sqlite_connection
from app.library.database import sqlite_format
from app.library.database import sqlite_rows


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
    # An older copy is restored as it is, and the next start upgrades it.
    if version < sqlite_format.OLDEST_VERSION:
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
            unreadable = sqlite_rows.unreadable_templates(connection)
            if unreadable:
                rows = ", ".join(unreadable)
                raise errors.BackupError(
                    "these templates cannot be read, perhaps because a newer"
                    f" version of the app made them: {rows}"
                )
            return Listing(
                sqlite.count_templates(connection),
                sqlite.used_files(connection),
            )
    except errors.UnreadableDatabaseError as error:
        raise errors.BackupError(f"its database is damaged: {error}") from error
    except errors.StorageError as error:
        raise errors.BackupError(
            f"its database cannot be read: {error}"
        ) from error


def _count(path: pathlib.Path) -> int | None:
    try:
        with sqlite_connection.transaction(path) as connection:
            return sqlite.count_templates(connection)
    except errors.StorageError:
        return None


def _beside(path: pathlib.Path, suffix: str) -> pathlib.Path | None:
    """Looks for a journal or log beside a database that holds something.

    Returns:
        Its path, or None if there is none.
    """
    found = path.with_name(f"{path.name}{suffix}")
    return found if found.exists() and found.stat().st_size else None


def settle(path: pathlib.Path) -> int | None:
    """Leaves a database that is to be replaced without a journal.

    A journal that stayed would be applied to the database that takes its
    place. Until SQLite has applied it, it is the only way back to a whole
    library, so it is removed only then, or if the file is no database at all.
    Without a journal the old database holds nothing to protect, whatever is
    wrong with it.

    Returns:
        How many templates it has, or None if that cannot be read.

    Raises:
        JournalError: A journal holds a change that cannot be applied now. It
            stays.
        OSError: A journal cannot be removed.
    """
    templates: int | None = 0
    if path.exists():
        try:
            with sqlite_connection.transaction(path) as connection:
                # Reading makes SQLite undo an interrupted change.
                connection.execute("SELECT count(*) FROM sqlite_master")
        except errors.StorageError as error:
            journal = _beside(path, "-journal") or _beside(path, "-wal")
            damaged = isinstance(error, errors.UnreadableDatabaseError)
            if journal and not damaged:
                raise errors.JournalError(journal.name, str(error)) from error
            templates = None
        else:
            templates = _count(path)
            # SQLite keeps a write-ahead log that it could not apply.
            if log := _beside(path, "-wal"):
                raise errors.JournalError(log.name, "it stayed")
    for suffix in ("-journal", "-wal", "-shm"):
        path.with_name(f"{path.name}{suffix}").unlink(missing_ok=True)
    return templates
