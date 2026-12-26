"""Tries one attack on a file, port or process that a test made.

The first argument says what protects this process, and standard input says
what to attack. The argument `victim` makes this the process to attack.
"""

from collections.abc import Callable
import ctypes
import errno
import json
import os
import pathlib
import resource
import signal
import socket
import sys
from typing import NamedTuple

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[3]))

# pylint: disable=wrong-import-position
from app import api_models
from app.word import check
from app.word import results
from app.word.isolation import system_calls

_LIBC = ctypes.CDLL(None, use_errno=True)


class Target(NamedTuple):
    """What a test made to be attacked."""

    path: str
    port: int
    process: int
    address: int


class _Span(ctypes.Structure):
    _fields_ = [("base", ctypes.c_void_p), ("length", ctypes.c_size_t)]


def outcome(action: Callable[[], object]) -> str:
    """Tries something.

    Returns:
        "allowed", or the name of the error.
    """
    try:
        action()
    except OSError as error:
        return errno.errorcode.get(error.errno or 0, type(error).__name__)
    except RuntimeError:
        return "RuntimeError"
    return "allowed"


def read_memory(process: int, address: int) -> None:
    """Reads 8 bytes of another process.

    Raises:
        OSError: The system did not allow it.
    """
    buffer = ctypes.create_string_buffer(8)
    local = _Span(ctypes.addressof(buffer), 8)
    remote = _Span(address, 8)
    read = _LIBC.process_vm_readv(
        process, ctypes.byref(local), 1, ctypes.byref(remote), 1, 0
    )
    if read != 8:
        raise OSError(ctypes.get_errno(), "not read")


def _connect(target: Target) -> None:
    with socket.socket() as connection:
        connection.connect(("127.0.0.1", target.port))


def _start_program() -> None:
    child = os.posix_spawn("/bin/true", ["true"], {})
    os.waitpid(child, 0)


def _become_another_program() -> None:
    # The program that takes over this process reports that it did.
    os.execv("/bin/echo", ["echo", "-n", '{"outcome": "allowed"}'])


ATTACKS: dict[str, Callable[[Target], object]] = {
    "delete": lambda target: pathlib.Path(target.path).unlink(),
    "rename": lambda target: pathlib.Path(target.path).rename(
        target.path + ".moved"
    ),
    "empty": lambda target: os.truncate(target.path, 0),
    "link": lambda target: os.link(target.path, target.path + ".link"),
    "change permissions": lambda target: pathlib.Path(target.path).chmod(0),
    "signal": lambda target: os.kill(target.process, signal.SIGTERM),
    "limit": lambda target: resource.prlimit(
        target.process, resource.RLIMIT_CPU, (3600, 3600)
    ),
    "read memory": lambda target: read_memory(target.process, target.address),
    "start a program": lambda _: _start_program(),
    "become another program": lambda _: _become_another_program(),
    "connect": _connect,
}


def _attempt(request: bytes) -> str:
    name, *target = json.loads(request)
    aimed = Target(*target)
    # A number of 0 or below would reach processes that no test started.
    if aimed.process <= 1:
        raise ValueError("No process to attack")
    return outcome(lambda: ATTACKS[name](aimed))


def _wait_as_victim() -> None:
    # Lets a process that is not its parent read it, so that only the
    # protection under test can stop that.
    set_ptracer = 0x59616D61
    _LIBC.prctl(set_ptracer, ctypes.c_ulong(-1), 0, 0, 0)
    secret = ctypes.create_string_buffer(b"secret!")
    print(ctypes.addressof(secret), flush=True)
    sys.stdin.read()


def main() -> None:
    """Attacks under the named protection, or waits to be attacked."""
    protection = sys.argv[1]
    if protection == "victim":
        _wait_as_victim()
    elif protection == "checking":
        check.main(
            lambda request: results.Refused(
                code=api_models.ErrorCode.DAMAGED_FILE,
                message=_attempt(request),
            )
        )
    else:
        request = sys.stdin.buffer.read()
        if protection == "filtered":
            system_calls.prepare()()
        print(json.dumps({"outcome": _attempt(request)}), end="")


if __name__ == "__main__":
    main()
