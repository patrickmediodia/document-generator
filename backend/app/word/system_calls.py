"""Refuses every system call that work on a document does not need.

Linux calls the filter seccomp, and it cannot be undone. A refused call fails
with "Operation not permitted". Elsewhere nothing is refused.
"""

from collections.abc import Callable
import ctypes
import errno
import platform
import sys
from typing import NamedTuple


class Processor(NamedTuple):
    """How one kind of processor numbers the calls."""

    audit_arch: int
    calls: dict[str, int]


# By the name that `platform.machine` gives.
PROCESSORS = {
    "x86_64": Processor(
        audit_arch=0xC000003E,
        calls={
            # The document comes in and the answer goes out.
            "read": 0,
            "write": 1,
            # Memory, up to the limit on address space.
            "brk": 12,
            "mmap": 9,
            "munmap": 11,
            # The time. Only some computers' clocks need a call for it.
            "clock_gettime": 228,
            # Ending.
            "exit_group": 231,
        },
    ),
    "aarch64": Processor(
        audit_arch=0xC00000B7,
        calls={
            "read": 63,
            "write": 64,
            "brk": 214,
            "mmap": 222,
            "munmap": 215,
            "clock_gettime": 113,
            "exit_group": 94,
        },
    ),
}

# Instructions of the kernel's filter language.
_LOAD = 0x20
_JUMP_IF_EQUAL = 0x15
_RETURN = 0x06
# Where the kernel puts what a filter reads about a call.
_CALL_NUMBER_OFFSET = 0
_ARCH_OFFSET = 4
# What a filter answers.
_ALLOW = 0x7FFF0000
_REFUSE = 0x00050000 | errno.EPERM
_END_PROCESS = 0x80000000
# Operations of `prctl`.
_GET_SECCOMP = 21
_SET_SECCOMP = 22
_SET_NO_NEW_PRIVS = 38
_FILTER_MODE = 2


class _Instruction(ctypes.Structure):
    _fields_ = [
        ("code", ctypes.c_uint16),
        ("jump_if_true", ctypes.c_uint8),
        ("jump_if_false", ctypes.c_uint8),
        ("value", ctypes.c_uint32),
    ]


class _Program(ctypes.Structure):
    _fields_ = [
        ("length", ctypes.c_uint16),
        ("instructions", ctypes.POINTER(_Instruction)),
    ]


def unsupported_reason() -> str | None:
    """Says why the filter cannot work here.

    Returns:
        The reason, or None if it can, or if this is not Linux.
    """
    machine = platform.machine()
    # A 32-bit Python numbers its calls differently on the same processor.
    if sys.platform != "linux" or (
        machine in PROCESSORS and sys.maxsize > 2**32
    ):
        return None
    return (
        "Under Linux, documents can only be checked by a 64-bit Python on a "
        f"64-bit Intel or ARM processor, not on {machine}."
    )


def _filter(processor: Processor) -> list[_Instruction]:
    calls = list(processor.calls.values())
    return [
        # A call made for another processor type has other numbers.
        _Instruction(_LOAD, 0, 0, _ARCH_OFFSET),
        _Instruction(_JUMP_IF_EQUAL, 1, 0, processor.audit_arch),
        _Instruction(_RETURN, 0, 0, _END_PROCESS),
        _Instruction(_LOAD, 0, 0, _CALL_NUMBER_OFFSET),
        # A listed call jumps over the later comparisons and the refusal.
        *(
            _Instruction(_JUMP_IF_EQUAL, len(calls) - index, 0, number)
            for index, number in enumerate(calls)
        ),
        _Instruction(_RETURN, 0, 0, _REFUSE),
        _Instruction(_RETURN, 0, 0, _ALLOW),
    ]


def prepare() -> Callable[[], None]:
    """Makes the filter ready, which needs files that the limits take away.

    Returns:
        A function that turns the filter on, and raises OSError if it cannot.

    Raises:
        OSError: The filter cannot work on this processor.
    """
    if sys.platform != "linux":
        return lambda: None
    reason = unsupported_reason()
    if reason is not None:
        raise OSError(reason)
    steps = _filter(PROCESSORS[platform.machine()])
    instructions = (_Instruction * len(steps))(*steps)
    program = _Program(len(steps), instructions)
    libc = ctypes.CDLL(None, use_errno=True)
    prctl = libc.prctl

    def install() -> None:
        # Without this, only the administrator may add a filter.
        if prctl(_SET_NO_NEW_PRIVS, 1, 0, 0, 0) != 0 or prctl(
            _SET_SECCOMP, _FILTER_MODE, ctypes.byref(program), 0, 0
        ):
            raise OSError(ctypes.get_errno(), "Cannot filter system calls")

    return install


def require_on() -> None:
    """Confirms the filter, by making a harmless call that is not listed.

    Raises:
        OSError: The call was not refused, so the filter is not on.
    """
    if sys.platform != "linux":
        return
    libc = ctypes.CDLL(None, use_errno=True)
    # Asks whether this process has a filter, and changes nothing.
    answer = libc.prctl(_GET_SECCOMP, 0, 0, 0, 0)
    if answer != -1 or ctypes.get_errno() != errno.EPERM:
        raise OSError("The filter of system calls is not on")
