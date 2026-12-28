"""Opens SQLite with the settings that keep the library's data safe."""

from collections.abc import Iterator
import contextlib
import pathlib
import sqlite3

import sqlalchemy as sa
from sqlalchemy import exc
from sqlalchemy import orm

from app import errors

LOCK_TIMEOUT_SECONDS = 5.0
# What PRAGMA synchronous answers when it is EXTRA.
_EXTRA = 3
# The option of a connection that names the lock that its transaction takes.
_LOCK = "sqlite_lock"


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


def _describe(error: BaseException) -> str:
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


def _kind(error: BaseException) -> type[errors.StorageError]:
    # The low byte is the kind of an extended result code.
    code = getattr(error, "sqlite_errorcode", 0) & 0xFF
    return _KINDS.get(code, errors.StorageError)


def _begin(connection: sa.Connection) -> None:
    lock = connection.get_execution_options()[_LOCK]
    connection.exec_driver_sql(f"BEGIN {lock}")


def raw(session: orm.Session) -> sqlite3.Connection:
    """Gives SQLite's own connection of a session, for what only SQLite has.

    Returns:
        The connection.

    Raises:
        TypeError: The session is not one of SQLite.
    """
    connection = session.connection().connection.dbapi_connection
    if not isinstance(connection, sqlite3.Connection):
        raise TypeError("not a session of SQLite")
    return connection


class Opener:
    """Runs transactions on one existing database."""

    def __init__(self, path: pathlib.Path, *, writable: bool = True) -> None:
        """Sets what is opened.

        Args:
            path: The database, which is never created here.
            writable: False to leave the file exactly as it is.
        """
        mode = "rw" if writable else "ro"
        self._url = f"{path.as_uri()}?mode={mode}"
        # No pool: closing undoes what is not saved, and no file stays open
        # while a restore replaces it.
        self._engine = sa.create_engine(
            "sqlite://",
            creator=self._connect,
            poolclass=sa.NullPool,
            hide_parameters=True,
        )
        sa.event.listen(self._engine, "begin", _begin)

    def _connect(self) -> sqlite3.Connection:
        # With `autocommit=True`, SQLAlchemy's commit saves nothing. This way
        # Python begins no transaction of its own either, so that `_begin` can
        # take the write lock first.
        # The stubs leave out the value that keeps the old transaction control.
        connection: sqlite3.Connection = sqlite3.connect(  # type: ignore[call-overload]
            self._url,
            timeout=LOCK_TIMEOUT_SECONDS,
            uri=True,
            isolation_level=None,
            autocommit=sqlite3.LEGACY_TRANSACTION_CONTROL,
        )
        try:
            _configure(connection)
        except BaseException:
            connection.close()
            raise
        return connection

    @contextlib.contextmanager
    def transaction(self, lock: str = "DEFERRED") -> Iterator[orm.Session]:
        """Runs one transaction, which is saved when the block ends.

        Args:
            lock: "IMMEDIATE" takes the write lock before anything is read.

        Yields:
            The session.

        Raises:
            DiskFullError: There is no room to write.
            UnreadableDatabaseError: The file is damaged, or not a database.
            StorageError: The database cannot be read or written, or holds
                values that cannot be read back.
        """
        try:
            with self._engine.connect() as connection:
                connection.execution_options(**{_LOCK: lock})
                session = orm.Session(connection)
                try:
                    session.connection()
                    yield session
                    session.commit()
                except BaseException:
                    # Closing rolls back what is not committed. There is no
                    # rollback statement whose own failure could replace the
                    # first error.
                    connection.invalidate()
                    raise
                finally:
                    session.close()
        except (exc.SQLAlchemyError, sqlite3.Error, ValueError) as error:
            # SQLAlchemy's own text holds the statement, so the driver's error
            # is described and kept.
            cause: BaseException = error
            if isinstance(error, exc.DBAPIError) and error.orig:
                cause = error.orig
            kind = _kind(cause)
            raise kind(_describe(cause)) from cause


@contextlib.contextmanager
def transaction(
    path: pathlib.Path, lock: str = "DEFERRED", *, writable: bool = True
) -> Iterator[orm.Session]:
    """Runs one transaction on a database that is opened only for it.

    Args:
        path: The database, which is never created here.
        lock: "IMMEDIATE" takes the write lock before anything is read.
        writable: False to leave the file exactly as it is.

    Yields:
        The session.
    """
    # What a block raises undoes the transaction and passes on.
    # pylint: disable-next=contextmanager-generator-missing-cleanup
    with Opener(path, writable=writable).transaction(lock) as session:
        yield session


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
