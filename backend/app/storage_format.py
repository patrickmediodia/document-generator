"""Creates the database's tables, adding what an older library lacks."""

import hashlib
import sqlite3

SCHEMA_VERSION = 2
_CREATE = (
    """
CREATE TABLE IF NOT EXISTS templates (
  id TEXT PRIMARY KEY,
  name TEXT NOT NULL,
  uploaded_at TEXT NOT NULL,
  fields TEXT NOT NULL,
  notices TEXT NOT NULL,
  content BLOB NOT NULL
) STRICT
""",
    # Apart from the files, so that reading a hash never walks through one.
    """
CREATE TABLE IF NOT EXISTS template_hashes (
  template_id TEXT PRIMARY KEY,
  sha256 TEXT NOT NULL
) STRICT
""",
    # Not unique: a library can hold the same file more than once.
    (
        "CREATE INDEX IF NOT EXISTS template_hashes_sha256"
        " ON template_hashes (sha256)"
    ),
)


def read_version(connection: sqlite3.Connection) -> int:
    """Reads the format of the library.

    Returns:
        The format number, or 0 for a new library.
    """
    number: int = connection.execute("PRAGMA user_version").fetchone()[0]
    return number


def _add_hashes(connection: sqlite3.Connection) -> None:
    identifiers = connection.execute("SELECT id FROM templates").fetchall()
    # One file at a time, to keep no more than one in memory.
    for (identifier,) in identifiers:
        content = connection.execute(
            "SELECT content FROM templates WHERE id = ?", (identifier,)
        ).fetchone()[0]
        connection.execute(
            "INSERT INTO template_hashes VALUES (?, ?)",
            (identifier, hashlib.sha256(content).hexdigest()),
        )


def bring_up_to_date(connection: sqlite3.Connection, version: int) -> None:
    """Gives the library the current format, inside the caller's transaction.

    Args:
        connection: A connection that holds the write lock.
        version: The format that the library has, at most the current one.
    """
    for statement in _CREATE:
        connection.execute(statement)
    if version == 1:
        _add_hashes(connection)
    # Writing on every start finds a read-only store early.
    connection.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")
