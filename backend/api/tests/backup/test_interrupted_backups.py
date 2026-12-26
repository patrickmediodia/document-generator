"""Kills `save` and `restore` at each step, and runs them again."""

import os
import pathlib
import signal
import subprocess
import sys

import backups
import killed
import pytest
import stores

_BACKEND = pathlib.Path(__file__).resolve().parents[2]
_FIRST = b"first" * 1000
_SECOND = b"second" * 1000
_LATER = b"later" * 1000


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
    ran = folders.run("restore", saved)
    assert ran.code == 0, ran.output
    assert backups.contents(folders.data) == {_FIRST, _SECOND}
    assert not stores.leftovers(folders.data)
    _no_leftovers(folders)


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
