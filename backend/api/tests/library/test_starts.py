"""Tests what a start accepts, refuses and mends."""

from collections.abc import Callable
import errno
import pathlib
import shutil
import threading

import bins
import damage_database
import pytest
import stores

from app import errors
from app.library import file_folder
from app.library.database.sqlite import table_format

_CONTENT = b"content"


def _library(directory: pathlib.Path) -> pathlib.Path:
    """Creates a library with one template.

    Returns:
        Where its file is.
    """
    store = stores.store(directory)
    store.prepare()
    template = stores.template(_CONTENT)
    store.add(template, _CONTENT)
    return stores.file_path(directory, template.sha256)


def _everything(directory: pathlib.Path) -> dict[str, bytes | None]:
    return {
        str(path.relative_to(directory)): (
            path.read_bytes() if path.is_file() else None
        )
        for path in directory.rglob("*")
    }


def _no_database(directory: pathlib.Path) -> None:
    (directory / "templates.sqlite3").unlink()


def _empty_database(directory: pathlib.Path) -> None:
    (directory / "templates.sqlite3").write_bytes(b"")


def _no_folder(directory: pathlib.Path) -> None:
    shutil.rmtree(directory / "files")


def _empty_folder(directory: pathlib.Path) -> None:
    _no_folder(directory)
    (directory / "files").mkdir()


def _disconnected_disk(directory: pathlib.Path) -> None:
    _no_folder(directory)
    (directory / "files").symlink_to(directory / "not-mounted")


_WITHOUT_DATABASE = (
    "The files of the library in {} are there, but templates.sqlite3 is"
    " missing or empty. Nothing was changed. Put it back or restore a saved"
    " copy."
)
_WITHOUT_FILES = (
    'The database of the library in {} is there, but the "files" folder is'
    " missing or empty. Nothing was changed. If the files are on another disk,"
    " connect it. Otherwise restore a saved copy."
)


@pytest.mark.parametrize(
    ("spoil", "message"),
    [
        (_no_database, _WITHOUT_DATABASE),
        (_empty_database, _WITHOUT_DATABASE),
        (_no_folder, _WITHOUT_FILES),
        (_empty_folder, _WITHOUT_FILES),
        (_disconnected_disk, _WITHOUT_FILES),
    ],
)
def test_refuses_half_a_library_and_changes_nothing(
    data_directory: pathlib.Path,
    spoil: Callable[[pathlib.Path], None],
    message: str,
) -> None:
    """Checks a database without its files, and files without a database."""
    _library(data_directory)
    spoil(data_directory)
    before = _everything(data_directory)

    with pytest.raises(errors.StartError) as failure:
        stores.store(data_directory).prepare()

    assert str(failure.value) == message.format(data_directory)
    assert _everything(data_directory) == before


def test_starts_an_emptied_library_without_its_folder(
    data_directory: pathlib.Path,
) -> None:
    """Checks a database without templates, which needs no file."""
    store = stores.store(data_directory)
    store.prepare()
    _no_folder(data_directory)

    store.prepare()

    assert len(list((data_directory / "files").iterdir())) == 256


def test_makes_missing_folders_at_each_start(
    data_directory: pathlib.Path,
) -> None:
    """Checks a copy that left out empty folders."""
    path = _library(data_directory)
    for folder in (data_directory / "files").iterdir():
        if folder != path.parent:
            folder.rmdir()

    stores.store(data_directory).prepare()

    assert len(list((data_directory / "files").iterdir())) == 256


def test_an_unknown_file_is_never_deleted_at_a_start(
    data_directory: pathlib.Path,
) -> None:
    """Checks a file that the database does not list."""
    path = _library(data_directory)
    unknown = path.with_name(path.name[:2] + "0" * 62)
    unknown.write_bytes(b"from another library")

    stores.store(data_directory).prepare()

    assert unknown.read_bytes() == b"from another library"


def test_a_start_removes_what_a_stopped_repair_left(
    data_directory: pathlib.Path,
) -> None:
    """Checks a part beside the file that it was to replace."""
    path = _library(data_directory)
    part = path.with_name(f"{path.name}.part")
    part.write_bytes(_CONTENT[:3])

    stores.store(data_directory).prepare()

    assert not part.exists()
    assert path.read_bytes() == _CONTENT


def test_a_part_stays_while_the_database_is_damaged(
    data_directory: pathlib.Path, caplog: pytest.LogCaptureFixture
) -> None:
    """Checks that nothing at all is removed then."""
    path = _library(data_directory)
    part = path.with_name(f"{path.name}.part")
    part.write_bytes(_CONTENT)
    damage_database.spoil_index(data_directory, path.name)

    stores.store(data_directory).prepare()

    assert part.exists()
    assert path.exists()
    assert "database is damaged" in caplog.text


def test_a_start_removes_what_a_stopped_save_left(
    data_directory: pathlib.Path,
) -> None:
    """Checks the copy of the database, and SQLite's files beside it."""
    _library(data_directory)
    for suffix in ("", "-journal", "-wal", "-shm"):
        (data_directory / f"save.tmp{suffix}").write_bytes(b"part")

    with stores.client(data_directory):
        pass

    assert not list(data_directory.glob("save.tmp*"))


def test_a_start_writes_nothing_to_a_library_that_lacks_nothing(
    data_directory: pathlib.Path,
) -> None:
    """Checks a start that needs no journal, so no room for a new file."""
    _library(data_directory)
    database = data_directory / "templates.sqlite3"
    before = database.read_bytes()

    stores.store(data_directory).prepare()

    assert database.read_bytes() == before


def test_a_start_makes_an_index_that_is_missing(
    data_directory: pathlib.Path,
) -> None:
    """Checks a library in the current format that lacks something."""
    _library(data_directory)
    stores.query(data_directory, "DROP INDEX templates_updated_at")

    stores.store(data_directory).prepare()

    assert stores.query(
        data_directory,
        "SELECT 1 FROM sqlite_master WHERE name = 'templates_updated_at'",
    )


def test_the_database_is_private(data_directory: pathlib.Path) -> None:
    """Checks a new database, and one that was copied back with wide rights."""
    data_directory.mkdir(mode=0o755)
    data_directory.chmod(0o755)
    _library(data_directory)
    database = data_directory / "templates.sqlite3"
    assert database.stat().st_mode & 0o777 == 0o600
    database.chmod(0o644)

    stores.store(data_directory).prepare()

    assert database.stat().st_mode & 0o777 == 0o600
    # The folder was the owner's before the app used it.
    assert data_directory.stat().st_mode & 0o777 == 0o755


def test_another_copy_adding_the_first_template_is_no_loss(
    data_directory: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Checks a file that arrives between the two looks of a start."""
    _library(data_directory)
    real = file_folder.FileFolder.has_files
    answers = iter([False])

    def not_yet(folder: file_folder.FileFolder) -> bool:
        return next(answers, real(folder))

    monkeypatch.setattr(file_folder.FileFolder, "has_files", not_yet)

    stores.store(data_directory).prepare()


def test_another_copy_deleting_the_only_template_is_no_loss(
    data_directory: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Checks a deletion that begins while a start looks for the files."""
    _library(data_directory)
    other = stores.store(data_directory)
    identifier = other.summaries()[0].id
    deleting = threading.Thread(target=bins.remove, args=(other, identifier))
    real = file_folder.FileFolder.has_files
    looks: list[None] = []

    def meanwhile(folder: file_folder.FileFolder) -> bool:
        looks.append(None)
        # The first look is as if it came before the file.
        if len(looks) == 1:
            return False
        deleting.start()
        deleting.join(timeout=0.5)
        return real(folder)

    monkeypatch.setattr(file_folder.FileFolder, "has_files", meanwhile)

    stores.store(data_directory).prepare()

    deleting.join()
    assert not other.summaries()


@pytest.mark.skipif(
    not pathlib.Path("/proc/self/io").exists(), reason="counts reads on Linux"
)
def test_a_start_reads_no_stored_file(data_directory: pathlib.Path) -> None:
    """Checks that five templates of 5 MB cost a start less than 1 MB."""
    stores.add_large_templates(data_directory)

    assert stores.bytes_read_by(data_directory, "prepare") < 1_000_000


def _disk_nearly_full(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(file_folder.FileFolder, "free_bytes", lambda _: 0)


def _disk_full_while_saving(monkeypatch: pytest.MonkeyPatch) -> None:
    def no_room(connection: object) -> None:
        del connection
        raise errors.DiskFullError("database or disk is full")

    monkeypatch.setattr(table_format, "create", no_room)
    monkeypatch.setattr(table_format, "lacks_nothing", lambda _: False)


def _disk_full_while_making_folders(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def no_room(folder: file_folder.FileFolder) -> None:
        del folder
        raise OSError(errno.ENOSPC, "No space left on device")

    monkeypatch.setattr(file_folder.FileFolder, "create", no_room)


@pytest.mark.parametrize(
    "fill",
    [
        _disk_nearly_full,
        _disk_full_while_saving,
        _disk_full_while_making_folders,
    ],
)
def test_starts_on_a_full_disk(
    data_directory: pathlib.Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    fill: Callable[[pytest.MonkeyPatch], None],
) -> None:
    """Checks that templates can be listed and read, and the log says why."""
    _library(data_directory)
    fill(monkeypatch)
    store = stores.store(data_directory)

    store.prepare()

    (summary,) = store.summaries()
    assert store.content(summary.id) == _CONTENT
    assert "The disk is full" in caplog.text


def test_a_new_library_does_not_start_on_a_full_disk(
    data_directory: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Checks a disk without room for a database, which nothing could read."""
    _disk_full_while_making_folders(monkeypatch)

    with pytest.raises(errors.StartError, match="No space left"):
        stores.store(data_directory).prepare()
