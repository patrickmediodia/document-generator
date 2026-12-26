"""Keeps the details of templates and the list of their files in SQLite."""

from collections.abc import Iterator
import contextlib
import errno
import json
import logging
import os
import pathlib
import sqlite3
import threading
import typing
import uuid

from app import api_models
from app import errors
from app.library import template_names
from app.library.database import sqlite_connection
from app.library.database import sqlite_format
from app.library.database import sqlite_rows
from app.library.database import sqlite_soundness
from app.library.database import sqlite_upgrade

_LOGGER = logging.getLogger("uvicorn.error")
FILE_NAME = "templates.sqlite3"
# Each template with its current version.
TEMPLATE_QUERY = (
    "SELECT templates.id, templates.name, versions.uploaded_at,"
    " versions.sha256, versions.fields, versions.notices FROM templates"
    " JOIN versions ON versions.template_id = templates.id"
    " AND versions.number = templates.current_version"
)


class Contents(typing.NamedTuple):
    """What a database holds, as far as a start needs to know.

    Attributes:
        is_blank: True if it is missing, or nothing was ever written to it.
        has_template: True if it has at least one template.
    """

    is_blank: bool
    has_template: bool


class StoredFile(typing.NamedTuple):
    """The file of a template.

    Attributes:
        sha256: Its fingerprint.
        size: Its length in bytes.
    """

    sha256: str
    size: int


def _in_use(connection: sqlite3.Connection) -> set[str]:
    """Asks the tables themselves which files something uses, without an index.

    Returns:
        Their fingerprints.
    """
    query = sqlite_format.of(connection).files_in_use
    return {sha256 for (sha256,) in connection.execute(query)}


def used_files(connection: sqlite3.Connection) -> list[StoredFile]:
    """Reads which files something uses, and so must be there.

    Returns:
        The files.
    """
    used = _in_use(connection)
    rows = connection.execute("SELECT sha256, size FROM files")
    return [StoredFile(*row) for row in rows if row[0] in used]


def count_templates(connection: sqlite3.Connection) -> int:
    """Counts the templates.

    Returns:
        Their number.
    """
    query = "SELECT count(*) FROM templates"
    count: int = connection.execute(query).fetchone()[0]
    return count


def _summary(
    row: tuple[int, bytes, bytes, bytes, bytes, bytes],
) -> api_models.TemplateSummary | None:
    number, identifier, name, uploaded_at, sha256, fields = row
    try:
        return api_models.TemplateSummary.model_validate(
            {
                "id": identifier,
                "name": name,
                "uploaded_at": uploaded_at,
                "sha256": sha256,
                "field_count": len(json.loads(fields)),
            }
        )
    except (RecursionError, TypeError, ValueError) as error:
        # The error itself may quote what the row holds, which is private.
        _LOGGER.warning(
            "The list leaves out the template in row %d (id %.38r), which"
            " cannot be read: %s",
            number,
            identifier.decode(errors="replace"),
            type(error).__name__,
        )
        return None


class Binned(typing.NamedTuple):
    """A template that is in the recycle bin.

    Attributes:
        same_name: The template in the gallery with the same name, if any.
    """

    same_name: api_models.TemplateName | None


def has_name(connection: sqlite3.Connection, name: str) -> bool:
    """Looks for a template in the gallery with this name.

    Returns:
        True if one has it, compared as names are.
    """
    return _with_name_key(connection, template_names.name_key(name)) is not None


def _with_name_key(
    connection: sqlite3.Connection, key: str
) -> api_models.TemplateName | None:
    row = connection.execute(
        "SELECT id, name FROM templates"
        " WHERE name_key = ? AND deleted_at IS NULL",
        (key,),
    ).fetchone()
    if row is None:
        return None
    return api_models.TemplateName(id=row[0], name=row[1])


def _binned(
    connection: sqlite3.Connection, identifier: uuid.UUID
) -> Binned | None:
    """Looks for a template in the recycle bin. Its details are not read.

    Returns:
        What is known of it, or None if the recycle bin has no such template.
    """
    row = connection.execute(
        "SELECT name_key FROM templates"
        " WHERE id = ? AND deleted_at IS NOT NULL",
        (str(identifier),),
    ).fetchone()
    if row is None:
        return None
    return Binned(_with_name_key(connection, row[0]))


class Change:
    """What one block of `Database.change` can do with its file."""

    def __init__(self, connection: sqlite3.Connection, sha256: str) -> None:
        """Sets what is changed.

        Args:
            connection: A connection that holds the write lock.
            sha256: The fingerprint of the file.
        """
        self._connection = connection
        self._sha256 = sha256

    def announce(self, size: int) -> None:
        """Records that the file may be on the disk from now on."""
        self._connection.execute(
            "INSERT INTO files VALUES (?, ?) ON CONFLICT DO NOTHING",
            (self._sha256, size),
        )

    def is_announced(self) -> bool:
        """Looks for the record of the file.

        Returns:
            True if the file may be on the disk.
        """
        row = self._connection.execute(
            "SELECT 1 FROM files WHERE sha256 = ?", (self._sha256,)
        ).fetchone()
        return row is not None

    def total_size(self) -> int:
        """Adds up the files that may be on the disk, used or not.

        Returns:
            Their bytes.
        """
        query = "SELECT coalesce(sum(size), 0) FROM files"
        total: int = self._connection.execute(query).fetchone()[0]
        return total

    def template_with_file(
        self,
    ) -> api_models.Template | api_models.StoredTemplate | None:
        """Reads the template that has this file, also in the recycle bin.

        Returns:
            The template, with when it was deleted if it is in the recycle bin,
            or None if no template has the file.
        """
        row = self._connection.execute(
            f"{TEMPLATE_QUERY} JOIN versions AS holding"
            " ON holding.template_id = templates.id WHERE holding.sha256 = ?",
            (self._sha256,),
        ).fetchone()
        if row is None:
            return None
        template = sqlite_rows.template(row)
        deleted_at, key = self._connection.execute(
            "SELECT deleted_at, name_key FROM templates WHERE id = ?",
            (str(template.id),),
        ).fetchone()
        if deleted_at is None:
            return template
        return api_models.StoredTemplate.model_validate(
            {
                **template.model_dump(),
                "deleted_at": deleted_at,
                "same_name": _with_name_key(self._connection, key),
            }
        )

    def has_name(self, name: str) -> bool:
        """Looks for a template in the gallery with this name.

        Returns:
            True if one has it, compared as names are.
        """
        return has_name(self._connection, name)

    def add(self, template: api_models.Template) -> None:
        """Adds a template that has this file, which must be announced.

        Its name must be one that no template in the gallery has.
        """
        described = template.model_dump(mode="json")
        uploaded_at = template.uploaded_at.isoformat(timespec="microseconds")
        self._connection.execute(
            "INSERT INTO templates (id, name, name_key, updated_at,"
            " current_version) VALUES (?, ?, ?, ?, 1)",
            (
                described["id"],
                template.name,
                template_names.name_key(template.name),
                uploaded_at,
            ),
        )
        self._connection.execute(
            "INSERT INTO versions (template_id, number, uploaded_at, fields,"
            " notices, sha256) VALUES (?, 1, ?, ?, ?, ?)",
            (
                described["id"],
                uploaded_at,
                json.dumps(described["fields"]),
                json.dumps(described["notices"]),
                self._sha256,
            ),
        )

    def require_sound(self) -> None:
        """Refuses a damaged database, before a file is removed.

        Raises:
            UnreadableDatabaseError: The database is damaged.
        """
        sqlite_soundness.require(self._connection)

    def forget_file(self) -> bool:
        """Removes the record of the file, unless something uses the file.

        Nothing may follow a refusal in the same block: not every database can
        carry on after one.

        Returns:
            True if the record was removed now, so that the file may go.

        Raises:
            IntegrityError: Something but a reference refused the removal.
        """
        # The reference is checked with an index, which may be damaged. So the
        # tables themselves are asked too.
        if self._sha256 in _in_use(self._connection):
            return False
        try:
            cursor = self._connection.execute(
                "DELETE FROM files WHERE sha256 = ?", (self._sha256,)
            )
        except sqlite3.IntegrityError as error:
            if error.sqlite_errorcode != sqlite3.SQLITE_CONSTRAINT_FOREIGNKEY:
                raise
            return False
        return cursor.rowcount == 1


class Held:
    """What can be done while nobody else changes the library."""

    def __init__(
        self, connection: sqlite3.Connection, path: pathlib.Path
    ) -> None:
        """Sets what is held.

        Args:
            connection: A connection that holds the write lock.
            path: The database.
        """
        self._connection = connection
        self._path = path

    def used_files(self) -> list[StoredFile]:
        """Reads which files something uses.

        Returns:
            The files.
        """
        return used_files(self._connection)

    def require_sound(self) -> None:
        """Refuses a damaged database, before a file is removed.

        Raises:
            UnreadableDatabaseError: The database is damaged.
        """
        sqlite_soundness.require(self._connection)

    def named_files(self) -> set[str]:
        """Reads every file that a record or a template names.

        Returns:
            Their fingerprints.
        """
        rows = self._connection.execute("SELECT sha256 FROM files")
        return {sha256 for (sha256,) in rows} | _in_use(self._connection)

    def write_copy(self, target: pathlib.Path) -> None:
        """Copies the database, as it is now, into an existing empty file.

        Raises:
            StorageError: The copy cannot be written.
        """
        sqlite_connection.copy_database(self._path, target)


class Database:
    """Reads and writes the details of one library.

    A read ends before its method returns, so that nobody else waits while the
    caller opens a file or sends an answer. Only `look` lasts as long as its
    block, at a start.
    """

    def __init__(self, directory: pathlib.Path) -> None:
        """Sets where the database is.

        Args:
            directory: The data directory.
        """
        self._directory = directory.absolute()
        self._path = self._directory / FILE_NAME
        # SQLite's own waiting is not first come, first served.
        self._changing = threading.Lock()

    def _transaction(
        self, lock: str = "DEFERRED"
    ) -> contextlib.AbstractContextManager[sqlite3.Connection]:
        return sqlite_connection.transaction(self._path, lock)

    def reading(self) -> contextlib.AbstractContextManager[sqlite3.Connection]:
        """Runs a block that only reads.

        Returns:
            The block's context, which gives a connection.
        """
        return self._transaction()

    @contextlib.contextmanager
    def writing(self) -> Iterator[sqlite3.Connection]:
        """Runs a block while nobody else changes the library.

        Yields:
            A connection. All that the block does is saved when it ends, or
            nothing if it raises.

        Raises:
            StorageError: The database cannot be read or written.
        """
        # A block that raises must not be saved, and is not: the transaction
        # commits only after its yield returns, and closing rolls back.
        # pylint: disable-next=contextmanager-generator-missing-cleanup
        with self._changing, self._transaction("IMMEDIATE") as connection:
            yield connection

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
    def look(self) -> Iterator[Contents]:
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
        sqlite_connection.require_folder_flushing()
        if not self._path.exists():
            yield Contents(is_blank=True, has_template=False)
            return
        # Nothing is written, so there is nothing that a block that raises
        # could save.
        # pylint: disable-next=contextmanager-generator-missing-cleanup
        with self._starting(), self._transaction() as connection:
            sqlite_format.require_openable(connection, self._directory)
            blank = sqlite_format.is_blank(connection)
            row = (
                None
                if blank
                else connection.execute("SELECT 1 FROM templates").fetchone()
            )
            yield Contents(is_blank=blank, has_template=row is not None)

    def prepare(self) -> None:
        """Creates a blank database, or upgrades it to the current format.

        The database file is private to this user.

        Raises:
            OSError: The database file cannot be created or closed to others.
            PermissionError: Nothing can be added beside it.
            StartError: Another process holds the library, or it has a format
                that cannot be opened or upgraded.
            StorageError: The database cannot be written.
        """
        # Nothing may have to be written now, so ask for what changes need.
        if not os.access(self._directory, os.W_OK | os.X_OK):
            raise PermissionError(
                errno.EACCES, os.strerror(errno.EACCES), str(self._directory)
            )
        os.close(os.open(self._path, os.O_RDWR | os.O_CREAT, 0o600))
        self._path.chmod(0o600)
        with self._starting():
            sqlite_upgrade.start(self._path, self._directory)

    def summaries(self) -> list[api_models.TemplateSummary]:
        """Lists the templates that can be read, and logs each other row.

        Returns:
            Their summaries, newest first.
        """
        with self._transaction() as connection:
            # Text arrives as bytes, so that one that is not UTF-8 fails its
            # own row and not the whole query.
            connection.text_factory = bytes
            # A template whose version is missing is logged, not left out.
            rows = connection.execute(
                "SELECT templates.rowid, templates.id, templates.name,"
                " versions.uploaded_at, versions.sha256, versions.fields"
                " FROM templates LEFT JOIN versions"
                " ON versions.template_id = templates.id"
                " AND versions.number = templates.current_version"
                " WHERE templates.deleted_at IS NULL"
                " ORDER BY templates.updated_at DESC, templates.id DESC"
            ).fetchall()
        summaries = (_summary(row) for row in rows)
        return [summary for summary in summaries if summary is not None]

    def get(self, identifier: uuid.UUID) -> api_models.Template | Binned | None:
        """Reads one template.

        Returns:
            The template, that it is in the recycle bin, or None if there is
            none with this ID.
        """
        with self._transaction() as connection:
            if binned := _binned(connection, identifier):
                return binned
            row = connection.execute(
                f"{TEMPLATE_QUERY} WHERE templates.id = ?", (str(identifier),)
            ).fetchone()
            return None if row is None else sqlite_rows.template(row)

    def file_of(self, identifier: uuid.UUID) -> StoredFile | Binned | None:
        """Reads which file a template has.

        Returns:
            The file, that the template is in the recycle bin, or None if there
            is no template with this ID.
        """
        with self._transaction() as connection:
            if binned := _binned(connection, identifier):
                return binned
            row = connection.execute(
                "SELECT files.sha256, files.size FROM templates"
                " JOIN versions ON versions.template_id = templates.id"
                " AND versions.number = templates.current_version"
                " JOIN files USING (sha256) WHERE templates.id = ?",
                (str(identifier),),
            ).fetchone()
            return None if row is None else StoredFile(*row)

    @contextlib.contextmanager
    def change(self, sha256: str) -> Iterator[Change]:
        """Changes what uses one file, while nobody else does.

        Args:
            sha256: The fingerprint of the file.

        Yields:
            What can be done. All of it is saved when the block ends, or
            nothing if the block raises.

        Raises:
            StorageError: The database cannot be read or written.
        """
        # A block that raises must not be saved, and `writing` sees to that.
        # pylint: disable-next=contextmanager-generator-missing-cleanup
        with self.writing() as connection:
            yield Change(connection, sha256)

    def used_files(self) -> list[StoredFile]:
        """Reads which files something uses.

        Returns:
            The files.
        """
        with self._transaction() as connection:
            return used_files(connection)

    @contextlib.contextmanager
    def held(self) -> Iterator[Held]:
        """Keeps everybody else from changing the library.

        People can still read it.

        Yields:
            What can be done meanwhile.

        Raises:
            StorageError: The database cannot be read.
        """
        # Nothing is written, so there is nothing that a block that raises
        # could save.
        # pylint: disable-next=contextmanager-generator-missing-cleanup
        with self._changing, self._transaction("IMMEDIATE") as connection:
            yield Held(connection, self._path)

    def unused_files(self) -> list[str]:
        """Finds the records of files that nothing uses.

        The database is checked before its answer is believed. That takes long
        in a large library, so it is done only if there is an answer.

        Returns:
            Their fingerprints.

        Raises:
            UnreadableDatabaseError: There may be some, and the database is
                damaged.
        """
        with self._transaction() as connection:
            query = sqlite_format.of(connection).unused_files
            if connection.execute(query).fetchone() is None:
                return []
        with self.writing() as connection:
            sqlite_soundness.require(connection)
            return [sha256 for (sha256,) in connection.execute(query)]
