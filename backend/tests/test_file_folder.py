"""Tests the folder that keeps the files of the library."""

from collections.abc import Callable
import errno
import hashlib
import os
import pathlib

import pytest

from app import errors
from app import file_folder

_CONTENT = bytes(range(256)) * 64
_SHA256 = hashlib.sha256(_CONTENT).hexdigest()


@pytest.fixture(name="folder")
def _folder(data_directory: pathlib.Path) -> file_folder.FileFolder:
    folder = file_folder.FileFolder(data_directory)
    folder.create()
    return folder


@pytest.fixture(name="path")
def _path(data_directory: pathlib.Path) -> pathlib.Path:
    return data_directory / "files" / _SHA256[:2] / _SHA256


def test_keeps_every_byte(
    folder: file_folder.FileFolder, path: pathlib.Path
) -> None:
    """Checks the name, the bytes and what is read back."""
    folder.write(_SHA256, _CONTENT)

    assert path.read_bytes() == _CONTENT
    assert folder.read(_SHA256, len(_CONTENT)) == _CONTENT
    assert list(path.parent.iterdir()) == [path]


def test_is_private_and_never_executable(
    folder: file_folder.FileFolder,
    data_directory: pathlib.Path,
    path: pathlib.Path,
) -> None:
    """Checks the permissions under a generous umask."""
    previous = os.umask(0o022)
    try:
        folder.write(_SHA256, _CONTENT)
    finally:
        os.umask(previous)

    assert path.stat().st_mode & 0o777 == 0o600
    for directory in (data_directory / "files", path.parent):
        assert directory.stat().st_mode & 0o777 == 0o700


def test_closes_a_files_folder_that_was_opened_up(
    folder: file_folder.FileFolder, data_directory: pathlib.Path
) -> None:
    """Checks a folder that was copied back with wide permissions."""
    (data_directory / "files").chmod(0o755)

    folder.create()

    assert (data_directory / "files").stat().st_mode & 0o777 == 0o700


def test_the_files_folder_may_be_a_link(
    data_directory: pathlib.Path, tmp_path: pathlib.Path, path: pathlib.Path
) -> None:
    """Checks a library whose files are on a larger disk."""
    larger = tmp_path / "larger"
    larger.mkdir()
    data_directory.mkdir()
    (data_directory / "files").symlink_to(larger)
    folder = file_folder.FileFolder(data_directory)
    folder.create()

    folder.write(_SHA256, _CONTENT)

    assert (larger / _SHA256[:2] / _SHA256).read_bytes() == _CONTENT
    assert folder.has_files()


def test_does_not_follow_a_link(
    folder: file_folder.FileFolder,
    tmp_path: pathlib.Path,
    path: pathlib.Path,
) -> None:
    """Checks a link where the file should be, and one where it is written."""
    target = tmp_path / "target"
    target.write_bytes(_CONTENT)
    path.symlink_to(target)

    assert folder.read(_SHA256, len(_CONTENT)) is None

    path.with_name(f"{_SHA256}.part").symlink_to(target)
    folder.write(_SHA256, _CONTENT)

    assert not path.is_symlink()
    assert folder.read(_SHA256, len(_CONTENT)) == _CONTENT
    assert target.read_bytes() == _CONTENT


def test_a_pipe_is_not_waited_for(
    folder: file_folder.FileFolder, path: pathlib.Path
) -> None:
    """Checks a pipe where the file should be."""
    os.mkfifo(path)

    assert folder.read(_SHA256, len(_CONTENT)) is None

    folder.write(_SHA256, _CONTENT)
    assert folder.read(_SHA256, len(_CONTENT)) == _CONTENT


def _changed(path: pathlib.Path) -> None:
    path.write_bytes(_CONTENT[:-1] + b"?")


def _cut(path: pathlib.Path) -> None:
    path.write_bytes(_CONTENT[:100])


@pytest.mark.parametrize("spoil", [_changed, _cut, pathlib.Path.unlink])
def test_finds_a_changed_cut_or_missing_file(
    folder: file_folder.FileFolder,
    path: pathlib.Path,
    spoil: Callable[[pathlib.Path], None],
) -> None:
    """Checks that only the very bytes are read back."""
    folder.write(_SHA256, _CONTENT)

    spoil(path)

    assert folder.read(_SHA256, len(_CONTENT)) is None


def test_a_file_of_another_size_is_damaged(
    folder: file_folder.FileFolder, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Checks that a file of another size is not even read."""
    folder.write(_SHA256, _CONTENT)

    def never(*args: object, **kwargs: object) -> None:
        raise AssertionError("read")

    monkeypatch.setattr(hashlib, "sha256", never)

    assert folder.read(_SHA256, len(_CONTENT) - 1) is None


def test_flushes_the_file_then_renames_then_flushes_the_folder(
    folder: file_folder.FileFolder, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Checks the order that keeps a file through a power cut."""
    done: list[str] = []
    flush = os.fsync
    rename = pathlib.Path.replace

    def recorded_flush(descriptor: int) -> None:
        done.append(os.readlink(f"/proc/self/fd/{descriptor}"))
        flush(descriptor)

    def recorded_rename(
        source: pathlib.Path, target: pathlib.Path
    ) -> pathlib.Path:
        done.append("rename")
        return rename(source, target)

    monkeypatch.setattr(os, "fsync", recorded_flush)
    monkeypatch.setattr(pathlib.Path, "replace", recorded_rename)

    folder.write(_SHA256, _CONTENT)
    folder.flush_folder(_SHA256)

    assert [pathlib.Path(each).name for each in done] == [
        f"{_SHA256}.part",
        "rename",
        _SHA256[:2],
    ]


def test_a_full_disk_leaves_no_part(
    folder: file_folder.FileFolder,
    path: pathlib.Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Checks a write that fails."""

    def full(descriptor: int) -> None:
        raise OSError(errno.ENOSPC, "No space left on device")

    monkeypatch.setattr(os, "fsync", full)

    with pytest.raises(errors.StorageError):
        folder.write(_SHA256, _CONTENT)

    assert not list(path.parent.iterdir())


def test_removes_the_file_and_what_was_left_of_writing_it(
    folder: file_folder.FileFolder, path: pathlib.Path
) -> None:
    """Checks a removal, and one with nothing to remove."""
    folder.write(_SHA256, _CONTENT)
    path.with_name(f"{_SHA256}.part").write_bytes(b"half")

    folder.remove(_SHA256)
    folder.remove(_SHA256)

    assert not list(path.parent.iterdir())
    assert not folder.has_files()


def test_has_files_only_in_its_own_folders(
    folder: file_folder.FileFolder, data_directory: pathlib.Path
) -> None:
    """Checks a disk's own folder, which may not even be readable."""
    lost = data_directory / "files" / "lost+found"
    lost.mkdir(mode=0o000)
    try:
        assert not folder.has_files()
    finally:
        lost.chmod(0o700)
