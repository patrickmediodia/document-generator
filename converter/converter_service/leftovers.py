"""Empties every place where a document can leave something."""

import os
import pathlib
import shutil
import stat

# Podman also makes /run/lock writable in a container that is read-only.
PLACES = tuple(
    map(
        pathlib.Path,
        ("/tmp", "/var/tmp", "/dev/shm", "/dev/mqueue", "/run/lock"),
    )
)
# Each lists, under one line of headings, what outlives its process.
SHARED = tuple(
    pathlib.Path("/proc/sysvipc", kind) for kind in ("shm", "msg", "sem")
)


class KeptError(Exception):
    """Something of a document cannot be removed."""


def _open_up(folder: pathlib.Path) -> None:
    """Makes every folder below one listable and writable again."""
    for _, names, _, parent in os.fwalk(folder):
        for name in names:
            found = os.stat(name, dir_fd=parent, follow_symlinks=False)
            if stat.S_ISDIR(found.st_mode):
                os.chmod(name, stat.S_IRWXU, dir_fd=parent)


def _remove(path: pathlib.Path) -> None:
    if path.is_symlink() or not path.is_dir():
        path.unlink()
        return
    path.chmod(stat.S_IRWXU)
    _open_up(path)
    shutil.rmtree(path)


def empty() -> None:
    """Removes every file from the places, and checks the shared memory.

    Raises:
        KeptError: Something stays, so only a new container is clean.
    """
    try:
        for place in filter(pathlib.Path.is_dir, PLACES):
            for path in place.iterdir():
                _remove(path)
        if any(len(kind.read_bytes().splitlines()) > 1 for kind in SHARED):
            raise KeptError
    except OSError as error:
        raise KeptError from error
