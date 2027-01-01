"""Identifies storage reserved exclusively for one installation's gallery."""

import errno
import os
import pathlib
import stat

from app.library import file_folder

_PREFIX = b"Private blank PDF gallery v1\n"


def _marker(path: pathlib.Path, folder: int | None = None) -> bytes | None:
    try:
        descriptor = os.open(path, os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=folder)
    except OSError as error:
        if error.errno not in (errno.ENOENT, errno.ELOOP):
            raise
        return None
    try:
        if not stat.S_ISREG(os.fstat(descriptor).st_mode):
            return None
        size = len(_PREFIX) + 32
        data = os.read(descriptor, size + 1)
        if len(data) == size and data.startswith(_PREFIX):
            return data
    finally:
        os.close(descriptor)
    return None


def owner(directory: pathlib.Path) -> bytes | None:
    """Returns the installation marker even when the gallery is detached."""
    return _marker(directory / "gallery.owner")


def _create(path: pathlib.Path, data: bytes) -> None:
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW
    with os.fdopen(os.open(path, flags, 0o600), "wb") as file:
        file.write(data)
        file.flush()
        os.fsync(file.fileno())


def initialize(directory: pathlib.Path) -> None:
    """Reserves empty paths before creating matching private markers.

    Raises:
        FileExistsError: A key or ownership path is already occupied.
    """
    gallery = directory / "gallery"
    if gallery.exists(follow_symlinks=False):
        return
    for name in (
        "gallery.owner",
        "gallery.key",
        "gallery.key.part",
        "gallery.retired",
    ):
        if (directory / name).exists(follow_symlinks=False):
            raise FileExistsError(name)
    gallery.mkdir(mode=0o700)
    marker = _PREFIX + os.urandom(32)
    _create(gallery / "owner", marker)
    file_folder.FileFolder(gallery).flush()
    _create(directory / "gallery.owner", marker)
    file_folder.FileFolder(directory).flush()


def verify(directory: pathlib.Path, folder: int) -> None:
    """Checks both markers before granting access to the open folder.

    Raises:
        PermissionError: Ownership cannot be established.
    """
    expected = owner(directory)
    if not expected or _marker(pathlib.Path("owner"), folder) != expected:
        raise PermissionError("Unrecognized gallery storage.")
