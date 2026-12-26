"""Empties every place where a document can leave something."""

from collections.abc import Iterator
import os
import pathlib
import stat
import time
import uuid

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
# What is left after this long is for the next start.
SECONDS = 10
_FOLDER = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW


class KeptError(Exception):
    """Something of a document is still there."""


def _entries(folder: int, deadline: float) -> Iterator[os.DirEntry[str]]:
    """Reads a folder a little at a time, however much it holds.

    Yields:
        Each entry.

    Raises:
        KeptError: The time for emptying is over.
    """
    with os.scandir(folder) as entries:
        for entry in entries:
            if time.monotonic() > deadline:
                raise KeptError
            yield entry


def _holds_something(folder: int) -> bool:
    with os.scandir(folder) as entries:
        return next(entries, None) is not None


def _take_apart(name: str, place: int, deadline: float) -> None:
    """Removes a folder of a place, but moves its folders up into the place."""
    # A document may have taken away the rights to read or change it.
    os.chmod(name, stat.S_IRWXU, dir_fd=place)
    folder = os.open(name, _FOLDER, dir_fd=place)
    try:
        for entry in _entries(folder, deadline):
            if not entry.is_dir(follow_symlinks=False):
                os.unlink(entry.name, dir_fd=folder)
                continue
            # Moving a folder needs the right to write in it.
            os.chmod(entry.name, stat.S_IRWXU, dir_fd=folder)
            os.rename(
                entry.name,
                uuid.uuid4().hex,
                src_dir_fd=folder,
                dst_dir_fd=place,
            )
    finally:
        os.close(folder)
    os.rmdir(name, dir_fd=place)


def _empty_place(place: int, deadline: float) -> None:
    """Removes all that a place holds, however deep.

    Folders from further down come up to be taken apart in turn. So never
    more than two folders are open, and no path grows.
    """
    while _holds_something(place):
        for entry in _entries(place, deadline):
            if entry.is_dir(follow_symlinks=False):
                _take_apart(entry.name, place, deadline)
            else:
                os.unlink(entry.name, dir_fd=place)


def empty() -> None:
    """Removes every file from the places, and checks the shared memory.

    Raises:
        KeptError: Something stays. A restart goes on from here.
    """
    deadline = time.monotonic() + SECONDS
    try:
        for path in filter(pathlib.Path.is_dir, PLACES):
            place = os.open(path, _FOLDER)
            try:
                _empty_place(place, deadline)
            finally:
                os.close(place)
        if any(len(kind.read_bytes().splitlines()) > 1 for kind in SHARED):
            raise KeptError
    except OSError as error:
        raise KeptError from error
