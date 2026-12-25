"""Lets the processes on one computer agree who may use a folder."""

from collections.abc import Iterator
import contextlib
import fcntl
import os
import pathlib

from app import errors


@contextlib.contextmanager
def held(
    folder: pathlib.Path, *, exclusive: bool, refusal: str
) -> Iterator[None]:
    """Locks a folder that exists, without waiting and without writing to it.

    The system lets go of the lock when the process ends, however it ends.

    Args:
        folder: The folder.
        exclusive: True to be its only holder. Others share it.
        refusal: What to say if the lock cannot be had.

    Yields:
        Nothing. The folder stays locked until the block ends.

    Raises:
        LockedError: Another holder excludes this one.
        OSError: The folder cannot be opened.
    """
    descriptor = os.open(folder, os.O_RDONLY | os.O_DIRECTORY)
    try:
        kind = fcntl.LOCK_EX if exclusive else fcntl.LOCK_SH
        try:
            fcntl.flock(descriptor, kind | fcntl.LOCK_NB)
        except BlockingIOError as error:
            raise errors.LockedError(refusal) from error
        yield
    finally:
        os.close(descriptor)
