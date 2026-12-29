"""Tests saving a copy of the library."""

from collections.abc import Callable
import hashlib
import pathlib
import subprocess
import sys
import tracemalloc

import backups
import bins
import pytest
import stores

from app.backup import __main__ as command_line
from app.library import file_folder
from app.library.database.sqlite import connection as sqlite_connection

_FIRST = b"first"
_SECOND = b"second"


def _files(directory: pathlib.Path) -> dict[str, tuple[int, int]]:
    return {
        path.name: (path.stat().st_ino, path.stat().st_mtime_ns)
        for path in (directory / "files").glob("??/*")
    }


def test_copies_the_database_and_every_file(
    folders: backups.Folders,
) -> None:
    """Checks a first copy, and that only its owner can read it."""
    backups.add(folders.data, _FIRST, _SECOND)

    ran = folders.run("save")

    assert ran.code == 0, ran.output
    (name,) = folders.copies()
    assert name in ran.output
    assert "2 templates" in ran.output
    assert len(_files(folders.backup)) == 2
    for path in folders.backup.rglob("*"):
        expected = 0o700 if path.is_dir() else 0o600
        assert path.stat().st_mode & 0o777 == expected, path


def test_copies_only_what_is_new(folders: backups.Folders) -> None:
    """Checks that a second save leaves the earlier files and copy alone."""
    backups.add(folders.data, _FIRST)
    first = folders.save()
    before = _files(folders.backup)
    database = folders.backup / "copies" / f"{first}.sqlite3"
    earlier = database.read_bytes()

    unchanged = folders.run("save")
    assert "0 new files" in unchanged.output
    assert _files(folders.backup) == before

    backups.add(folders.data, _SECOND)
    assert "1 new file" in folders.run("save").output
    assert before.items() <= _files(folders.backup).items()
    assert database.read_bytes() == earlier
    assert len(folders.copies()) == 3


def test_a_damaged_file_does_not_replace_a_good_copy(
    folders: backups.Folders,
) -> None:
    """Checks a file that was good when it was saved and is damaged now."""
    backups.add(folders.data, _FIRST)
    folders.save()
    sha256 = stores.template(_FIRST).sha256
    stores.file_path(folders.data, sha256).write_bytes(b"FIRST")

    assert folders.run("save").code == 0
    assert stores.file_path(folders.backup, sha256).read_bytes() == _FIRST


def test_a_damaged_file_is_named_and_no_copy_is_made(
    folders: backups.Folders,
) -> None:
    """Checks a damaged file that the folder does not have yet."""
    backups.add(folders.data, _FIRST, _SECOND)
    sha256 = stores.template(_FIRST).sha256
    stores.file_path(folders.data, sha256).write_bytes(b"FIRST")

    ran = folders.run("save")

    assert ran.code == 1
    assert sha256 in ran.output
    assert not folders.copies()


def test_a_copy_made_during_uploads_and_deletions_is_whole(
    folders: backups.Folders, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Changes the library while every file is written to a slow disk.

    The library must stay writable all the time but the last moment, in which
    at most four files are written.
    """
    backups.add(folders.data, *(bytes([n]) * 100 for n in range(8)))
    other = stores.store(folders.data)
    write = file_folder.FileFolder.write
    written_while_held: list[str] = []
    uploads: list[bytes] = []

    def slow(
        folder: file_folder.FileFolder, sha256: str, content: bytes
    ) -> None:
        if folder.directory != folders.backup:
            write(folder, sha256, content)
            return
        if _is_held(folders.data):
            written_while_held.append(sha256)
        elif len(uploads) < 6:
            uploads.append(b"upload %d" % len(uploads))
            other.add(stores.template(uploads[-1]), uploads[-1])
            bins.remove(other, other.summaries()[-1].id)
        write(folder, sha256, content)

    monkeypatch.setattr(file_folder.FileFolder, "write", slow)

    name = folders.save()

    assert len(uploads) == 6
    assert len(written_while_held) <= 4
    assert folders.run("check", name).code == 0, folders.run("check").output


def _is_held(directory: pathlib.Path) -> bool:
    """Tries to take the database's write lock, without waiting.

    Returns:
        True if somebody else holds it.
    """
    program = (
        "import sqlite3, sys\n"
        "c = sqlite3.connect(sys.argv[1], timeout=0, autocommit=True)\n"
        "c.execute('BEGIN IMMEDIATE')\n"
    )
    path = directory / "templates.sqlite3"
    tried = subprocess.run(
        [sys.executable, "-c", program, str(path)],
        capture_output=True,
        check=False,
    )
    return tried.returncode != 0


@pytest.mark.parametrize("place", ["missing", "inside", "library"])
def test_refuses_a_folder_that_cannot_take_a_copy(
    folders: backups.Folders, place: str
) -> None:
    """Checks a folder that is not there, or is in the library."""
    backups.add(folders.data, _FIRST)
    chosen = {
        "missing": folders.backup / "not-mounted",
        "inside": folders.data / "files",
        "library": folders.data,
    }[place]

    ran = backups.Folders(folders.data, chosen).run("save")

    assert ran.code == 1
    assert "DOCGEN_BACKUP_DIR" in ran.output
    assert not list(folders.backup.iterdir())


def test_refuses_to_save_to_an_unnamed_folder(
    folders: backups.Folders, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Checks a command without DOCGEN_BACKUP_DIR."""
    backups.add(folders.data, _FIRST)
    monkeypatch.setenv("DOCGEN_DATA_DIR", str(folders.data))
    monkeypatch.delenv("DOCGEN_BACKUP_DIR", raising=False)
    printed: list[str] = []

    assert command_line.main(["save"], printed.append) == 1

    assert "DOCGEN_BACKUP_DIR" in printed[0]


def test_saves_despite_a_wrong_library_limit(
    folders: backups.Folders, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Checks that the limit of the app does not stop a backup."""
    backups.add(folders.data, _FIRST)
    monkeypatch.setenv("DOCGEN_LIBRARY_LIMIT_GB", "abc")

    ran = folders.run("save")

    assert ran.code == 0, ran.output


def test_saves_nothing_without_a_library(folders: backups.Folders) -> None:
    """Checks a data directory that has no database."""
    ran = folders.run("save")

    assert ran.code == 1
    assert "no library" in ran.output
    assert not list(folders.backup.iterdir())


def test_each_copy_has_a_name_of_its_own(
    folders: backups.Folders,
) -> None:
    """Checks two copies that are made within one second."""
    backups.add(folders.data, _FIRST)

    folders.save()
    folders.save()

    assert len(folders.copies()) == 2


def test_flushes_the_folders_of_files_that_were_already_there(
    folders: backups.Folders, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Saves after a save that may have stopped before it flushed."""
    backups.add(folders.data, b"first", b"second")
    folders.save()
    flushed: set[str] = set()
    real = file_folder.FileFolder.flush_folder

    def recording(stored: file_folder.FileFolder, sha256: str) -> None:
        if stored.directory == folders.backup:
            flushed.add(sha256[:2])
        real(stored, sha256)

    monkeypatch.setattr(file_folder.FileFolder, "flush_folder", recording)
    folders.save()

    assert flushed == {
        hashlib.sha256(content).hexdigest()[:2]
        for content in (b"first", b"second")
    }


def test_counts_deeply_nested_details_as_unreadable(
    folders: backups.Folders,
) -> None:
    """Saves a library with a row that cannot even be taken apart."""
    backups.add(folders.data, b"first")
    stores.query(folders.data, "UPDATE versions SET fields = ?", "[" * 100_000)

    ran = folders.run("save")

    assert ran.code == 1
    assert "these templates cannot be read" in ran.output
    assert "a newer version of the app" in ran.output


@pytest.mark.parametrize("start", [0, 4096], ids=["header", "page"])
def test_makes_no_copy_of_a_damaged_database(
    folders: backups.Folders, start: int
) -> None:
    """Spoils the database itself."""
    backups.add(folders.data, b"first")
    with (folders.data / "templates.sqlite3").open("r+b") as database:
        database.seek(start)
        database.write(b"\xff" * 4096)

    ran = folders.run("save")

    assert ran.code == 1
    assert "No copy was made" in ran.output
    assert "When save makes no copy" in ran.output


def test_saves_over_what_an_interrupted_save_left(
    folders: backups.Folders,
) -> None:
    """Checks a half-written copy of the database on the library's disk."""
    backups.add(folders.data, _FIRST)
    (folders.data / "save.tmp").write_bytes(b"half written" * 1000)

    ran = folders.run("save")

    assert ran.code == 0, ran.output


def _during_a_save(
    folders: backups.Folders,
    monkeypatch: pytest.MonkeyPatch,
    action: Callable[[], backups.Ran],
) -> backups.Ran:
    """Saves, and runs something while the first file is written.

    Returns:
        How that ended.
    """
    write = file_folder.FileFolder.write
    ran: list[backups.Ran] = []
    started: list[str] = []

    def during(
        folder: file_folder.FileFolder, sha256: str, content: bytes
    ) -> None:
        if folder.directory == folders.backup and not started:
            started.append(sha256)
            ran.append(action())
        write(folder, sha256, content)

    monkeypatch.setattr(file_folder.FileFolder, "write", during)
    folders.save()
    return ran[0]


def test_one_save_at_a_time_writes_into_a_folder(
    folders: backups.Folders,
    tmp_path: pathlib.Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Checks two libraries that are saved into one folder."""
    backups.add(folders.data, _FIRST)
    other = backups.Folders(tmp_path / "other", folders.backup)
    backups.add(other.data, _SECOND)

    second = _during_a_save(folders, monkeypatch, lambda: other.run("save"))

    assert second.code == 1
    assert "Another save into this folder" in second.output


def test_refuses_to_restore_while_a_save_runs(
    folders: backups.Folders, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Checks that the library stays as it is until it is copied."""
    backups.add(folders.data, _FIRST)
    name = folders.save()
    backups.add(folders.data, _SECOND)

    restored = _during_a_save(
        folders, monkeypatch, lambda: folders.run("restore", name)
    )

    assert restored.code == 1, restored.output
    assert backups.contents(folders.data) == {_FIRST, _SECOND}


def test_the_database_is_copied_while_the_library_is_held(
    folders: backups.Folders, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Checks that no template can come or go before the copy is made.

    A later copy could list a file that was not copied.
    """
    backups.add(folders.data, _FIRST)
    copy_database = sqlite_connection.copy_database
    held = []

    def copy(source: pathlib.Path, target: pathlib.Path) -> None:
        held.append(stores.is_held(folders.data))
        copy_database(source, target)

    monkeypatch.setattr(sqlite_connection, "copy_database", copy)

    folders.save()

    assert held == [True]


@pytest.mark.parametrize("command", [["check", "library"], ["save"]])
def test_holds_the_details_of_one_template_at_a_time(
    folders: backups.Folders, command: list[str]
) -> None:
    """Checks that memory does not grow with what all templates say.

    The command has 256 MB in its container, and the details of a large
    library take more than that.
    """
    templates, size = 20, 500_000
    backups.add(folders.data, *(bytes([n]) for n in range(templates)))
    # An empty list, written with much room in it.
    stores.query(
        folders.data,
        "UPDATE versions SET notices = ?",
        "[" + " " * size + "]",
    )

    tracemalloc.start()
    try:
        ran = folders.run(*command)
        peak = tracemalloc.get_traced_memory()[1]
    finally:
        tracemalloc.stop()

    assert ran.code == 0, ran.output
    assert peak < templates * size // 2


@pytest.mark.parametrize(
    ("version", "advice"),
    [
        (3, "Start version 0.1.0 once, which upgrades the library"),
        (99, "a newer version of the app wrote it. Start that version"),
    ],
)
def test_checking_a_library_of_another_format_says_what_a_start_says(
    folders: backups.Folders, version: int, advice: str
) -> None:
    """Checks that nobody is told to restore an old copy over the library."""
    backups.add(folders.data, _FIRST)
    stores.query(folders.data, f"PRAGMA user_version = {version}")
    database = folders.data / "templates.sqlite3"
    before = database.read_bytes()

    ran = folders.run("check", "library")

    assert ran.code == 1
    assert advice in ran.output
    assert "Restore" not in ran.output
    assert database.read_bytes() == before
