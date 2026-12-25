"""Keeps templates and their files in one SQLite database."""

from collections.abc import Iterator
import contextlib
import json
import pathlib
import sqlite3
import uuid

from app import api_models
from app import errors
from app.database import sqlite_format

FILE_NAME = "templates.sqlite3"
LOCK_TIMEOUT_SECONDS = 5.0
# A template as the API describes it, from the two tables.
_TEMPLATE = (
    "SELECT json_object('id', id, 'name', name, 'uploaded_at',"
    " uploaded_at, 'sha256', sha256, 'fields', json(fields), 'notices',"
    " json(notices)) FROM templates"
    " LEFT JOIN template_hashes ON template_id = id"
)


def _read_template(stored: str) -> api_models.Template:
    """Reads a template as the database holds it.

    A stored checkbox can lack `checked`, which the API always sends. It reads
    as unticked, so that the template still opens.

    Returns:
        The template.
    """
    template: object = json.loads(stored)
    # Anything of another shape is left for the model to reject.
    fields = template.get("fields") if isinstance(template, dict) else None
    for field in fields if isinstance(fields, list) else []:
        if isinstance(field, dict) and field.get("type") == "checkbox":
            field.setdefault("checked", False)
    return api_models.Template.model_validate(template)


def _why_not_started(
    directory: pathlib.Path, version: int, error: OSError | errors.StorageError
) -> str:
    """Says why the library cannot be opened, and what to do about it.

    Args:
        directory: The data directory.
        version: The library's format, or 0 if none was read.
        error: What went wrong.

    Returns:
        The message for the person who starts the app.
    """
    code = getattr(error.__cause__, "sqlite_errorcode", 0)
    # The low byte is the kind of an extended result code.
    if code & 0xFF == sqlite3.SQLITE_BUSY:
        return (
            f"Another copy of the app is using the library in {directory}."
            " Nothing was changed. Stop that copy, or wait until it has"
            " started, then start this one again."
        )
    if 0 < version < sqlite_format.SCHEMA_VERSION:
        return (
            f"The library in {directory} could not be upgraded: {error}."
            " Nothing was changed. If the disk is full, make room. Check that"
            " the app can write to the folder. Then start the app again."
        )
    return (
        f"Cannot use the data directory {directory}: {error}. Set "
        "DOCGEN_DATA_DIR to a directory this app can write to."
    )


class Database:
    """Reads and writes templates, one connection and transaction at a time."""

    def __init__(self, directory: pathlib.Path) -> None:
        """Sets where the data is kept.

        Args:
            directory: The data directory.
        """
        self._path = directory.absolute() / FILE_NAME

    @contextlib.contextmanager
    def _transaction(
        self, mode: str = "rw", lock: str = "DEFERRED"
    ) -> Iterator[sqlite3.Connection]:
        """Opens a connection and runs one transaction on it.

        Args:
            mode: "rw" fails on a missing file, "rwc" creates it.
            lock: "IMMEDIATE" takes the write lock before anything is read.

        Yields:
            The connection.

        Raises:
            StorageError: The database cannot be read or written, or holds
                values that cannot be read back.
        """
        try:
            connection = sqlite3.connect(
                f"{self._path.as_uri()}?mode={mode}",
                timeout=LOCK_TIMEOUT_SECONDS,
                uri=True,
                autocommit=True,
            )
            # Closing rolls back what is not committed. There is no rollback
            # statement whose own failure could replace the first error.
            with contextlib.closing(connection):
                # Keep temporary data, which may hold content, off the disk.
                connection.execute("PRAGMA temp_store = MEMORY")
                # Deleted templates are private documents, so overwrite them.
                connection.execute("PRAGMA secure_delete = ON")
                connection.execute(f"BEGIN {lock}")
                yield connection
                connection.execute("COMMIT")
        except (sqlite3.Error, ValueError) as error:
            raise errors.StorageError(str(error).partition("\n")[0]) from error

    def prepare(self) -> None:
        """Creates the data directory and library, or brings it up to date.

        Raises:
            StorageError: The directory cannot be used, another process holds
                the library, it cannot be upgraded, or a newer version of the
                app wrote it.
        """
        directory = self._path.parent
        version = 0
        try:
            directory.mkdir(mode=0o700, parents=True, exist_ok=True)
            with self._transaction("rwc", "IMMEDIATE") as connection:
                version = sqlite_format.read_version(connection)
                if version > sqlite_format.SCHEMA_VERSION:
                    raise errors.StorageError(
                        "a newer version of the app wrote it"
                    )
                sqlite_format.bring_up_to_date(connection)
        except (OSError, errors.StorageError) as error:
            raise errors.StorageError(
                _why_not_started(directory, version, error)
            ) from error

    def add(
        self, template: api_models.Template, content: bytes
    ) -> api_models.Template | None:
        """Stores a template and its file, unless the file is already stored.

        Args:
            template: The template as the API describes it.
            content: The uploaded file.

        Returns:
            None if the template was added, else the newest one of those that
            hold the same file.

        Raises:
            StorageError: The database cannot be read or written, or has the
                hash without its template.
        """
        described = template.model_dump(mode="json")
        with self._transaction() as connection:
            # Writing first takes the write lock, so that nobody can add or
            # delete this file until the transaction ends.
            added = connection.execute(
                "INSERT INTO template_hashes SELECT ?, ? WHERE NOT EXISTS"
                " (SELECT 1 FROM template_hashes WHERE sha256 = ?)",
                (described["id"], template.sha256, template.sha256),
            )
            if added.rowcount == 0:
                row = connection.execute(
                    f"{_TEMPLATE} WHERE sha256 = ?"
                    " ORDER BY uploaded_at DESC, templates.rowid DESC LIMIT 1",
                    (template.sha256,),
                ).fetchone()
                if row is None:
                    raise errors.StorageError("a hash has no template")
                return _read_template(row[0])
            connection.execute(
                "INSERT INTO templates VALUES (?, ?, ?, ?, ?, ?)",
                (
                    described["id"],
                    template.name,
                    template.uploaded_at.isoformat(timespec="microseconds"),
                    json.dumps(described["fields"]),
                    json.dumps(described["notices"]),
                    content,
                ),
            )
            return None

    def summaries(self) -> list[api_models.TemplateSummary]:
        """Lists the templates.

        Returns:
            Every template's summary, newest first.
        """
        with self._transaction() as connection:
            rows = connection.execute(
                "SELECT json_object('id', id, 'name', name, 'uploaded_at',"
                " uploaded_at, 'sha256', sha256, 'field_count',"
                " json_array_length(fields)) FROM templates"
                " LEFT JOIN template_hashes ON template_id = id"
                " ORDER BY uploaded_at DESC, templates.rowid DESC"
            ).fetchall()
            return [
                api_models.TemplateSummary.model_validate_json(row[0])
                for row in rows
            ]

    def get(self, identifier: uuid.UUID) -> api_models.Template | None:
        """Reads one template.

        Returns:
            The template, or None if there is none with this ID.
        """
        with self._transaction() as connection:
            row = connection.execute(
                f"{_TEMPLATE} WHERE id = ?", (str(identifier),)
            ).fetchone()
            if row is None:
                return None
            return _read_template(row[0])

    def content(self, identifier: uuid.UUID) -> bytes | None:
        """Reads the file of one template.

        Returns:
            The file, or None if there is no template with this ID.
        """
        with self._transaction() as connection:
            row = connection.execute(
                "SELECT content FROM templates WHERE id = ?",
                (str(identifier),),
            ).fetchone()
            if row is None:
                return None
            content: bytes = row[0]
            return content

    def delete(self, identifier: uuid.UUID) -> bool:
        """Deletes one template.

        Returns:
            True if there was one with this ID.
        """
        with self._transaction() as connection:
            cursor = connection.execute(
                "DELETE FROM templates WHERE id = ?", (str(identifier),)
            )
            connection.execute(
                "DELETE FROM template_hashes WHERE template_id = ?",
                (str(identifier),),
            )
            return cursor.rowcount == 1
