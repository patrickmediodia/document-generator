"""Kills `save` and `restore` at each step, and runs them again."""

import os
import pathlib
import signal
import subprocess
import sys

import backups
import damage_database
import killed
import pytest
import stores

from app import errors
from app.library import file_folder

_BACKEND = pathlib.Path(__file__).resolve().parents[2]
_FIRST = b"first" * 1000
_SECOND = b"second" * 1000
_LATER = b"later" * 1000
_MARKER = "restore.unfinished"


def _kill(folders: backups.Folders, action: str, step: str) -> None:
    ended = subprocess.run(
        [
            sys.executable,
            str(_BACKEND / "tests/helpers/library/killed.py"),
            str(folders.data),
            action,
            step,
        ],
        env={
            **os.environ,
            "PYTHONPATH": os.pathsep.join(sys.path),
            "DOCGEN_DATA_DIR": str(folders.data),
            "DOCGEN_BACKUP_DIR": str(folders.backup),
        },
        check=False,
    )
    assert ended.returncode == -signal.SIGKILL


def _no_leftovers(folders: backups.Folders) -> None:
    left = [
        path
        for directory in folders
        for pattern in ("*.part", "*.tmp")
        for path in directory.rglob(pattern)
    ]
    assert not left


@pytest.mark.parametrize("step", killed.SAVING)
def test_kill_while_saving_keeps_earlier_copies(
    folders: backups.Folders, step: str
) -> None:
    """Checks the earlier copy and the library, and that saving works."""
    backups.add(folders.data, _FIRST)
    earlier = folders.save()
    backups.add(folders.data, _SECOND)

    _kill(folders, "save", step)

    assert folders.run("check", earlier).code == 0
    assert backups.contents(folders.data) == {_FIRST, _SECOND}
    latest = folders.save()
    assert folders.run("check", latest).code == 0
    # The next start removes what the killed save left on the library's disk.
    with stores.client(folders.data):
        pass
    assert not list(folders.data.rglob("*.tmp"))


@pytest.mark.parametrize("step", killed.RESTORING)
def test_kill_at_each_step_of_restoring(
    folders: backups.Folders, step: str
) -> None:
    """Checks that the library starts, and that restoring again finishes."""
    backups.add(folders.data, _FIRST, _SECOND)
    saved = folders.save()
    backups.delete_all(folders.data)
    backups.add(folders.data, _LATER)

    _kill(folders, "restore", step)

    with stores.client(folders.data):
        pass
    assert not (folders.data / "templates.sqlite3.part").exists()
    assert backups.contents(folders.data) in ({_LATER}, {_FIRST, _SECOND})
    assert not stores.templates_without_their_file(folders.data)
    # The start has removed what neither library names.
    assert not stores.leftovers(folders.data)
    assert not (folders.data / _MARKER).exists()
    ran = folders.run("restore", saved)
    assert ran.code == 0, ran.output
    assert backups.contents(folders.data) == {_FIRST, _SECOND}
    assert not stores.leftovers(folders.data)
    _no_leftovers(folders)


def _interrupt_a_restore(folders: backups.Folders) -> str:
    """Kills a restore that has put its files back, and nothing more.

    Returns:
        The copy's name.
    """
    backups.add(folders.data, _FIRST, _SECOND)
    saved = folders.save()
    backups.delete_all(folders.data)
    backups.add(folders.data, _LATER)
    _kill(folders, "restore", "files put back")
    return saved


def test_files_stay_after_a_restore_while_the_database_is_damaged(
    folders: backups.Folders, caplog: pytest.LogCaptureFixture
) -> None:
    """Checks each start, until restoring again replaces the database."""
    saved = _interrupt_a_restore(folders)
    damage_database.spoil_index(folders.data, stores.template(_LATER).sha256)

    for _ in range(2):
        caplog.clear()
        with stores.client(folders.data):
            pass
        assert len(list(folders.data.glob("files/??/*"))) == 3
        assert (folders.data / _MARKER).exists()
        assert '"A damaged database" in docs/containers.md' in caplog.text

    ran = folders.run("restore", saved)
    assert ran.code == 0, ran.output
    assert not stores.leftovers(folders.data)
    assert not (folders.data / _MARKER).exists()


def test_files_stay_while_the_swap_may_still_be_undone(
    folders: backups.Folders, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Fails to flush the folder, so a power cut could bring the old one."""
    _interrupt_a_restore(folders)

    def fail(files: file_folder.FileFolder) -> None:
        del files
        raise errors.StorageError("disk trouble")

    with monkeypatch.context() as patch:
        patch.setattr(file_folder.FileFolder, "flush", fail)
        with stores.client(folders.data):
            pass

    assert len(list(folders.data.glob("files/??/*"))) == 3
    assert (folders.data / _MARKER).exists()


def test_the_next_start_goes_on_with_a_removal_that_failed(
    folders: backups.Folders, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Fails after the first of two files."""
    _interrupt_a_restore(folders)
    real = file_folder.FileFolder.flush_folder

    def fail(files: file_folder.FileFolder, sha256: str) -> None:
        real(files, sha256)
        raise errors.StorageError("disk trouble")

    with monkeypatch.context() as patch:
        patch.setattr(file_folder.FileFolder, "flush_folder", fail)
        with stores.client(folders.data):
            pass
    assert len(stores.leftovers(folders.data)) == 1
    assert (folders.data / _MARKER).exists()

    with stores.client(folders.data):
        pass

    assert not stores.leftovers(folders.data)
    assert not (folders.data / _MARKER).exists()


def test_a_start_after_a_restore_removes_only_what_the_app_wrote(
    folders: backups.Folders,
) -> None:
    """Checks files whose names or folders are not those of the app."""
    _interrupt_a_restore(folders)
    sha256 = stores.template(b"unknown").sha256
    others = [
        folders.data / "files" / "00" / "notes.txt",
        folders.data / "files" / f"{int(sha256[:2], 16) ^ 1:02x}" / sha256,
        folders.data / "files" / sha256,
    ]
    for path in others:
        path.write_bytes(b"unknown")

    with stores.client(folders.data):
        pass

    assert all(path.exists() for path in others)
    assert backups.contents(folders.data) == {_LATER}
    assert len(list(folders.data.glob("files/??/*"))) == 3


def test_nothing_is_put_back_if_the_marker_cannot_be_written(
    folders: backups.Folders,
) -> None:
    """Checks that the library is as it was."""
    backups.add(folders.data, _FIRST)
    saved = folders.save()
    backups.delete_all(folders.data)
    backups.add(folders.data, _LATER)
    (folders.data / _MARKER).symlink_to(folders.data / "missing" / "folder")

    assert folders.run("restore", saved).code == 1

    assert backups.contents(folders.data) == {_LATER}
    assert not stores.leftovers(folders.data)


def test_a_marker_that_an_older_version_left_costs_no_file(
    folders: backups.Folders,
) -> None:
    """Checks uploads and a finished restore that did not look at it."""
    backups.add(folders.data, _FIRST, _SECOND)
    (folders.data / _MARKER).touch()

    with stores.client(folders.data):
        pass

    assert backups.contents(folders.data) == {_FIRST, _SECOND}
    assert not (folders.data / _MARKER).exists()


def test_saves_after_a_crash_without_a_start(
    folders: backups.Folders,
) -> None:
    """Checks a journal that the app left, which `save` has to finish."""
    backups.add(folders.data, _FIRST)
    subprocess.run(
        [
            sys.executable,
            str(_BACKEND / "tests/helpers/library/killed.py"),
            str(folders.data),
            "add",
            "while SQLite saves the template",
        ],
        env={**os.environ, "PYTHONPATH": os.pathsep.join(sys.path)},
        check=False,
    )
    assert (folders.data / "templates.sqlite3-journal").exists()

    name = folders.save()

    assert folders.run("check", name).code == 0


def test_a_journal_of_the_old_library_does_not_reach_the_restored_one(
    folders: backups.Folders,
) -> None:
    """Restores over a library that was killed while SQLite saved."""
    backups.add(folders.data, _FIRST, _SECOND)
    saved = folders.save()
    subprocess.run(
        [
            sys.executable,
            str(_BACKEND / "tests/helpers/library/killed.py"),
            str(folders.data),
            "add",
            "while SQLite saves the template",
        ],
        env={**os.environ, "PYTHONPATH": os.pathsep.join(sys.path)},
        check=False,
    )
    assert (folders.data / "templates.sqlite3-journal").exists()

    assert folders.run("restore", saved).code == 0

    assert not (folders.data / "templates.sqlite3-journal").exists()
    assert folders.run("check", "library").code == 0
    assert backups.contents(folders.data) == {_FIRST, _SECOND}
