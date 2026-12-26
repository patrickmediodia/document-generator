"""Says what each format of the library looks like, and which can be opened."""

import contextlib
import pathlib
import sqlite3
import typing

from app import errors

SCHEMA_VERSION = 4
# The oldest format that a start upgrades to the current one.
OLDEST_VERSION = 3

# Every file that may be on the disk, saved before the file is. A table with
# files of its own needs four things: `REFERENCES files (sha256)`, which keeps
# its files from being removed, an index on that column, a condition in its
# format's `unused_files` and a part in its `files_in_use`.
_FILES = """
CREATE TABLE IF NOT EXISTS files (
  sha256 TEXT PRIMARY KEY
    CHECK (length(sha256) = 64 AND sha256 NOT GLOB '*[^0-9a-f]*'),
  size INTEGER NOT NULL
) STRICT, WITHOUT ROWID
"""


class Format(typing.NamedTuple):
    """What the library looks like in one format.

    Attributes:
        create: The statements that create what is missing.
        every_file: A query for each file of each template: the template's
            row number and ID, its name, and the file's upload time,
            fingerprint, fields and notices.
        unused_files: A query for the records of files that nothing uses. It
            is quick, and wrong if an index is damaged.
        files_in_use: A query for the fingerprint of each file that something
            uses. It reads the tables themselves and no index.
    """

    create: tuple[str, ...]
    every_file: str
    unused_files: str
    files_in_use: str


# One table of templates, each with one file.
_FORMAT_3 = Format(
    create=(
        _FILES,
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
        (
            "CREATE UNIQUE INDEX IF NOT EXISTS templates_sha256"
            " ON templates (sha256)"
        ),
        (
            "CREATE INDEX IF NOT EXISTS templates_uploaded_at"
            " ON templates (uploaded_at)"
        ),
    ),
    every_file=(
        "SELECT rowid, id, name, uploaded_at, sha256, fields, notices"
        " FROM templates"
    ),
    unused_files=(
        "SELECT sha256 FROM files WHERE NOT EXISTS"
        " (SELECT 1 FROM templates WHERE templates.sha256 = files.sha256)"
    ),
    files_in_use="SELECT sha256 FROM templates NOT INDEXED",
)

# A template has versions, and each version one file. The columns about
# deleting are all empty for a template in the gallery, and all filled for one
# in the recycle bin. `name_key` is the name as names are compared.
_FORMAT_4 = Format(
    create=(
        _FILES,
        # The reference to the current version is checked when a change is
        # saved, so that a template and its version can be added together.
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
        (
            "CREATE UNIQUE INDEX IF NOT EXISTS versions_sha256"
            " ON versions (sha256)"
        ),
        (
            "CREATE UNIQUE INDEX IF NOT EXISTS templates_name_key"
            " ON templates (name_key) WHERE deleted_at IS NULL"
        ),
        (
            "CREATE INDEX IF NOT EXISTS templates_updated_at"
            " ON templates (updated_at, id) WHERE deleted_at IS NULL"
        ),
    ),
    every_file=(
        "SELECT templates.rowid, templates.id, templates.name,"
        " versions.uploaded_at, versions.sha256, versions.fields,"
        " versions.notices FROM templates"
        " JOIN versions ON versions.template_id = templates.id"
    ),
    unused_files=(
        "SELECT sha256 FROM files WHERE NOT EXISTS"
        " (SELECT 1 FROM versions WHERE versions.sha256 = files.sha256)"
    ),
    files_in_use="SELECT sha256 FROM versions NOT INDEXED",
)

_FORMATS = {3: _FORMAT_3, 4: _FORMAT_4}


def read_version(connection: sqlite3.Connection) -> int:
    """Reads the format of the library.

    Returns:
        The format number, or 0 if none is written.
    """
    number: int = connection.execute("PRAGMA user_version").fetchone()[0]
    return number


def of(connection: sqlite3.Connection) -> Format:
    """Says what a library that can be opened looks like.

    Returns:
        Its format.
    """
    return _FORMATS[read_version(connection)]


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
    if version in _FORMATS or is_blank(connection):
        return
    if 0 < version < OLDEST_VERSION:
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


def create(
    connection: sqlite3.Connection, version: int = SCHEMA_VERSION
) -> None:
    """Creates what is missing, inside the caller's transaction.

    Args:
        connection: A connection that holds the write lock.
        version: The format.
    """
    for statement in _FORMATS[version].create:
        connection.execute(statement)
    connection.execute(f"PRAGMA user_version = {version}")


def _schema(connection: sqlite3.Connection) -> list[tuple[str, str, str]]:
    return connection.execute(
        "SELECT type, name, coalesce(sql, '') FROM sqlite_master ORDER BY name"
    ).fetchall()


def lacks_nothing(connection: sqlite3.Connection) -> bool:
    """Looks for the current format with all its tables and indexes.

    Returns:
        True if a start has nothing to create.
    """
    if read_version(connection) != SCHEMA_VERSION:
        return False
    with contextlib.closing(sqlite3.connect(":memory:")) as new:
        create(new)
        needed = {name for _, name, _ in _schema(new)}
    return needed <= {name for _, name, _ in _schema(connection)}


def has_only_its_tables(connection: sqlite3.Connection) -> bool:
    """Compares the tables and indexes with those of the library's format.

    Returns:
        False if one is missing or changed, or there is anything else, such as
        a trigger.
    """
    with contextlib.closing(sqlite3.connect(":memory:")) as new:
        create(new, read_version(connection))
        return _schema(connection) == _schema(new)
