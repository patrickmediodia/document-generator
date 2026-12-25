"""Tests what is kept on disk and how the store's failures are reported."""

from collections.abc import Callable
from concurrent import futures
import contextlib
import pathlib
import shutil
import sqlite3
import zipfile

import documents
from fastapi import testclient
import pytest
import stores

from app import config
from app import errors
from app.database import sqlite
from app.database import sqlite_format

LETTER = stores.LETTER


def _client(directory: pathlib.Path) -> testclient.TestClient:
    return stores.client(directory)


def _upload(client: testclient.TestClient, content: bytes = LETTER) -> int:
    return stores.upload(client, content).status_code


def _database(directory: pathlib.Path, sql: str) -> list[tuple[object, ...]]:
    return stores.query(directory, sql)


def test_keeps_the_exact_file_across_a_restart(
    data_directory: pathlib.Path,
) -> None:
    """Checks the stored bytes and the schema version."""
    with _client(data_directory) as client:
        assert _upload(client) == 201
        before: object = client.get("/api/templates").json()

    with _client(data_directory) as client:
        assert client.get("/api/templates").json() == before

    assert _database(data_directory, "SELECT content FROM templates") == [
        (LETTER,)
    ]
    assert _database(data_directory, "PRAGMA user_version") == [(2,)]
    assert data_directory.stat().st_mode & 0o777 == 0o700


def test_overwrites_a_deleted_template(data_directory: pathlib.Path) -> None:
    """Checks that no copy of a deleted file stays in the database."""
    marker = b"Marker4711" * 2_000
    content = documents.docx(
        documents.paragraph("{{a}}"),
        parts={"word/media/a.bin": marker},
        compression=zipfile.ZIP_STORED,
    )
    database = data_directory / "templates.sqlite3"
    with _client(data_directory) as client:
        assert _upload(client, content) == 201
        assert b"Marker4711" in database.read_bytes()
        payload: object = client.get("/api/templates").json()
        assert isinstance(payload, dict)
        identifier = payload["templates"][0]["id"]
        digest = payload["templates"][0]["sha256"].encode()
        assert digest in database.read_bytes()

        deleted = client.delete(f"/api/templates/{identifier}")

    assert deleted.status_code == 204
    assert b"Marker4711" not in database.read_bytes()
    assert digest not in database.read_bytes()


def test_parallel_uploads_are_all_stored(
    client: testclient.TestClient,
) -> None:
    """Checks concurrent requests."""
    contents = [
        documents.docx(documents.paragraph("{{a}}", str(number)))
        for number in range(40)
    ]
    with futures.ThreadPoolExecutor(12) as pool:
        statuses = list(pool.map(lambda each: _upload(client, each), contents))

    assert statuses == [201] * 40
    payload: object = client.get("/api/templates").json()
    assert isinstance(payload, dict)
    assert len(payload["templates"]) == 40


def test_a_failed_insert_stores_nothing(
    client: testclient.TestClient, data_directory: pathlib.Path
) -> None:
    """Checks a write that fails inside its transaction."""
    _database(
        data_directory,
        "CREATE TRIGGER refuse AFTER INSERT ON templates"
        " BEGIN SELECT RAISE(ABORT, 'disk trouble'); END",
    )

    assert _upload(client) == 503
    assert _database(data_directory, "SELECT count(*) FROM templates") == [(0,)]
    assert _database(
        data_directory, "SELECT count(*) FROM template_hashes"
    ) == [(0,)]

    _database(data_directory, "DROP TRIGGER refuse")
    assert _upload(client) == 201


@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("GET", "/api/templates"),
        ("GET", "/api/templates/00000000-0000-4000-8000-000000000000"),
        ("DELETE", "/api/templates/00000000-0000-4000-8000-000000000000"),
    ],
)
def test_an_unusable_store_is_unavailable_until_it_returns(
    client: testclient.TestClient,
    data_directory: pathlib.Path,
    method: str,
    path: str,
) -> None:
    """Checks a missing data directory."""
    moved = data_directory.with_name("moved")
    shutil.move(data_directory, moved)

    response = client.request(method, path)

    assert response.status_code == 503
    payload: object = response.json()
    assert isinstance(payload, dict)
    assert payload["code"] == "storage_unavailable"
    assert not data_directory.exists()
    assert _upload(client) == 503

    shutil.move(moved, data_directory)
    assert client.request(method, path).status_code != 503


def test_a_locked_store_is_unavailable(
    client: testclient.TestClient,
    data_directory: pathlib.Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Checks a store that another process holds."""
    monkeypatch.setattr(sqlite, "LOCK_TIMEOUT_SECONDS", 0.05)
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
    _database(data_directory, "UPDATE templates SET fields = '[{}]'")
    identifier = _database(data_directory, "SELECT id FROM templates")[0][0]

    assert client.get(f"/api/templates/{identifier}").status_code == 503


def test_refuses_to_start_with_data_from_a_newer_version(
    data_directory: pathlib.Path,
) -> None:
    """Checks that newer data is left alone."""
    data_directory.mkdir()
    newer = sqlite_format.SCHEMA_VERSION + 1
    _database(data_directory, f"PRAGMA user_version = {newer}")

    with (
        pytest.raises(errors.StorageError, match="newer version"),
        _client(data_directory),
    ):
        pass

    assert _database(data_directory, "PRAGMA user_version") == [(newer,)]
    assert not _database(data_directory, "SELECT name FROM sqlite_master")


def _a_file(directory: pathlib.Path) -> None:
    directory.write_text("not a directory", encoding="utf-8")


def _not_a_database(directory: pathlib.Path) -> None:
    directory.mkdir()
    (directory / "templates.sqlite3").write_bytes(b"not a database" * 100)


def _read_only(directory: pathlib.Path) -> None:
    with _client(directory):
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
            pytest.raises(errors.StorageError, match="DOCGEN_DATA_DIR"),
            _client(data_directory),
        ):
            pass
    finally:
        if data_directory.is_dir():
            data_directory.chmod(0o700)


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (None, pathlib.Path(config.__file__).resolve().parents[1] / "data"),
        ("", pathlib.Path(config.__file__).resolve().parents[1] / "data"),
        ("/srv/templates", pathlib.Path("/srv/templates")),
    ],
)
def test_the_environment_names_the_data_directory(
    monkeypatch: pytest.MonkeyPatch,
    value: str | None,
    expected: pathlib.Path,
) -> None:
    """Checks DOCGEN_DATA_DIR and its default."""
    monkeypatch.delenv("DOCGEN_DATA_DIR", raising=False)
    if value is not None:
        monkeypatch.setenv("DOCGEN_DATA_DIR", value)

    assert config.read_settings().data_directory == expected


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


def test_each_application_has_its_own_store(tmp_path: pathlib.Path) -> None:
    """Checks that two running applications share nothing."""
    with _client(tmp_path / "one") as one, _client(tmp_path / "two") as two:
        assert _upload(one) == 201
        payload: object = two.get("/api/templates").json()

    assert payload == {"templates": []}
