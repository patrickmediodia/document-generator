"""Tests that a save stopped by a full disk says whose disk it is."""

import errno
import os
import pathlib
from typing import Literal

import backups
import failing_disk
import pytest


def _full() -> OSError:
    return OSError(errno.ENOSPC, os.strerror(errno.ENOSPC))


def _fill_disk_of(patch: pytest.MonkeyPatch, folder: pathlib.Path) -> None:
    """Lets no file below a folder be created."""
    real_open = os.open

    def refusing(
        path: str | os.PathLike[str], flags: int, mode: int = 0o777
    ) -> int:
        if flags & os.O_CREAT and pathlib.Path(path).is_relative_to(folder):
            raise _full()
        return real_open(path, flags, mode)

    patch.setattr(os, "open", refusing)


@pytest.mark.parametrize(
    ("full", "named"),
    [("data", "the library"), ("backup", "the backup folder")],
)
def test_names_the_full_disk(
    folders: backups.Folders,
    monkeypatch: pytest.MonkeyPatch,
    full: Literal["data", "backup"],
    named: str,
) -> None:
    """Checks a save that cannot write to one of its two disks."""
    backups.add(folders.data, b"first")
    folder = folders.data if full == "data" else folders.backup
    _fill_disk_of(monkeypatch, folder)

    ran = folders.run("save")

    assert ran.code == 1
    assert f"the disk of {named}, {folder}, is full" in ran.output


def test_names_the_library_when_the_database_has_no_room(
    folders: backups.Folders, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Checks SQLite's own report of a full disk, while it is copied."""
    backups.add(folders.data, b"first")
    failing_disk.fill_for_database(monkeypatch, "save.tmp")

    ran = folders.run("save")

    assert ran.code == 1
    assert f"the disk of the library, {folders.data}, is full" in ran.output
    assert not folders.copies()
