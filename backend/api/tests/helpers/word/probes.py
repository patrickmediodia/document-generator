"""A document process that misbehaves, or is watched, as its argument says.

It runs as the real program does, with one part replaced.
"""

from collections.abc import Callable
import ctypes
import json
import mmap
import os
import pathlib
import platform
import resource
import socket
import sys
import threading
import time
import types
from unittest import mock

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[3]))

# pylint: disable=wrong-import-position
import attacks

from app import api_models
from app.word import check
from app.word import fill
from app.word import results
from app.word.isolation import limits
from app.word.isolation import system_calls
from app.word.package import archive


def _report(observed: dict[str, object]) -> results.Result:
    return results.Refused(
        code=api_models.ErrorCode.DAMAGED_FILE, message=json.dumps(observed)
    )


def _attempts(written: int, content: bytes) -> results.Result:
    child = attacks.outcome(os.fork)
    return _report(
        {
            "open": attacks.outcome(
                lambda: os.open("/etc/hostname", os.O_RDONLY)
            ),
            "socket": attacks.outcome(socket.socket),
            "fork": child,
            "thread": attacks.outcome(
                lambda: threading.Thread(target=int).start()
            ),
            "write": attacks.outcome(lambda: os.write(written, b"x")),
            "memory": attacks.outcome(
                lambda: attacks.read_memory(os.getppid(), int(content))
            ),
        }
    )


def _report_limits() -> None:
    # The filter refuses asking for a limit, so this sets them without it.
    limits.restrict()
    observed: dict[str, object] = {
        "core": resource.getrlimit(resource.RLIMIT_CORE),
        "cpu": resource.getrlimit(resource.RLIMIT_CPU),
        "address_space": resource.getrlimit(resource.RLIMIT_AS),
    }
    _write(_report(observed).model_dump_json().encode())


def _read_clock(unused_content: bytes) -> results.Result:
    number = system_calls.PROCESSORS[platform.machine()].calls["clock_gettime"]
    spec = (ctypes.c_long * 2)()
    monotonic = 1
    libc = ctypes.CDLL(None, use_errno=True)

    def read() -> None:
        if libc.syscall(number, monotonic, spec) != 0:
            raise OSError(ctypes.get_errno(), "not read")

    return results.Refused(
        code=api_models.ErrorCode.DAMAGED_FILE, message=attacks.outcome(read)
    )


def _check_and_note_when_read() -> None:
    state: list[str] = []
    stream = sys.stdin.buffer

    def read() -> bytes:
        state.append(attacks.outcome(system_calls.require_on))
        return stream.read()

    sys.stdin = types.SimpleNamespace(buffer=types.SimpleNamespace(read=read))
    check.main(
        lambda _: results.Refused(
            code=api_models.ErrorCode.DAMAGED_FILE, message=",".join(state)
        )
    )


def _check_without_a_filter() -> None:
    system_calls.prepare = lambda: lambda: None
    check.main()


def _check_opening_a_file_late() -> None:
    verify = archive.Archive.verify

    def open_and_verify(package: archive.Archive) -> None:
        os.close(os.open("/dev/null", os.O_RDONLY))
        verify(package)

    with mock.patch.object(archive.Archive, "verify", open_and_verify):
        check.main()


def _prepare_32_bit_call() -> Callable[[], int]:
    """Writes the code of a getpid as a 32-bit program makes it, on Intel.

    Returns:
        A function that makes the call. It needs no file and no new memory, so
        it works under the filter.
    """
    # mov eax, 20; int 0x80; ret
    code = b"\xb8\x14\x00\x00\x00\xcd\x80\xc3"
    every = mmap.PROT_READ | mmap.PROT_WRITE | mmap.PROT_EXEC
    memory = mmap.mmap(-1, mmap.PAGESIZE, prot=every)
    memory.write(code)
    address = ctypes.addressof(ctypes.c_char.from_buffer(memory))
    function = ctypes.CFUNCTYPE(ctypes.c_int)(address)

    def call() -> int:
        # The code is in this memory, so the function keeps it.
        assert not memory.closed
        answer: object = function()
        assert isinstance(answer, int)
        return answer

    return call


def _check_making_a_32_bit_call() -> None:
    call = _prepare_32_bit_call()

    def survive(unused_content: bytes) -> results.Result:
        return _report({"answer": call()})

    check.main(survive)


def _spin(unused_content: bytes) -> results.Result:
    while True:
        pass


def _sleep() -> None:
    # The filter refuses sleeping, so this waits without it.
    sys.stdin.buffer.read()
    time.sleep(60)
    raise AssertionError("Slept through every limit")


def _crash(unused_content: bytes) -> results.Result:
    # Reading address 0 ends the process as a fault in a library does.
    ctypes.string_at(0)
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


def _report_environment() -> None:
    environment = pathlib.Path("/proc/self/environ").read_bytes()
    check.main(lambda _: _report({"environment": environment.decode()}))


def _complain() -> None:
    sys.stderr.write("Secret text of a document")
    sys.stderr.flush()
    _write(_accepted())


def _check_attempts() -> None:
    # A file in memory, left open as the filter refuses closing it.
    written_to = os.memfd_create("written")
    check.main(lambda content: _attempts(written_to, content))


def _check_under_a_low_limit() -> None:
    limit = limits.ADDRESS_SPACE_BYTES // 2
    resource.setrlimit(resource.RLIMIT_AS, (limit, limit))
    check.main()


def _fill_with_little_memory() -> None:
    restrict = limits.restrict

    def leave_little() -> None:
        # What Python itself takes differs by 200 MB between computers.
        pages = pathlib.Path("/proc/self/statm").read_text(encoding="utf-8")
        used = int(pages.split()[0]) * mmap.PAGESIZE
        limits.ADDRESS_SPACE_BYTES = used + 36 * 1024 * 1024
        restrict()

    with mock.patch.object(limits, "restrict", leave_little):
        fill.main()


# Programs that do something of their own.
_PROGRAMS: dict[str, Callable[[], None]] = {
    "failed-exit": lambda: _write(_accepted(), status=1),
    "flood": _flood,
    "sleep": _sleep,
    "environment": _report_environment,
    "complain": _complain,
    "attempts": _check_attempts,
    "limits": _report_limits,
    "on-when-read": _check_and_note_when_read,
    "no-filter": _check_without_a_filter,
    "late-file": _check_opening_a_file_late,
    "32-bit-call": _check_making_a_32_bit_call,
    "32-bit-call-unfiltered": lambda: _write(
        str(_prepare_32_bit_call()()).encode()
    ),
    "low-limit": _check_under_a_low_limit,
    "fill-little-memory": _fill_with_little_memory,
    "alarm": lambda: check.main(_spin, seconds=1),
}
# Checks that replace the real one, under the limits.
_CHECKS: dict[str, Callable[[bytes], results.Result]] = {
    "spin": _spin,
    "crash": _crash,
    "allocate": _allocate,
    "clock": _read_clock,
}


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
    elif name in _PROGRAMS:
        _PROGRAMS[name]()
    else:
        check.main(_CHECKS[name])


if __name__ == "__main__":
    main()
