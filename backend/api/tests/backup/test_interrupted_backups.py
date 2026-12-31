"""Kills `save` and `restore` at each step, and runs them again."""

from collections.abc import Callable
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
_DATABASE = "templates.sqlite3"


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
        assert (
            '"A damaged database" in docs/deployment/containers.md'
            in caplog.text
        )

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
    real = file_folder.FileFolder.remove

    def fail(files: file_folder.FileFolder, sha256: str) -> None:
        real(files, sha256)
        raise errors.StorageError("disk trouble")

    with monkeypatch.context() as patch:
        patch.setattr(file_folder.FileFolder, "remove", fail)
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
    # Nothing can be renamed to the name of a folder.
    (folders.data / _MARKER).mkdir()

    assert folders.run("restore", saved).code == 1

    assert backups.contents(folders.data) == {_LATER}
    assert not stores.leftovers(folders.data)


def test_an_upload_by_a_version_that_ignores_the_marker_stays(
    folders: backups.Folders,
) -> None:
    """Checks a restore that was stopped once its database was in place."""
    backups.add(folders.data, _FIRST, _SECOND)
    folders.save()
    backups.add(folders.data, _LATER)
    _kill(folders, "restore", "database swapped")
    marker = (folders.data / _MARKER).read_bytes()
    with stores.client(folders.data):
        pass
    backups.add(folders.data, b"new")
    (folders.data / _MARKER).write_bytes(marker)

    with stores.client(folders.data):
        pass

    assert backups.contents(folders.data) == {_FIRST, _SECOND, b"new"}
    assert not (folders.data / _MARKER).exists()


@pytest.mark.parametrize("step", ["files put back", "database swapped"])
@pytest.mark.parametrize("templates", [0, 1])
def test_a_database_put_in_by_hand_costs_no_file(
    folders: backups.Folders,
    tmp_path: pathlib.Path,
    caplog: pytest.LogCaptureFixture,
    templates: int,
    step: str,
) -> None:
    """Checks an empty and an older one, and then the right one again."""
    present = (_FIRST, _SECOND, _LATER)
    backups.add(folders.data, _FIRST)
    older = (folders.data / _DATABASE).read_bytes()
    backups.add(folders.data, _SECOND)
    folders.save()
    backups.add(folders.data, _LATER)
    right = (folders.data / _DATABASE).read_bytes()
    _kill(folders, "restore", step)
    if not templates:
        backups.add(tmp_path / "new")
        older = (tmp_path / "new" / _DATABASE).read_bytes()
    (folders.data / _DATABASE).write_bytes(older)

    with stores.client(folders.data):
        pass

    assert "no record names" in caplog.text
    (folders.data / _DATABASE).write_bytes(right)
    assert backups.contents(folders.data) == set(present)


@pytest.mark.parametrize("first", ["files put back", "database swapped"])
@pytest.mark.parametrize("second", [*killed.RESTORING])
def test_another_copy_over_an_unfinished_restore(
    folders: backups.Folders, first: str, second: str
) -> None:
    """Kills two restores, of two copies, and then starts."""
    backups.add(folders.data, _FIRST)
    folders.save()
    backups.delete_all(folders.data)
    backups.add(folders.data, _SECOND)
    folders.save()
    backups.delete_all(folders.data)
    backups.add(folders.data, _LATER)
    _kill(folders, "restore", first)

    _kill(folders, "restore newest", second)

    with stores.client(folders.data):
        pass
    assert backups.contents(folders.data) in ({_FIRST}, {_SECOND}, {_LATER})
    assert not stores.leftovers(folders.data)
    assert not list(folders.data.glob(f"{_MARKER}*"))


@pytest.mark.parametrize(
    "spoil",
    [
        lambda whole: whole[:0],
        lambda whole: whole[: len(whole) // 2],
        lambda whole: whole[:-1],
        lambda _: b"[]",
        lambda _: b'{"copies": [[1]], "added": []}',
        lambda _: b'{"copies": [["x"]], "added": []}',
        lambda whole: b"\xff" + whole,
    ],
    ids=["empty", "half", "last", "shape", "number", "name", "text"],
)
def test_a_marker_that_cannot_be_read_costs_no_file(
    folders: backups.Folders,
    caplog: pytest.LogCaptureFixture,
    spoil: Callable[[bytes], bytes],
) -> None:
    """Checks that the start says so, and that restoring again helps."""
    saved = _interrupt_a_restore(folders)
    marker = folders.data / _MARKER
    marker.write_bytes(spoil(marker.read_bytes()))

    with stores.client(folders.data):
        pass

    assert len(list(folders.data.glob("files/??/*"))) == 3
    assert marker.exists()
    assert "restore.unfinished cannot be read" in caplog.text
    assert folders.run("restore", saved).code == 0
    assert not stores.leftovers(folders.data)
    assert not marker.exists()


def test_a_full_disk_for_the_marker_leaves_the_earlier_one(
    folders: backups.Folders, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Checks that nothing is put back, and the next start still cleans."""
    saved = _interrupt_a_restore(folders)
    before = (folders.data / _MARKER).read_bytes()
    real = file_folder.write_whole

    def no_room(path: pathlib.Path, content: bytes) -> None:
        if path.name == _MARKER:
            raise errors.DiskFullError("no room")
        real(path, content)

    with monkeypatch.context() as patch:
        patch.setattr(file_folder, "write_whole", no_room)
        ran = folders.run("restore", saved)

    assert ran.code == 1
    assert "A disk is full" in ran.output
    assert (folders.data / _MARKER).read_bytes() == before
    with stores.client(folders.data):
        pass
    assert backups.contents(folders.data) == {_LATER}
    assert not stores.leftovers(folders.data)


def test_a_start_after_a_restore_flushes_each_folder_once(
    folders: backups.Folders, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Checks 40 files in 2 folders, with the data folder flushed first."""
    files = [b"%d" % number for number in range(20_000)]
    chosen = [
        content
        for content in files
        if stores.template(content).sha256[:2] in ("00", "01")
    ][:40]
    backups.add(folders.data, *chosen)
    folders.save()
    backups.delete_all(folders.data)
    _kill(folders, "restore", "files put back")
    marker = folders.data / _MARKER
    flushed: list[str] = []
    real = file_folder.FileFolder.flush
    real_folder = file_folder.FileFolder.flush_folder

    def flush(library: file_folder.FileFolder) -> None:
        if marker.exists():
            assert library.directory == folders.data
            assert len(stores.leftovers(folders.data)) == len(chosen)
            flushed.append("data")
        real(library)

    def flush_folder(library: file_folder.FileFolder, sha256: str) -> None:
        assert marker.exists()
        flushed.append(sha256[:2])
        real_folder(library, sha256)

    monkeypatch.setattr(file_folder.FileFolder, "flush", flush)
    monkeypatch.setattr(file_folder.FileFolder, "flush_folder", flush_folder)
    with stores.client(folders.data):
        pass

    assert flushed[0] == "data"
    assert sorted(flushed[1:]) == ["00", "01"]
    assert not stores.leftovers(folders.data)
    assert not marker.exists()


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
