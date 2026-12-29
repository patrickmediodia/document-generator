"""Checks that upgrading a released library is one safe change."""

import pathlib
import sqlite3

import backups
import pytest
import statements
import stores

from app import errors
from app.library.database.sqlite import adapter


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
    path = data_directory / adapter.FILE_NAME
    before = path.read_bytes()

    def interrupt(_: sqlite3.Connection, sql: str) -> None:
        if sql.strip().startswith(stop):
            raise RuntimeError("interrupted")

    with monkeypatch.context() as patch:
        statements.before_each(patch, interrupt)
        with pytest.raises(RuntimeError, match="interrupted"):
            adapter.Adapter(data_directory).prepare()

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
    path = data_directory / adapter.FILE_NAME
    before = path.read_bytes()

    def limit(connection: sqlite3.Connection, sql: str) -> None:
        if sql.startswith("BEGIN IMMEDIATE"):
            pages = connection.execute("PRAGMA page_count").fetchone()[0]
            connection.execute(f"PRAGMA max_page_count = {pages}")

    statements.before_each(monkeypatch, limit)
    with pytest.raises(errors.DiskFullError):
        adapter.Adapter(data_directory).prepare()
    assert path.read_bytes() == before


def test_damaged_release(data_directory: pathlib.Path) -> None:
    """An existing broken reference stops the upgrade."""
    _release(data_directory)
    stores.query(data_directory, "DELETE FROM files")
    path = data_directory / adapter.FILE_NAME
    before = path.read_bytes()
    with pytest.raises(errors.UnreadableDatabaseError):
        adapter.Adapter(data_directory).prepare()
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
