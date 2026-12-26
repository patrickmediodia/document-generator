"""Opens SQLite with the settings that keep the library's data safe."""

from collections.abc import Iterator
import contextlib
import pathlib
import sqlite3

from app import errors

LOCK_TIMEOUT_SECONDS = 5.0
# What PRAGMA synchronous answers when it is EXTRA.
_EXTRA = 3


def _configure(connection: sqlite3.Connection) -> None:
    # Keep temporary data, which may hold private text, off the disk.
    connection.execute("PRAGMA temp_store = MEMORY")
    # The details of a deleted template are private, so overwrite them.
    connection.execute("PRAGMA secure_delete = ON")
    connection.execute("PRAGMA foreign_keys = ON")
    # A database that was copied back must not run code of its own.
    connection.execute("PRAGMA trusted_schema = OFF")
    # Also flush the folder, or a power cut can undo the last saved change.
    connection.execute("PRAGMA synchronous = EXTRA")


def require_folder_flushing() -> None:
    """Refuses a SQLite that accepts EXTRA and does not flush folders.

    Raises:
        StartError: This SQLite is built that way.
    """
    with contextlib.closing(sqlite3.connect(":memory:")) as connection:
        _configure(connection)
        options = connection.execute("PRAGMA compile_options").fetchall()
        level = connection.execute("PRAGMA synchronous").fetchone()[0]
    if ("DISABLE_DIRSYNC",) in options or level != _EXTRA:
        raise errors.StartError(
            "This Python has a SQLite that can lose templates in a power cut."
            " Nothing was changed. Run `uv python install 3.14`, then start the"
            " app with `uv run --managed-python`, or use its container."
        )


# The errors of SQLite that callers treat apart.
_KINDS: dict[int, type[errors.StorageError]] = {
    sqlite3.SQLITE_FULL: errors.DiskFullError,
    sqlite3.SQLITE_CORRUPT: errors.UnreadableDatabaseError,
    sqlite3.SQLITE_NOTADB: errors.UnreadableDatabaseError,
}


def _describe(error: Exception) -> str:
    """Says what went wrong, without anything that a row holds.

    Returns:
        SQLite's own text, which names no stored value. Any other text may quote
        one, so then only the kind of error, and where to look.
    """
    if getattr(error, "sqlite_errorcode", None) is not None:
        return str(error).partition("\n")[0]
    kind = type(error).__name__
    # Python raises these for a value that it cannot read back.
    if isinstance(error, (ValueError, sqlite3.OperationalError)):
        return (
            f"a stored value cannot be read ({kind}). A row of the database is"
            " damaged, or a newer version of the app wrote it. The backup"
            " command's `check library` names the row"
        )
    return kind


def _kind(error: Exception) -> type[errors.StorageError]:
    # The low byte is the kind of an extended result code.
    code = getattr(error, "sqlite_errorcode", 0) & 0xFF
    return _KINDS.get(code, errors.StorageError)


@contextlib.contextmanager
def transaction(
    path: pathlib.Path, lock: str = "DEFERRED", *, writable: bool = True
) -> Iterator[sqlite3.Connection]:
    """Opens an existing database and runs one transaction on it.

    Args:
        path: The database, which is never created here.
        lock: "IMMEDIATE" takes the write lock before anything is read.
        writable: False to leave the file exactly as it is.

    Yields:
        The connection.

    Raises:
        DiskFullError: There is no room to write.
        UnreadableDatabaseError: The file is damaged, or not a database.
        StorageError: The database cannot be read or written, or holds values
            that cannot be read back.
    """
    mode = "rw" if writable else "ro"
    try:
        connection = sqlite3.connect(
            f"{path.as_uri()}?mode={mode}",
            timeout=LOCK_TIMEOUT_SECONDS,
            uri=True,
            autocommit=True,
        )
        # Closing rolls back what is not committed. There is no rollback
        # statement whose own failure could replace the first error.
        with contextlib.closing(connection):
            _configure(connection)
            connection.execute(f"BEGIN {lock}")
            yield connection
            connection.execute("COMMIT")
    except (sqlite3.Error, ValueError) as error:
        kind = _kind(error)
        raise kind(_describe(error)) from error


def copy_database(source: pathlib.Path, target: pathlib.Path) -> None:
    """Copies a database into an existing empty file, also while it is in use.

    It uses a connection of its own, because the one that holds the write lock
    cannot copy what it holds.

    Raises:
        DiskFullError: There is no room for the copy.
        StorageError: The copy cannot be written.
    """
    try:
        with (
            contextlib.closing(
                sqlite3.connect(f"{source.as_uri()}?mode=ro", uri=True)
            ) as original,
            contextlib.closing(sqlite3.connect(target)) as copy,
        ):
            original.backup(copy)
    except sqlite3.Error as error:
        kind = _kind(error)
        raise kind(_describe(error)) from error
