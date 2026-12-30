"""Runs the database's operations on the library's SQLite file."""

from collections.abc import Iterator
import contextlib
import errno
import functools
import os
import pathlib
import sqlite3

import sqlalchemy as sa
from sqlalchemy import orm

from app import errors
from app.library import gallery_files
from app.library.database import operations
from app.library.database import tables
from app.library.database import values
from app.library.database.sqlite import connection
from app.library.database.sqlite import soundness
from app.library.database.sqlite import table_format

FILE_NAME = "templates.sqlite3"


class Adapter:
    """The SQLite database of one data directory."""

    def __init__(self, directory: pathlib.Path) -> None:
        """Sets where the database is.

        Args:
            directory: The data directory.
        """
        self._directory = directory.absolute()
        self._path = self._directory / FILE_NAME
        self._opener = connection.Opener(self._path)

    def transaction(
        self, *, write: bool = False
    ) -> contextlib.AbstractContextManager[orm.Session]:
        """Runs one transaction, as `adapter.Adapter` says.

        Returns:
            The block's context, which gives a session.
        """
        return self._opener.transaction("IMMEDIATE" if write else "DEFERRED")

    @contextlib.contextmanager
    def _starting(self) -> Iterator[None]:
        """Says so when a start fails because another copy holds the library.

        Yields:
            Nothing.

        Raises:
            StartError: Another process holds the library.
            StorageError: The database cannot be read or written.
        """
        try:
            yield
        except errors.StorageError as error:
            code = getattr(error.__cause__, "sqlite_errorcode", 0)
            # The low byte is the kind of an extended result code.
            if code & 0xFF != sqlite3.SQLITE_BUSY:
                raise
            raise errors.StartError(
                f"Another copy of the app is using the library in"
                f" {self._directory}. Stop that copy, or wait until it has"
                " started, then start this one again."
            ) from error

    @contextlib.contextmanager
    def look(self) -> Iterator[values.Contents]:
        """Looks at the database before anything is created.

        SQLite may have to undo an interrupted change first, so an existing
        database is opened for writing too.

        Yields:
            What it holds. No template can be removed until the block ends, so
            every template that it shows still has its file.

        Raises:
            StartError: This SQLite or the library's format cannot be used, or
                another process holds the library.
            StorageError: The database cannot be read or written.
        """
        connection.require_folder_flushing()
        if not self._path.exists():
            yield values.Contents(is_blank=True, has_template=False)
            return
        # Nothing is written, so there is nothing that a block that raises
        # could save.
        # pylint: disable-next=contextmanager-generator-missing-cleanup
        with self._starting(), self.transaction() as session:
            raw = connection.raw(session)
            table_format.require_openable(raw, self._directory)
            blank = table_format.is_blank(raw)
            # Only the first row, so that no more of a damaged database is
            # read than a start needs.
            first = sa.select(tables.Template.id).limit(1)
            yield values.Contents(
                is_blank=blank,
                has_template=not blank and session.scalar(first) is not None,
            )

    def prepare(self) -> None:
        """Creates a blank database, or what is missing in it.

        The database file is private to this user. Nothing is written to a
        library that lacks nothing.

        Raises:
            OSError: The database file cannot be created or closed to others.
            PermissionError: Nothing can be added beside it.
            StartError: Another process holds the library, or it has a format
                that cannot be opened.
            StorageError: The database cannot be written.
        """
        # Nothing may have to be written now, so ask for what changes need.
        if not os.access(self._directory, os.W_OK | os.X_OK):
            raise PermissionError(
                errno.EACCES, os.strerror(errno.EACCES), str(self._directory)
            )
        os.close(os.open(self._path, os.O_RDWR | os.O_CREAT, 0o600))
        self._path.chmod(0o600)
        with self._starting(), self.transaction(write=True) as session:
            raw = connection.raw(session)
            table_format.require_openable(raw, self._directory)
            # A change needs a journal, and a full disk may not take one more
            # file.
            if not table_format.lacks_nothing(raw):
                table_format.create(raw)

    def require_sound(self, session: orm.Session) -> None:
        """Refuses a damaged database, before a file is removed.

        Raises:
            UnreadableDatabaseError: It is damaged.
        """
        soundness.require(connection.raw(session))

    def read_text_as_bytes(self, session: orm.Session) -> None:
        """Lets text arrive as bytes, until the session's transaction ends."""
        connection.raw(session).text_factory = bytes

    def template_row_number(self) -> sa.ColumnElement[int | None]:
        """Says where in its table a template's row is.

        Returns:
            SQLite's number of the row.
        """
        return sa.literal_column("templates.rowid")

    def is_refused_by_a_reference(self, error: BaseException | None) -> bool:
        """Tells the driver's error for removing what something refers to.

        Returns:
            True if a reference refused it, and nothing else.
        """
        code = getattr(error, "sqlite_errorcode", None)
        return code == sqlite3.SQLITE_CONSTRAINT_FOREIGNKEY


def database(directory: pathlib.Path) -> operations.Database:
    """Gives the operations on the library of a data directory.

    Returns:
        The database, which is not opened yet.
    """
    return operations.Database(
        Adapter(directory),
        revoke=functools.partial(gallery_files.revoke, directory),
    )
