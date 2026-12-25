"""Stores templates in one SQLite file."""

from collections.abc import Iterator
import contextlib
import json
import pathlib
import sqlite3
import uuid

from app import api_models

FILE_NAME = "templates.sqlite3"
SCHEMA_VERSION = 1
LOCK_TIMEOUT_SECONDS = 5.0
_CREATE = """
CREATE TABLE IF NOT EXISTS templates (
  id TEXT PRIMARY KEY,
  name TEXT NOT NULL,
  uploaded_at TEXT NOT NULL,
  fields TEXT NOT NULL,
  notices TEXT NOT NULL,
  content BLOB NOT NULL
) STRICT
"""


class StorageError(Exception):
    """The store cannot be read or written."""


class TemplateStore:
    """Reads and writes templates, one connection and transaction at a time."""

    def __init__(self, directory: pathlib.Path) -> None:
        """Sets where the data is kept.

        Args:
            directory: The data directory.
        """
        self._path = directory.absolute() / FILE_NAME

    @contextlib.contextmanager
    def _transaction(self, mode: str = "rw") -> Iterator[sqlite3.Connection]:
        """Opens a connection and runs one transaction on it.

        Args:
            mode: "rw" fails on a missing file, "rwc" creates it.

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
            with contextlib.closing(connection):
                # Keep temporary data, which may hold content, off the disk.
                connection.execute("PRAGMA temp_store = MEMORY")
                # Deleted templates are private documents, so overwrite them.
                connection.execute("PRAGMA secure_delete = ON")
                connection.autocommit = False
                with connection:
                    yield connection
        except (sqlite3.Error, ValueError) as error:
            raise StorageError(str(error).partition("\n")[0]) from error

    def prepare(self) -> None:
        """Creates the data directory and table if they are missing.

        Raises:
            StorageError: The directory cannot be used, or a newer version of
                the app wrote it.
        """
        directory = self._path.parent
        try:
            directory.mkdir(mode=0o700, parents=True, exist_ok=True)
            with self._transaction("rwc") as connection:
                row = connection.execute("PRAGMA user_version").fetchone()
                if row[0] > SCHEMA_VERSION:
                    raise StorageError("a newer version of the app wrote it")
                connection.execute(_CREATE)
                # Writing on every start finds a read-only store early.
                connection.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")
        except (OSError, StorageError) as error:
            raise StorageError(
                f"Cannot use the data directory {directory}: {error}. Set "
                "DOCGEN_DATA_DIR to a directory this app can write to."
            ) from error

    def add(self, template: api_models.Template, content: bytes) -> None:
        """Stores a template and its file.

        Args:
            template: The template as the API describes it.
            content: The uploaded file.
        """
        described = template.model_dump(mode="json")
        with self._transaction() as connection:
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

    def summaries(self) -> list[api_models.TemplateSummary]:
        """Lists the templates.

        Returns:
            Every template's summary, newest first.
        """
        with self._transaction() as connection:
            rows = connection.execute(
                "SELECT json_object('id', id, 'name', name, 'uploaded_at',"
                " uploaded_at, 'field_count', json_array_length(fields))"
                " FROM templates ORDER BY uploaded_at DESC, rowid DESC"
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
                "SELECT json_object('id', id, 'name', name, 'uploaded_at',"
                " uploaded_at, 'fields', json(fields), 'notices',"
                " json(notices)) FROM templates WHERE id = ?",
                (str(identifier),),
            ).fetchone()
            if row is None:
                return None
            return api_models.Template.model_validate_json(row[0])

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
            return cursor.rowcount == 1
