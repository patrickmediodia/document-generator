"""Creates the database's tables, and refuses any other format."""

import contextlib
import pathlib
import sqlite3

from app import errors

SCHEMA_VERSION = 3
_CREATE = (
    # Every file that may be on the disk, saved before the file is. A later
    # table with files of its own needs three things: `REFERENCES files
    # (sha256)`, which keeps its files from being removed, an index on that
    # column, and a condition in `sqlite._UNUSED_FILES`.
    """
CREATE TABLE IF NOT EXISTS files (
  sha256 TEXT PRIMARY KEY
    CHECK (length(sha256) = 64 AND sha256 NOT GLOB '*[^0-9a-f]*'),
  size INTEGER NOT NULL
) STRICT, WITHOUT ROWID
""",
    """
CREATE TABLE IF NOT EXISTS templates (
  id TEXT PRIMARY KEY,
  name TEXT NOT NULL,
  uploaded_at TEXT NOT NULL,
  fields TEXT NOT NULL,
  notices TEXT NOT NULL,
  sha256 TEXT NOT NULL REFERENCES files (sha256)
) STRICT
""",
    "CREATE UNIQUE INDEX IF NOT EXISTS templates_sha256 ON templates (sha256)",
    (
        "CREATE INDEX IF NOT EXISTS templates_uploaded_at"
        " ON templates (uploaded_at)"
    ),
)


def read_version(connection: sqlite3.Connection) -> int:
    """Reads the format of the library.

    Returns:
        The format number, or 0 if none is written.
    """
    number: int = connection.execute("PRAGMA user_version").fetchone()[0]
    return number


def is_blank(connection: sqlite3.Connection) -> bool:
    """Tells a database that nothing was ever written to.

    Returns:
        True if it has neither a format number nor tables.
    """
    return (
        not read_version(connection)
        and connection.execute("SELECT 1 FROM sqlite_master").fetchone() is None
    )


def require_current(
    connection: sqlite3.Connection, directory: pathlib.Path
) -> None:
    """Refuses a database that is not blank and has another format.

    Args:
        connection: A connection to the database.
        directory: The data directory, to name it.

    Raises:
        StartError: Another version of the app, or something else, wrote it.
    """
    version = read_version(connection)
    if version == SCHEMA_VERSION or is_blank(connection):
        return
    if 0 < version < SCHEMA_VERSION:
        raise errors.StartError(
            f"The library in {directory} was made by a test version of the app"
            " and cannot be opened. Nothing was changed. Set DOCGEN_DATA_DIR to"
            " an empty folder, or use a new volume for the container. Then"
            " upload the templates again."
        )
    if version > SCHEMA_VERSION:
        raise errors.StartError(
            f"Cannot open the library in {directory}: a newer version of the"
            " app wrote it. Start that version."
        )
    raise errors.StartError(
        f"Cannot open the library in {directory}: its database belongs to"
        " something else. Set DOCGEN_DATA_DIR to an empty folder, or use a new"
        " volume for the container."
    )


def create(connection: sqlite3.Connection) -> None:
    """Creates what is missing, inside the caller's transaction.

    Args:
        connection: A connection that holds the write lock.
    """
    for statement in _CREATE:
        connection.execute(statement)
    # Writing on every start finds a read-only library early.
    connection.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")


def _schema(connection: sqlite3.Connection) -> list[tuple[str, str, str]]:
    return connection.execute(
        "SELECT type, name, coalesce(sql, '') FROM sqlite_master ORDER BY name"
    ).fetchall()


def has_only_its_tables(connection: sqlite3.Connection) -> bool:
    """Compares the tables and indexes with those that the app creates.

    Returns:
        False if one is missing or changed, or there is anything else, such as
        a trigger.
    """
    with contextlib.closing(sqlite3.connect(":memory:")) as new:
        create(new)
        return _schema(connection) == _schema(new)
