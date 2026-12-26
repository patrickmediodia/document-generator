"""Sets the limits of a document check, and lists what still works.

It leaves out the filter of system calls, which would hide a missing limit.
"""

from collections.abc import Callable
import json
import os
import pathlib
import signal
import socket

from app.word.isolation import limits


def write_file() -> None:
    """Creates a file in the data folder and writes to it."""
    pathlib.Path("/data/.docgen-write-probe").write_bytes(b"x")


def read_file() -> None:
    """Opens a file that anyone can read."""
    pathlib.Path("/etc/hostname").read_bytes()


def connect() -> None:
    """Opens a network socket."""
    socket.socket().close()


def start_process() -> None:
    """Starts a second process."""
    if os.fork() == 0:
        os.kill(os.getpid(), signal.SIGKILL)


def refused(attempt: Callable[[], None]) -> bool:
    """Tries something that a check must not be able to do.

    Returns:
        True if the system refused.
    """
    try:
        attempt()
    except OSError:
        return True
    return False


limits.restrict()
attempts = (write_file, read_file, connect, start_process)
print(json.dumps([a.__name__ for a in attempts if not refused(a)]))
