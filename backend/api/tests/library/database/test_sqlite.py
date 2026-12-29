"""Tests what only the SQLite database does: its file, locks and damage."""

from collections.abc import Callable
import contextlib
import datetime
import logging
import pathlib
import sqlite3
from unittest import mock
import uuid

import backups
import documents
from fastapi import testclient
import pytest
import statements
import stores

from app import errors
from app.library.database import bin_operations
from app.library.database.sqlite import adapter as sqlite_adapter
from app.library.database.sqlite import connection as sqlite_connection
from app.library.database.sqlite import table_format


def _upload(
    client: testclient.TestClient, content: bytes = stores.LETTER
) -> int:
    return stores.upload(client, content).status_code


def test_keeps_the_library_across_a_restart(
    data_directory: pathlib.Path,
) -> None:
    """Checks what a second start finds, and the format number."""
    with stores.client(data_directory) as client:
        assert _upload(client) == 201
        before: object = client.get("/api/templates").json()

    with stores.client(data_directory) as client:
        assert client.get("/api/templates").json() == before

    assert stores.query(data_directory, "PRAGMA user_version") == [(5,)]
    assert data_directory.stat().st_mode & 0o777 == 0o700


def test_overwrites_deleted_details(data_directory: pathlib.Path) -> None:
    """Checks that no detail of a deleted template stays in the database."""
    database = data_directory / "templates.sqlite3"
    with stores.client(data_directory) as client:
        response = stores.upload(client, filename="Marker4711.docx")
        template: object = response.json()
        assert isinstance(template, dict)
        digest = str(template["sha256"])
        assert b"Marker4711" in database.read_bytes()
        assert digest.encode() in database.read_bytes()

        identifier = template["id"]
        client.delete(f"/api/templates/{identifier}")
        deleted = client.delete(f"/api/recycle-bin/{identifier}")

    assert deleted.status_code == 204
    assert not stores.file_path(data_directory, digest).exists()
    assert b"Marker4711" not in database.read_bytes()
    assert b"marker4711" not in database.read_bytes()
    assert digest.encode() not in database.read_bytes()


def test_uses_the_settings_that_keep_data_safe(
    data_directory: pathlib.Path,
) -> None:
    """Checks every connection: flushed folders, and references that hold."""
    stores.store(data_directory).prepare()

    path = data_directory / "templates.sqlite3"
    with sqlite_connection.transaction(path) as session:
        connection = sqlite_connection.raw(session)
        for pragma, value in (
            ("synchronous", 3),
            ("foreign_keys", 1),
            ("secure_delete", 1),
        ):
            answer = connection.execute(f"PRAGMA {pragma}").fetchone()
            assert answer == (value,), pragma


def test_refuses_a_sqlite_that_does_not_flush_folders(
    data_directory: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Checks that the refusal creates nothing."""
    # Answers like a SQLite that was built with DISABLE_DIRSYNC.
    connection = mock.MagicMock()
    answer = connection.execute.return_value
    answer.fetchall.return_value = [("DISABLE_DIRSYNC",)]
    answer.fetchone.return_value = (3,)
    monkeypatch.setattr(sqlite3, "connect", mock.Mock(return_value=connection))

    with pytest.raises(errors.StartError) as failure:
        stores.store(data_directory).prepare()

    assert str(failure.value) == (
        "This Python has a SQLite that can lose templates in a power cut."
        " Nothing was changed. Run `uv python install 3.14`, then start the app"
        " with `uv run --managed-python`, or use its container."
    )
    assert not data_directory.exists()


def test_a_failed_upload_answers_that_the_store_is_unavailable(
    client: testclient.TestClient, data_directory: pathlib.Path
) -> None:
    """Checks a write that fails inside its transaction."""
    stores.query(
        data_directory,
        "CREATE TRIGGER refuse AFTER INSERT ON templates"
        " BEGIN SELECT RAISE(ABORT, 'disk trouble'); END",
    )

    assert _upload(client) == 503

    stores.query(data_directory, "DROP TRIGGER refuse")
    assert _upload(client) == 201


def test_a_locked_store_is_unavailable(
    client: testclient.TestClient,
    data_directory: pathlib.Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Checks a store that another process holds."""
    monkeypatch.setattr(sqlite_connection, "LOCK_TIMEOUT_SECONDS", 0.05)
    path = data_directory / "templates.sqlite3"
    with contextlib.closing(sqlite3.connect(path)) as other:
        other.execute("BEGIN EXCLUSIVE")

        assert _upload(client) == 503
        assert client.get("/api/templates").status_code == 503

        other.rollback()
    assert _upload(client) == 201


def test_a_damaged_row_is_unavailable(
    client: testclient.TestClient, data_directory: pathlib.Path
) -> None:
    """Checks stored data that cannot be read back."""
    assert _upload(client) == 201
    stores.query(data_directory, "UPDATE versions SET fields = '[{}]'")
    identifier = stores.query(data_directory, "SELECT id FROM templates")[0][0]

    assert client.get(f"/api/templates/{identifier}").status_code == 503


@pytest.mark.parametrize(
    "spoil",
    [
        "UPDATE versions SET fields = 'private words' WHERE rowid = 1",
        "UPDATE versions SET fields = '5' WHERE rowid = 1",
        "UPDATE templates SET name = CAST(x'ff' AS TEXT) WHERE rowid = 1",
        "UPDATE versions SET uploaded_at = 'private words' WHERE rowid = 1",
        "UPDATE templates SET id = 'no id' WHERE rowid = 1",
        (
            "UPDATE versions SET fields = replace(hex(zeroblob(50000)),"
            " '0', '[') WHERE rowid = 1"
        ),
    ],
)
def test_the_list_leaves_out_a_row_that_cannot_be_read(
    client: testclient.TestClient,
    data_directory: pathlib.Path,
    caplog: pytest.LogCaptureFixture,
    spoil: str,
) -> None:
    """Checks that the other templates are listed, and the row is named."""
    assert _upload(client) == 201
    other = documents.docx(documents.paragraph("{{b}}"))
    assert stores.upload(client, other, "Other.docx").status_code == 201
    stores.query(data_directory, spoil)

    response = client.get("/api/templates")

    assert response.status_code == 200
    payload: object = response.json()
    assert isinstance(payload, dict)
    assert [each["name"] for each in payload["templates"]] == ["Other"]
    assert "leaves out the template with id" in caplog.text
    assert "private words" not in caplog.text


def test_a_name_that_is_not_utf_8_stays_out_of_the_log(
    client: testclient.TestClient,
    data_directory: pathlib.Path,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Checks opening and uploading again, which SQLite's error would quote."""
    assert _upload(client) == 201
    identifier = stores.query(data_directory, "SELECT id FROM templates")[0][0]
    # "private words", then a byte that no UTF-8 text holds.
    stores.query(
        data_directory,
        "UPDATE templates SET name = CAST(x'7072697661746520776f726473ff'"
        " AS TEXT)",
    )

    assert client.get(f"/api/templates/{identifier}").status_code == 503
    assert _upload(client) == 503
    assert "a stored value cannot be read (OperationalError)" in caplog.text
    assert "`check library`" in caplog.text
    assert "private words" not in caplog.text


def test_refuses_to_start_with_data_from_a_newer_version(
    data_directory: pathlib.Path,
) -> None:
    """Checks that newer data is left alone."""
    data_directory.mkdir()
    newer = table_format.SCHEMA_VERSION + 1
    stores.query(data_directory, f"PRAGMA user_version = {newer}")

    with (
        pytest.raises(errors.StartError) as failure,
        stores.client(data_directory),
    ):
        pass

    assert str(failure.value) == (
        f"Cannot open the library in {data_directory}: a newer version of the"
        " app wrote it. Start that version."
    )

    assert stores.query(data_directory, "PRAGMA user_version") == [(newer,)]
    assert not stores.query(data_directory, "SELECT name FROM sqlite_master")


_TEST_VERSION = (
    "The library in {} was made by a test version of the app and cannot be"
    " opened. Nothing was changed. Set DOCGEN_DATA_DIR to an empty folder, or"
    " use a new volume for the container. Then upload the templates again."
)
_BEFORE_RELEASE = (
    "The library in {} was made before version 0.1.0 of the app, which this"
    " version cannot open. Nothing was changed. Start version 0.1.0 once,"
    " which upgrades the library, then start this version again."
)


@pytest.mark.parametrize(
    ("version", "message"),
    [(1, _TEST_VERSION), (2, _TEST_VERSION), (3, _BEFORE_RELEASE)],
)
def test_refuses_an_older_format_and_changes_nothing(
    data_directory: pathlib.Path, version: int, message: str
) -> None:
    """Checks a library that an older version of the app made."""
    data_directory.mkdir(mode=0o755)
    stores.query(data_directory, "CREATE TABLE templates (content BLOB)")
    stores.query(data_directory, "INSERT INTO templates VALUES (x'00')")
    stores.query(data_directory, f"PRAGMA user_version = {version}")
    database = data_directory / "templates.sqlite3"
    stored = data_directory / "files" / "ab" / ("ab" * 32)
    stored.parent.mkdir(parents=True)
    stored.write_bytes(b"a stored file")
    before = database.read_bytes(), database.stat().st_mode

    with pytest.raises(errors.StartError) as failure:
        stores.store(data_directory).prepare()

    assert str(failure.value) == message.format(data_directory)
    assert (database.read_bytes(), database.stat().st_mode) == before
    assert stored.read_bytes() == b"a stored file"
    assert sorted(data_directory.rglob("*")) == sorted(
        [database, stored, stored.parent, stored.parent.parent]
    )


def test_says_that_the_library_is_in_use(
    data_directory: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Checks a start while another copy holds the library."""
    stores.store(data_directory).prepare()
    monkeypatch.setattr(sqlite_connection, "LOCK_TIMEOUT_SECONDS", 0.05)
    path = data_directory / "templates.sqlite3"

    with contextlib.closing(sqlite3.connect(path, autocommit=True)) as other:
        other.execute("BEGIN EXCLUSIVE")
        with pytest.raises(errors.StartError) as failure:
            stores.store(data_directory).prepare()

    assert str(failure.value) == (
        f"Another copy of the app is using the library in {data_directory}."
        " Stop that copy, or wait until it has started, then start this one"
        " again."
    )


def test_refuses_a_database_of_something_else(
    data_directory: pathlib.Path,
) -> None:
    """Checks a database that has tables and no format number."""
    data_directory.mkdir()
    stores.query(data_directory, "CREATE TABLE other (x)")

    with pytest.raises(errors.StartError) as failure:
        stores.store(data_directory).prepare()

    assert str(failure.value) == (
        f"Cannot open the library in {data_directory}: its database belongs to"
        " something else. Set DOCGEN_DATA_DIR to an empty folder, or use a new"
        " volume for the container."
    )

    assert stores.query(data_directory, "SELECT name FROM sqlite_master") == [
        ("other",)
    ]


def _a_file(directory: pathlib.Path) -> None:
    directory.write_text("not a directory", encoding="utf-8")


def _not_a_database(directory: pathlib.Path) -> None:
    directory.mkdir()
    (directory / "templates.sqlite3").write_bytes(b"not a database" * 100)


def _read_only(directory: pathlib.Path) -> None:
    with stores.client(directory):
        pass
    (directory / "templates.sqlite3").chmod(0o400)
    directory.chmod(0o500)


@pytest.mark.parametrize("spoil", [_a_file, _not_a_database, _read_only])
def test_refuses_to_start_with_an_unusable_directory(
    data_directory: pathlib.Path, spoil: Callable[[pathlib.Path], None]
) -> None:
    """Checks that the problem is found at startup, not at the first upload."""
    spoil(data_directory)
    try:
        with (
            pytest.raises(errors.StorageError) as failure,
            stores.client(data_directory),
        ):
            pass
        # The advice also fits a container, where no setting can help.
        assert "restore a saved copy" in str(failure.value)
        assert "Cannot open the library in" in str(failure.value)
        # Another directory would look like the loss of every template.
        assert "DOCGEN_DATA_DIR" not in str(failure.value)
    finally:
        if data_directory.is_dir():
            data_directory.chmod(0o700)


def test_a_missing_database_is_not_replaced_by_an_empty_one(
    client: testclient.TestClient, data_directory: pathlib.Path
) -> None:
    """Checks that a lost file is reported rather than hidden."""
    path = data_directory / "templates.sqlite3"
    moved = path.with_name("moved")
    path.rename(moved)

    assert client.get("/api/templates").status_code == 503
    assert not path.exists()

    moved.rename(path)
    assert client.get("/api/templates").status_code == 200


def test_no_room_is_told_apart(data_directory: pathlib.Path) -> None:
    """Checks what SQLite answers when the database may not grow."""
    stores.store(data_directory).prepare()
    path = data_directory / "templates.sqlite3"

    with (
        pytest.raises(errors.DiskFullError),
        sqlite_connection.transaction(path) as session,
    ):
        connection = sqlite_connection.raw(session)
        connection.execute("PRAGMA max_page_count = 1")
        connection.execute("CREATE TABLE spilled AS SELECT zeroblob(100000)")


@pytest.mark.parametrize(
    "spoil",
    [
        # "Marker4711", then a byte that no UTF-8 text holds.
        "UPDATE templates SET name = CAST(x'4d61726b657234373131ff' AS TEXT)",
        "UPDATE versions SET fields = 'Marker4711'",
        (
            "CREATE TRIGGER refuse BEFORE UPDATE ON templates"
            " BEGIN SELECT RAISE(ABORT, 'trouble'); END"
        ),
        "DROP TABLE versions",
    ],
    ids=["not UTF-8", "not JSON", "refused change", "missing table"],
)
def test_no_database_error_puts_a_name_in_the_log(
    client: testclient.TestClient,
    data_directory: pathlib.Path,
    caplog: pytest.LogCaptureFixture,
    spoil: str,
) -> None:
    """Searches every logger, also SQLAlchemy's, after each operation."""
    caplog.set_level(logging.DEBUG)
    assert stores.upload(client, filename="Marker4711.docx").status_code == 201
    identifier = stores.query(data_directory, "SELECT id FROM templates")[0][0]
    stores.query(data_directory, spoil)

    client.get("/api/templates")
    client.get(f"/api/templates/{identifier}")
    _upload(client)
    client.delete(f"/api/templates/{identifier}")
    client.post(f"/api/recycle-bin/{identifier}/restore")
    client.get("/api/recycle-bin")

    logged = [
        caplog.handler.format(record)
        for record in caplog.records
        # The test's own client logs the address that it asks for.
        if not record.name.startswith("httpx")
    ]
    assert logged
    assert not [line for line in logged if "arker4711" in line]


@pytest.mark.parametrize("version", [3, table_format.SCHEMA_VERSION + 1])
def test_preparing_changes_nothing_in_a_library_of_another_format(
    data_directory: pathlib.Path, version: int
) -> None:
    """Checks the second look, after which tables are created."""
    data_directory.mkdir()
    stores.query(data_directory, f"PRAGMA user_version = {version}")
    database = data_directory / "templates.sqlite3"
    before = database.read_bytes()

    with pytest.raises(errors.StartError):
        sqlite_adapter.database(data_directory).prepare()

    assert database.read_bytes() == before


@pytest.mark.parametrize(
    "change",
    [
        lambda in_the_bin, identifier: in_the_bin.move(
            identifier, datetime.datetime.now(datetime.UTC)
        ),
        lambda in_the_bin, identifier: in_the_bin.restore(identifier),
        lambda in_the_bin, identifier: in_the_bin.remove(identifier),
        lambda in_the_bin, _: in_the_bin.count_day(datetime.date.today, 30),
    ],
    ids=["move", "restore", "remove", "count a day"],
)
def test_the_recycle_bin_makes_each_change_in_one(
    data_directory: pathlib.Path,
    monkeypatch: pytest.MonkeyPatch,
    change: Callable[[bin_operations.Bin, uuid.UUID], object],
) -> None:
    """Checks that nobody can change the library in between.

    The write lock is taken before anything is read, and kept until the end.
    """
    store = stores.store(data_directory)
    store.prepare()
    template = store.add(stores.template(b"file"), b"file")
    in_the_bin = bin_operations.Bin(store.database)
    in_the_bin.move(template.id, datetime.datetime.now(datetime.UTC))
    bounds: list[str] = []

    def before(connection: sqlite3.Connection, sql: str) -> None:
        del connection
        if sql.startswith(("BEGIN", "COMMIT")):
            bounds.append(sql)

    statements.before_each(monkeypatch, before)

    change(in_the_bin, template.id)

    assert bounds == ["BEGIN IMMEDIATE", "COMMIT"]


def _release(directory: pathlib.Path) -> None:
    store = stores.store(directory)
    store.prepare()
    store.add(stores.template(b"original"), b"original")
    stores.query(directory, "DROP INDEX templates_uploaded_by")
    stores.query(directory, "ALTER TABLE templates DROP COLUMN uploaded_by")
    stores.query(directory, "DROP TABLE people")
    stores.query(directory, "PRAGMA user_version = 4")
    stores.query(directory, "VACUUM")


@pytest.mark.parametrize(
    "stop",
    [
        "BEGIN IMMEDIATE",
        "CREATE TABLE people",
        "ALTER TABLE templates",
        "CREATE INDEX templates_uploaded_by",
        "PRAGMA user_version = 5",
        "COMMIT",
    ],
)
def test_interrupted_upgrade(
    data_directory: pathlib.Path, stop: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    """An interruption leaves the old database and files intact."""
    _release(data_directory)
    path = data_directory / sqlite_adapter.FILE_NAME
    before = path.read_bytes()

    def interrupt(_: sqlite3.Connection, sql: str) -> None:
        if sql.strip().startswith(stop):
            raise RuntimeError("interrupted")

    with monkeypatch.context() as patch:
        statements.before_each(patch, interrupt)
        with pytest.raises(RuntimeError, match="interrupted"):
            sqlite_adapter.Adapter(data_directory).prepare()

    assert path.read_bytes() == before
    store = stores.store(data_directory)
    store.prepare()
    assert stores.query(data_directory, "PRAGMA user_version") == [(5,)]
    assert store.content(store.summaries()[0].id) == b"original"


def test_full_disk(
    data_directory: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """SQLite cannot allocate another page, and keeps format 4 intact."""
    _release(data_directory)
    path = data_directory / sqlite_adapter.FILE_NAME
    before = path.read_bytes()

    def limit(connection: sqlite3.Connection, sql: str) -> None:
        if sql.startswith("BEGIN IMMEDIATE"):
            pages = connection.execute("PRAGMA page_count").fetchone()[0]
            connection.execute(f"PRAGMA max_page_count = {pages}")

    statements.before_each(monkeypatch, limit)
    with pytest.raises(errors.DiskFullError):
        sqlite_adapter.Adapter(data_directory).prepare()
    assert path.read_bytes() == before


def test_damaged_release(data_directory: pathlib.Path) -> None:
    """An existing broken reference stops the upgrade."""
    _release(data_directory)
    stores.query(data_directory, "DELETE FROM files")
    path = data_directory / sqlite_adapter.FILE_NAME
    before = path.read_bytes()
    with pytest.raises(errors.UnreadableDatabaseError):
        sqlite_adapter.Adapter(data_directory).prepare()
    assert path.read_bytes() == before


def test_release_copy(folders: backups.Folders) -> None:
    """Saves before upgrading and restores both formats over one another."""
    _release(folders.data)
    release = folders.save()
    assert folders.run("check", release).code == 0
    store = stores.store(folders.data)
    store.prepare()
    store.add(stores.template(b"new"), b"new")
    upgraded = folders.save()
    assert folders.run("restore", release).code == 0
    assert stores.query(folders.data, "PRAGMA user_version") == [(4,)]
    store.prepare()
    assert backups.contents(folders.data) == {b"original"}
    assert folders.run("restore", upgraded).code == 0
    assert backups.contents(folders.data) == {b"original", b"new"}
