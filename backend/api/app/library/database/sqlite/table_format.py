"""Says what the library's SQLite tables are, and which format can be opened."""

import contextlib
import pathlib
import sqlite3

from app import errors
from app.library.database.sqlite import soundness

SCHEMA_VERSION = 5
_RELEASE = 4
SUPPORTED = (_RELEASE, SCHEMA_VERSION)
# The newest format of the versions from before the first release, which
# version 0.1.0 upgrades. Those before it are of test versions.
_PRERELEASE_VERSION = 3

# The fixed text of the tables, which a database that was copied back must have
# exactly. `tables` maps them to classes, and a test compares the two.
_CREATE = (
    # Every file that may be on the disk, saved before the file is. A table
    # with files of its own needs `REFERENCES files (sha256)`, which keeps its
    # files from being removed, an index on that column, and a part in the
    # queries of the operations that ask which files are used.
    """
CREATE TABLE IF NOT EXISTS files (
  sha256 TEXT PRIMARY KEY
    CHECK (length(sha256) = 64 AND sha256 NOT GLOB '*[^0-9a-f]*'),
  size INTEGER NOT NULL
) STRICT, WITHOUT ROWID
""",
    # A template has versions, and each version one file. The columns about
    # deleting are all empty for a template in the gallery, and all filled for
    # one in the recycle bin. `name_key` is the name as names are compared. The
    # reference to the current version is checked when a change is saved, so
    # that a template and its version can be added together.
    """
CREATE TABLE IF NOT EXISTS templates (
  id TEXT PRIMARY KEY,
  name TEXT NOT NULL,
  name_key TEXT NOT NULL,
  updated_at TEXT NOT NULL,
  current_version INTEGER NOT NULL,
  deleted_at TEXT,
  bin_days INTEGER,
  bin_day_counted TEXT,
  CHECK ((deleted_at IS NULL) = (bin_days IS NULL)
    AND (deleted_at IS NULL) = (bin_day_counted IS NULL)),
  FOREIGN KEY (id, current_version)
    REFERENCES versions (template_id, number) DEFERRABLE INITIALLY DEFERRED
) STRICT
""",
    """
CREATE TABLE IF NOT EXISTS versions (
  template_id TEXT NOT NULL REFERENCES templates (id) ON DELETE CASCADE,
  number INTEGER NOT NULL,
  uploaded_at TEXT NOT NULL,
  fields TEXT NOT NULL,
  notices TEXT NOT NULL,
  sha256 TEXT NOT NULL REFERENCES files (sha256),
  PRIMARY KEY (template_id, number)
) STRICT
""",
    ("CREATE UNIQUE INDEX IF NOT EXISTS versions_sha256 ON versions (sha256)"),
    (
        "CREATE UNIQUE INDEX IF NOT EXISTS templates_name_key"
        " ON templates (name_key) WHERE deleted_at IS NULL"
    ),
    (
        "CREATE INDEX IF NOT EXISTS templates_updated_at"
        " ON templates (updated_at, id) WHERE deleted_at IS NULL"
    ),
)


_PEOPLE = """
CREATE TABLE people (
  id TEXT PRIMARY KEY,
  issuer TEXT NOT NULL,
  subject TEXT NOT NULL,
  name TEXT NOT NULL,
  UNIQUE (issuer, subject)
) STRICT
"""
_UPLOADER_INDEX = (
    "templates_uploaded_by ON templates (uploaded_by)"
    " WHERE uploaded_by IS NOT NULL"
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


def require_openable(
    connection: sqlite3.Connection, directory: pathlib.Path
) -> None:
    """Refuses a database that is not blank and cannot be opened.

    Args:
        connection: A connection to the database.
        directory: The data directory, to name it.

    Raises:
        StartError: Another version of the app, or something else, wrote it.
    """
    version = read_version(connection)
    if version in SUPPORTED or is_blank(connection):
        return
    if version == _PRERELEASE_VERSION:
        raise errors.StartError(
            f"The library in {directory} was made before version 0.1.0 of the"
            " app, which this version cannot open. Nothing was changed. Start"
            " version 0.1.0 once, which upgrades the library, then start this"
            " version again."
        )
    if 0 < version < _PRERELEASE_VERSION:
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


def unopened_reason(version: int) -> str:
    """Says why a copy of another format cannot be used.

    Args:
        version: The copy's format, which is not the current one.

    Returns:
        The reason.
    """
    if version > SCHEMA_VERSION:
        return "a newer version of the app made it"
    if version == _PRERELEASE_VERSION:
        return (
            "it was made before version 0.1.0. Restore it with version 0.1.0,"
            " start that, and save again"
        )
    return "it is not a library of this version of the app"


def create(connection: sqlite3.Connection) -> None:
    """Creates what is missing, inside the caller's transaction.

    Args:
        connection: A connection that holds the write lock.

    Raises:
        StartError: The tables differ from the released format.
        UnreadableDatabaseError: A damaged library cannot be upgraded.
    """
    version = read_version(connection)
    if version == _RELEASE:
        if not has_only_its_tables(connection):
            raise errors.StartError("Cannot upgrade an unrecognized library.")
        soundness.require(connection)
    else:
        _create_release(connection)
    if version == SCHEMA_VERSION:
        connection.execute("CREATE INDEX IF NOT EXISTS " + _UPLOADER_INDEX)
        return
    connection.execute(_PEOPLE)
    connection.execute(
        "ALTER TABLE templates ADD COLUMN uploaded_by TEXT"
        " REFERENCES people (id)"
    )
    connection.execute("CREATE INDEX " + _UPLOADER_INDEX)
    connection.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")


def _create_release(connection: sqlite3.Connection) -> None:
    for statement in _CREATE:
        connection.execute(statement)


def _schema(connection: sqlite3.Connection) -> list[tuple[str, str, str]]:
    return connection.execute(
        "SELECT type, name, coalesce(sql, '') FROM sqlite_master ORDER BY name"
    ).fetchall()


def _new_schema(version: int = SCHEMA_VERSION) -> list[tuple[str, str, str]]:
    with contextlib.closing(sqlite3.connect(":memory:")) as new:
        if version == _RELEASE:
            _create_release(new)
        else:
            create(new)
        return _schema(new)


def lacks_nothing(connection: sqlite3.Connection) -> bool:
    """Looks for the current format with all its tables and indexes.

    Returns:
        True if a start has nothing to create.
    """
    if read_version(connection) != SCHEMA_VERSION:
        return False
    needed = {name for _, name, _ in _new_schema()}
    return needed <= {name for _, name, _ in _schema(connection)}


def has_only_its_tables(connection: sqlite3.Connection) -> bool:
    """Compares the tables and indexes with those of the library's format.

    Returns:
        False if one is missing or changed, or there is anything else, such as
        a trigger.
    """
    return _schema(connection) == _new_schema(read_version(connection))
