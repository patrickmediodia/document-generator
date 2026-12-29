"""Uploads to an application and looks into its database."""

from collections.abc import Callable, Iterator
import contextlib
import datetime
import hashlib
import os
import pathlib
import signal
import sqlite3
import subprocess
import sys
import uuid

import apps
import documents
from fastapi import testclient
import httpx2
import pytest
from sqlalchemy import orm
import statements

from app import api_models
from app import errors
from app.library import file_folder
from app.library import template_store
from app.library.database import operations
from app.library.database.sqlite import adapter as sqlite_adapter

LETTER = documents.docx(documents.paragraph("{{a}}"))
DOCX = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"


def client(directory: pathlib.Path) -> testclient.TestClient:
    """Builds a client of an application, which starts when it is entered.

    Returns:
        The client.
    """
    return testclient.TestClient(
        apps.create(directory), base_url="http://localhost"
    )


def upload(
    of: testclient.TestClient,
    content: bytes = LETTER,
    filename: str = "a.docx",
) -> httpx2.Response:
    """Uploads a file.

    Returns:
        The response.
    """
    return of.post(
        "/api/templates",
        params={"filename": filename},
        content=content,
        headers={"content-type": DOCX},
    )


def open_database(
    directory: pathlib.Path, name: str = "templates.sqlite3"
) -> sqlite3.Connection:
    """Opens a database beside the application, saving each statement at once.

    Returns:
        The connection, which the caller closes.
    """
    return sqlite3.connect(directory / name, autocommit=True)


def query(
    directory: pathlib.Path,
    sql: str,
    *values: str,
    name: str = "templates.sqlite3",
) -> list[tuple[object, ...]]:
    """Runs one statement on the database, beside the application.

    Returns:
        The rows.
    """
    with contextlib.closing(open_database(directory, name)) as database:
        return database.execute(sql, values).fetchall()


# Kept from before a test watches connections, so that looking is not seen.
real_connect = sqlite3.connect


def is_held(directory: pathlib.Path) -> bool:
    """Looks whether somebody keeps others from changing the library.

    Returns:
        True if a change could not start now.

    Raises:
        OperationalError: It cannot be looked at.
    """
    path = directory / "templates.sqlite3"
    with contextlib.closing(
        real_connect(path, timeout=0, autocommit=True)
    ) as database:
        try:
            database.execute("BEGIN IMMEDIATE")
        except sqlite3.OperationalError as error:
            if error.sqlite_errorcode != sqlite3.SQLITE_BUSY:
                raise
            return True
    return False


def store(
    directory: pathlib.Path, limit_bytes: int = 1024**3
) -> template_store.TemplateStore:
    """Opens the store of a data directory, as the application does.

    Returns:
        The store, which has not started.
    """
    return template_store.TemplateStore(
        sqlite_adapter.database(directory),
        file_folder.FileFolder(directory),
        limit_bytes,
    )


def file_path(directory: pathlib.Path, sha256: str) -> pathlib.Path:
    """Says where a library keeps a file.

    Returns:
        The path.
    """
    return directory / "files" / sha256[:2] / sha256


def templates_without_their_file(directory: pathlib.Path) -> list[str]:
    """Finds templates whose file is missing or holds other bytes.

    Returns:
        Their fingerprints.
    """
    broken = []
    for (sha256,) in query(directory, "SELECT sha256 FROM versions"):
        assert isinstance(sha256, str)
        path = file_path(directory, sha256)
        if (
            not path.is_file()
            or hashlib.sha256(path.read_bytes()).hexdigest() != sha256
        ):
            broken.append(sha256)
    return broken


def leftovers(directory: pathlib.Path) -> set[str]:
    """Finds records and files that no template uses.

    Returns:
        Their names.
    """
    used = {row[0] for row in query(directory, "SELECT sha256 FROM versions")}
    recorded = {row[0] for row in query(directory, "SELECT sha256 FROM files")}
    on_disk = {path.name for path in (directory / "files").glob("??/*")}
    return {str(name) for name in (recorded | on_disk) - used}


def _after_each_connect[**Parameters](
    patch: pytest.MonkeyPatch,
    real: Callable[Parameters, sqlite3.Connection],
    then: Callable[[str, sqlite3.Connection], None],
) -> None:
    def connect(
        *args: Parameters.args, **kwargs: Parameters.kwargs
    ) -> sqlite3.Connection:
        connection = real(*args, **kwargs)
        then(str(args[0]), connection)
        return connection

    patch.setattr(sqlite3, "connect", connect)


def record_connections(
    monkeypatch: pytest.MonkeyPatch,
) -> list[sqlite3.Connection]:
    """Keeps every connection that is opened from now on.

    Returns:
        The list that grows, the newest connection last.
    """
    opened: list[sqlite3.Connection] = []
    _after_each_connect(
        monkeypatch,
        sqlite3.connect,
        lambda _, connection: opened.append(connection),
    )
    return opened


def leave_a_journal(connection: sqlite3.Connection) -> None:
    """Makes SQLite write into the database file before the change is saved.

    A process that is killed now leaves what one that is killed while saving
    leaves: a half changed database, and the journal that undoes it.
    """
    connection.execute("PRAGMA cache_size = 1")
    connection.execute("CREATE TABLE spilled (bytes BLOB)")
    connection.execute("INSERT INTO spilled VALUES (zeroblob(100000))")


def use_a_small_cache(connection: object) -> None:
    """Lets SQLite write into the database file before a change is saved."""
    assert isinstance(connection, sqlite3.Connection)
    sqlite3.Connection.execute(connection, "PRAGMA cache_size = 1")


def limit_pages(patch: pytest.MonkeyPatch, pages: int) -> None:
    """Lets no database file grow beyond a number of pages, as a full disk."""

    def limit(database: str, connection: sqlite3.Connection) -> None:
        if database != ":memory:":
            connection.execute(f"PRAGMA max_page_count = {pages}")

    _after_each_connect(patch, sqlite3.connect, limit)


def disk_failure() -> sqlite3.OperationalError:
    """Makes what SQLite raises when the disk fails.

    Returns:
        The error.
    """
    error = sqlite3.OperationalError("disk I/O error")
    error.sqlite_errorcode = sqlite3.SQLITE_IOERR
    return error


def change_without_saving(connection: sqlite3.Connection) -> None:
    """Removes every second template, written to the file but not saved."""
    connection.execute("PRAGMA cache_size = 1")
    connection.execute("BEGIN IMMEDIATE")
    connection.execute("DELETE FROM templates WHERE rowid % 2 = 0")
    connection.execute("CREATE TABLE spilled (bytes BLOB)")
    connection.execute("INSERT INTO spilled VALUES (zeroblob(100000))")


def template(
    content: bytes,
    name: str = "Template",
    uploaded_at: datetime.datetime | None = None,
) -> api_models.Template:
    """Describes a file as a template without fields or notices.

    Returns:
        The template, with a new ID, uploaded now unless a time is given.
    """
    return api_models.Template(
        may_delete=True,
        uploaded_by=None,
        id=uuid.uuid4(),
        name=name,
        uploaded_at=uploaded_at or datetime.datetime.now(datetime.UTC),
        sha256=hashlib.sha256(content).hexdigest(),
        fields=[],
        notices=[],
    )


def add_large_templates(directory: pathlib.Path) -> None:
    """Creates a library with five templates whose files are 5 MB each."""
    library = store(directory)
    library.prepare()
    for number in range(5):
        content = bytes([number]) * 5 * 1024 * 1024
        library.add(template(content, "Large"), content)


# Its own process, because the app's tests make theirs unreadable.
_COUNT_READS = """
import pathlib, sys
import stores

def bytes_read():
    return int(pathlib.Path("/proc/self/io").read_text().split()[1])

store = stores.store(pathlib.Path(sys.argv[1]))
before = bytes_read()
getattr(store, sys.argv[2])()
print(bytes_read() - before)
"""


def bytes_read_by(directory: pathlib.Path, method: str) -> int:
    """Counts what a method of the store reads. Only Linux can count it.

    Returns:
        The number of bytes.
    """
    counted = subprocess.run(
        [sys.executable, "-c", _COUNT_READS, str(directory), method],
        env={**os.environ, "PYTHONPATH": os.pathsep.join(sys.path)},
        cwd=pathlib.Path(__file__).resolve().parents[3],
        check=True,
        capture_output=True,
        text=True,
    )
    return int(counted.stdout)


def refuse_to_save(patch: pytest.MonkeyPatch) -> None:
    """Lets every change of a database fail when it is saved, as a full disk."""

    def before(connection: sqlite3.Connection, sql: str) -> None:
        del connection
        if sql == "COMMIT":
            error = sqlite3.OperationalError("database or disk is full")
            error.sqlite_errorcode = sqlite3.SQLITE_FULL
            raise error

    statements.before_each(patch, before)


def kill_when_saving(patch: pytest.MonkeyPatch, *, journal: bool) -> None:
    """Lets the next change of a database be its process's last step.

    Args:
        patch: Undoes this.
        journal: True if SQLite has written part of the change into the file.
    """

    def before(connection: sqlite3.Connection, sql: str) -> None:
        if sql == "COMMIT":
            if journal:
                leave_a_journal(connection)
            os.kill(os.getpid(), signal.SIGKILL)

    statements.before_each(patch, before)


def report_failure_after_writing(patch: pytest.MonkeyPatch) -> None:
    """Makes each change report a failure although it was saved."""
    real = operations.Database.writing

    @contextlib.contextmanager
    def reported(database: operations.Database) -> Iterator[orm.Session]:
        with real(database) as session:
            yield session
        raise errors.StorageError("reported")

    patch.setattr(operations.Database, "writing", reported)


def before_the_next_change(
    patch: pytest.MonkeyPatch, act: Callable[[], None]
) -> None:
    """Lets something happen before the next change gets its turn.

    Args:
        patch: Undoes this.
        act: What happens. Its own changes are not held up.
    """
    real = operations.Database.writing

    @contextlib.contextmanager
    def later(database: operations.Database) -> Iterator[orm.Session]:
        patch.setattr(operations.Database, "writing", real)
        act()
        with real(database) as session:
            yield session

    patch.setattr(operations.Database, "writing", later)
