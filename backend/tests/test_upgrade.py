"""Tests what the start does with a library from before hashes."""

from concurrent import futures
import contextlib
import hashlib
import json
import pathlib
import shlex
import sqlite3
import subprocess
import sys
import time

import documents
import pytest
import stores

from app.database import sqlite
from app.database import sqlite_format

_OTHER = documents.docx(documents.paragraph("{{b}}"))
_BACKEND = pathlib.Path(__file__).resolve().parents[1]
_FIELDS = json.dumps(
    [{"id": "name:a", "type": "text", "label": "A", "occurrences": 1}]
)
_OLD_IDS = [f"00000000-0000-4000-8000-00000000000{n}" for n in range(1, 4)]
# The same file twice, the second time a day later.
_OLD_FILES = [stores.LETTER, stores.LETTER, _OTHER]


def _old_library(directory: pathlib.Path) -> None:
    """Writes a library in format 1, without using the app's own code."""
    directory.mkdir()
    database = directory / "templates.sqlite3"
    with contextlib.closing(
        sqlite3.connect(database, autocommit=True)
    ) as connection:
        connection.execute(
            "CREATE TABLE templates (id TEXT PRIMARY KEY, name TEXT NOT NULL,"
            " uploaded_at TEXT NOT NULL, fields TEXT NOT NULL,"
            " notices TEXT NOT NULL, content BLOB NOT NULL) STRICT"
        )
        for day, (identifier, content) in enumerate(
            zip(_OLD_IDS, _OLD_FILES, strict=True), start=1
        ):
            connection.execute(
                "INSERT INTO templates VALUES (?, ?, ?, ?, '[]', ?)",
                (
                    identifier,
                    f"Old {day}",
                    f"2026-01-0{day}T12:00:00.000000+00:00",
                    _FIELDS,
                    content,
                ),
            )
        connection.execute("PRAGMA user_version = 1")


def _everything(directory: pathlib.Path) -> list[list[tuple[object, ...]]]:
    return [
        stores.query(directory, sql)
        for sql in (
            "PRAGMA user_version",
            "SELECT name FROM sqlite_master ORDER BY name",
            "SELECT * FROM templates ORDER BY id",
        )
    ]


def _expect_upgraded(directory: pathlib.Path) -> None:
    assert stores.query(directory, "PRAGMA user_version") == [(2,)]
    assert stores.query(
        directory,
        "SELECT template_id, sha256 FROM template_hashes ORDER BY template_id",
    ) == [
        (identifier, hashlib.sha256(content).hexdigest())
        for identifier, content in zip(_OLD_IDS, _OLD_FILES, strict=True)
    ]
    assert not stores.unmatched(directory)


def test_adds_the_hash_of_every_stored_template(
    data_directory: pathlib.Path,
) -> None:
    """Checks that both copies stay and an upload points to the newest."""
    _old_library(data_directory)
    rows = stores.query(data_directory, "SELECT * FROM templates ORDER BY id")

    with stores.client(data_directory) as client:
        again = stores.upload(client)
        listed: object = client.get("/api/templates").json()

    _expect_upgraded(data_directory)
    assert (
        stores.query(data_directory, "SELECT * FROM templates ORDER BY id")
        == rows
    )
    assert again.status_code == 200
    answer: object = again.json()
    assert isinstance(answer, dict) and isinstance(listed, dict)
    assert answer["id"] == _OLD_IDS[1]
    assert [item["id"] for item in listed["templates"]] == _OLD_IDS[::-1]


def test_an_upgrade_that_ends_halfway_is_done_again(
    data_directory: pathlib.Path,
) -> None:
    """Checks a process that stops after the first hash."""
    _old_library(data_directory)
    before = _everything(data_directory)
    script = """
import hashlib, os, pathlib, sys
from app.database import sqlite

real = hashlib.sha256
calls = []

def stop_at_the_second(content):
    calls.append(content)
    if len(calls) == 2:
        os._exit(9)
    return real(content)

hashlib.sha256 = stop_at_the_second
sqlite.TemplateStore(pathlib.Path(sys.argv[1])).prepare()
"""

    ended = subprocess.run(
        [sys.executable, "-c", script, str(data_directory)],
        cwd=_BACKEND,
        check=False,
    )

    assert ended.returncode == 9
    assert _everything(data_directory) == before
    sqlite.TemplateStore(data_directory).prepare()
    _expect_upgraded(data_directory)


def test_one_of_two_starts_at_once_upgrades(
    data_directory: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Checks that the second start waits and finds the work done."""
    _old_library(data_directory)
    real = hashlib.sha256
    hashed: list[bytes] = []

    def slow(content: bytes) -> object:
        hashed.append(content)
        time.sleep(0.1)
        return real(content)

    monkeypatch.setattr(hashlib, "sha256", slow)
    store = sqlite.TemplateStore(data_directory)

    with futures.ThreadPoolExecutor(2) as pool:
        list(pool.map(lambda _: store.prepare(), range(2)))

    assert len(hashed) == len(_OLD_FILES)
    monkeypatch.undo()
    _expect_upgraded(data_directory)


def test_says_that_the_library_is_in_use(
    data_directory: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Checks a start while another copy holds the library."""
    _old_library(data_directory)
    before = _everything(data_directory)
    monkeypatch.setattr(sqlite, "LOCK_TIMEOUT_SECONDS", 0.05)
    database = data_directory / "templates.sqlite3"

    with contextlib.closing(
        sqlite3.connect(database, autocommit=True)
    ) as other:
        other.execute("BEGIN IMMEDIATE")
        with pytest.raises(sqlite.StorageError) as failure:
            sqlite.TemplateStore(data_directory).prepare()

    assert str(failure.value) == (
        f"Another copy of the app is using the library in {data_directory}."
        " Nothing was changed. Stop that copy, or wait until it has started,"
        " then start this one again."
    )
    assert _everything(data_directory) == before


def test_says_why_an_upgrade_failed_and_changes_nothing(
    data_directory: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Checks a disk without room, as SQLite reports it."""
    _old_library(data_directory)
    before = _everything(data_directory)
    real = sqlite3.connect

    def full(
        database: str, *, timeout: float, uri: bool, autocommit: bool
    ) -> sqlite3.Connection:
        connection = real(
            database, timeout=timeout, uri=uri, autocommit=autocommit
        )
        # SQLite never lets the file grow beyond its present size.
        connection.execute("PRAGMA max_page_count = 1")
        return connection

    with monkeypatch.context() as patch:
        patch.setattr(sqlite3, "connect", full)
        with pytest.raises(sqlite.StorageError) as failure:
            sqlite.TemplateStore(data_directory).prepare()

    assert str(failure.value) == (
        f"The library in {data_directory} could not be upgraded: database or"
        " disk is full. Nothing was changed. If the disk is full, make room."
        " Check that the app can write to the folder. Then start the app again."
    )
    assert _everything(data_directory) == before
    sqlite.TemplateStore(data_directory).prepare()
    _expect_upgraded(data_directory)


def test_says_to_check_the_folder_when_it_cannot_be_written(
    data_directory: pathlib.Path,
) -> None:
    """Checks an older library that is read-only."""
    _old_library(data_directory)
    (data_directory / "templates.sqlite3").chmod(0o400)
    data_directory.chmod(0o500)

    try:
        with pytest.raises(sqlite.StorageError) as failure:
            sqlite.TemplateStore(data_directory).prepare()
    finally:
        data_directory.chmod(0o700)

    assert "attempt to write a readonly database" in str(failure.value)
    assert "Check that the app can write to the folder." in str(failure.value)
    assert "DOCGEN_DATA_DIR" not in str(failure.value)


def _way_back(directory: pathlib.Path) -> list[str]:
    """The documented command, for this directory.

    Returns:
        The program and its arguments.
    """
    text = (_BACKEND.parent / "docs/templates.md").read_text(encoding="utf-8")
    (line,) = [
        line for line in text.splitlines() if line.startswith("uv run --locked")
    ]
    words = shlex.split(line)
    assert words[:5] == ["uv", "run", "--locked", "python", "-c"]
    assert words[-1] == "data"
    return [sys.executable, "-c", *words[5:-1], str(directory)]


@pytest.mark.parametrize("name", ["data", r"C:\Users\new #1 100%? %41 'x'"])
def test_the_documented_way_back_works_on_any_path(
    tmp_path: pathlib.Path, name: str
) -> None:
    """Checks that the command leaves format 1, which upgrades again."""
    directory = tmp_path / name
    _old_library(directory)
    rows = stores.query(directory, "SELECT * FROM templates ORDER BY id")
    sqlite.TemplateStore(directory).prepare()

    subprocess.run(_way_back(directory), cwd=_BACKEND, check=True)

    assert _everything(directory) == [
        [(1,)],
        [("sqlite_autoindex_templates_1",), ("templates",)],
        rows,
    ]
    sqlite.TemplateStore(directory).prepare()
    _expect_upgraded(directory)


def test_a_new_library_has_the_current_format(
    data_directory: pathlib.Path,
) -> None:
    """Checks a first start."""
    sqlite.TemplateStore(data_directory).prepare()

    assert stores.query(data_directory, "PRAGMA user_version") == [
        (sqlite_format.SCHEMA_VERSION,)
    ]
    assert not stores.unmatched(data_directory)
