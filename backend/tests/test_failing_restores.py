"""Lets writing fail during `restore`, and looks at the library that is left."""

import errno
import os
import pathlib
import shutil
import signal
import subprocess
import sys

import backups
import failing_disk
import pytest
import stores

_BACKEND = pathlib.Path(__file__).resolve().parents[1]
# The templates of the copy, and those that the library has at the restore.
_SAVED = {b"first", b"second"}
_FEW = {f"present {number}".encode() for number in range(4)}
# Enough that the database is larger than the limits below.
_MANY = {f"present {number}".encode() for number in range(40)}
# Runs a restore that cannot write beyond a size, as `ulimit -f` would.
_LIMITED = """
import resource, runpy, signal, sys
signal.signal(signal.SIGXFSZ, signal.SIG_IGN)
limit = int(sys.argv.pop(1))
resource.setrlimit(resource.RLIMIT_FSIZE, (limit, limit))
runpy.run_module("app.backup", run_name="__main__")
"""


def _leave_a_crash_journal(folders: backups.Folders) -> None:
    ended = subprocess.run(
        [
            sys.executable,
            str(_BACKEND / "tests" / "killed.py"),
            str(folders.data),
            "change",
            "while SQLite saves a removal",
        ],
        env={**os.environ, "PYTHONPATH": str(_BACKEND)},
        check=False,
    )
    assert ended.returncode == -signal.SIGKILL
    assert (folders.data / "templates.sqlite3-journal").exists()


def _prepare(
    folders: backups.Folders, present: set[bytes], *, crashed: bool
) -> str:
    backups.add(folders.data, *_SAVED)
    name = folders.save()
    backups.delete_all(folders.data)
    store = stores.store(folders.data)
    for content in present:
        store.add(stores.template(content, "x" * 2000), content)
    if crashed:
        _leave_a_crash_journal(folders)
    return name


def _require_one_whole_library(
    folders: backups.Folders, present: set[bytes]
) -> None:
    with stores.client(folders.data):
        pass
    assert backups.contents(folders.data) in (present, _SAVED)
    assert not stores.templates_without_their_file(folders.data)


@pytest.mark.parametrize("crashed", [False, True], ids=["clean", "journal"])
@pytest.mark.parametrize("stays", [False, True], ids=["once", "stays"])
@pytest.mark.parametrize("error", [errno.ENOSPC, errno.EIO])
def test_each_step_of_restoring_can_fail(
    tmp_path: pathlib.Path,
    folders: backups.Folders,
    error: int,
    stays: bool,
    crashed: bool,
) -> None:
    """Fails each write, flush, rename and removal in turn."""
    name = _prepare(folders, _FEW, crashed=crashed)
    step = 0
    failed = True

    while failed:
        step += 1
        trial = backups.Folders(
            tmp_path / "trial" / "data", tmp_path / "trial" / "backup"
        )
        for source, target in zip(folders, trial, strict=True):
            shutil.rmtree(target, ignore_errors=True)
            shutil.copytree(source, target)
        with pytest.MonkeyPatch.context() as patch:
            disk = failing_disk.FailingDisk(patch, step, error, stays=stays)
            trial.run("restore", name)
            failed = disk.failed
        _require_one_whole_library(trial, _FEW)

    assert step > 10


@pytest.mark.parametrize("limit", [16_384, 65_536])
def test_a_crash_journal_stays_while_it_cannot_be_applied(
    folders: backups.Folders, limit: int
) -> None:
    """Lets SQLite itself fail to write, as it undoes the interrupted change."""
    name = _prepare(folders, _MANY, crashed=True)

    ended = subprocess.run(
        [sys.executable, "-c", _LIMITED, str(limit), "restore", name],
        env={
            **os.environ,
            "PYTHONPATH": str(_BACKEND),
            "DOCGEN_DATA_DIR": str(folders.data),
            "DOCGEN_BACKUP_DIR": str(folders.backup),
        },
        capture_output=True,
        check=False,
    )

    assert ended.returncode == 1
    with stores.client(folders.data):
        pass
    assert backups.contents(folders.data) == _MANY
