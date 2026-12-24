"""A checking process that misbehaves as its argument says.

It runs as the real checking program does, with the check replaced.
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
import tempfile
import threading
import time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

# pylint: disable=wrong-import-position
from app import api_models
from app.word import check
from app.word import limits
from app.word import results


def _report(observed: dict[str, object]) -> results.Result:
    return results.Refused(
        code=api_models.ErrorCode.DAMAGED_FILE, message=json.dumps(observed)
    )


def _outcome(action: Callable[[], object]) -> str:
    try:
        action()
    except OSError as error:
        return errno.errorcode.get(error.errno or 0, type(error).__name__)
    except RuntimeError:
        return "RuntimeError"
    return "allowed"


class _Span(ctypes.Structure):
    _fields_ = [("base", ctypes.c_void_p), ("length", ctypes.c_size_t)]


def _read_memory(process: int, address: int) -> None:
    libc = ctypes.CDLL(None, use_errno=True)
    buffer = ctypes.create_string_buffer(8)
    local = _Span(ctypes.addressof(buffer), 8)
    remote = _Span(address, 8)
    read = libc.process_vm_readv(
        process, ctypes.byref(local), 1, ctypes.byref(remote), 1, 0
    )
    if read != 8:
        raise OSError(ctypes.get_errno(), "not read")


def _attempts(written: int, content: bytes) -> results.Result:
    child = _outcome(os.fork)
    return _report(
        {
            "open": _outcome(lambda: os.open("/etc/hostname", os.O_RDONLY)),
            "socket": _outcome(socket.socket),
            "fork": child,
            "thread": _outcome(lambda: threading.Thread(target=int).start()),
            "write": _outcome(lambda: os.write(written, b"x")),
            "memory": _outcome(
                lambda: _read_memory(os.getppid(), int(content))
            ),
            "core": resource.getrlimit(resource.RLIMIT_CORE),
            "cpu": resource.getrlimit(resource.RLIMIT_CPU),
            "address_space": resource.getrlimit(resource.RLIMIT_AS),
        }
    )


def _spin(unused_content: bytes) -> results.Result:
    while True:
        pass


def _sleep(unused_content: bytes) -> results.Result:
    time.sleep(60)
    raise AssertionError("Slept through every limit")


def _crash(unused_content: bytes) -> results.Result:
    os.kill(os.getpid(), signal.SIGKILL)
    raise AssertionError("Still alive")


def _allocate(unused_content: bytes) -> results.Result:
    held = bytearray(limits.ADDRESS_SPACE_BYTES)
    return _report({"held": len(held)})


def _write(output: bytes, status: int = 0) -> None:
    sys.stdin.buffer.read()
    sys.stdout.buffer.write(output)
    sys.stdout.flush()
    sys.exit(status)


def _flood() -> None:
    sys.stdin.buffer.read()
    # Bounded, so that an app without a limit fails the test instead of
    # filling memory.
    for _ in range(64):
        sys.stdout.buffer.write(b" " * 1024 * 1024)
    sys.exit(0)


def _accepted(fields: int = 1, notices: int = 0) -> bytes:
    field = {"id": "a", "label": "A", "occurrences": 1, "type": "text"}
    notice = {"code": "locked_content", "message": "m"}
    return json.dumps(
        {"fields": [field] * fields, "notices": [notice] * notices}
    ).encode()


def main() -> None:
    """Runs the named probe."""
    name = sys.argv[1]
    written = {
        "accepted": _accepted(),
        "most": _accepted(500, 50),
        "garbage": b"not json",
        "nothing": b"",
        "other-shape": b'{"fields": "a", "notices": []}',
        "extra-key": b'{"fields": [], "notices": [], "id": "x"}',
        "no-fields": _accepted(0),
        "too-many-fields": _accepted(501),
        "too-many-notices": _accepted(1, 51),
        "other-code": b'{"code": "server_busy", "message": "m"}',
        "long-message": json.dumps(
            {"code": "damaged_file", "message": "m" * 2_000}
        ).encode(),
    }
    if name in written:
        _write(written[name])
    elif name == "failed-exit":
        _write(_accepted(), status=1)
    elif name == "flood":
        _flood()
    elif name == "environment":
        environment = pathlib.Path("/proc/self/environ").read_bytes()
        check.main(lambda _: _report({"environment": environment.decode()}))
    elif name == "attempts":
        with tempfile.TemporaryFile(buffering=0) as output:
            descriptor = output.fileno()
            check.main(lambda content: _attempts(descriptor, content))
    elif name == "low-limit":
        limit = limits.ADDRESS_SPACE_BYTES // 2
        resource.setrlimit(resource.RLIMIT_AS, (limit, limit))
        check.main()
    elif name == "alarm":
        check.main(_sleep, seconds=1)
    else:
        check.main(
            {
                "spin": _spin,
                "sleep": _sleep,
                "crash": _crash,
                "allocate": _allocate,
            }[name]
        )


if __name__ == "__main__":
    main()
