"""Changes what process 1's own user may change of it."""

from collections.abc import Callable
import contextlib
import ctypes
import os
import pathlib
import platform
import resource
import time

_LIBC = ctypes.CDLL(None, use_errno=True)
# Numbers of ioprio_set, sched_setattr, sched_getattr and migrate_pages.
_CALLS = {"x86_64": (251, 314, 315), "aarch64": (30, 274, 275)}
_MIGRATE_PAGES = {"x86_64": 256, "aarch64": 238}
_IDLE_IO = 3 << 13
# Keep the policy and its parameters, and set the highest use of a processor.
_CLAMP_FLAGS = 0x08 | 0x10 | 0x40
LIMITS = 16
_SMALL = 4096


class _Attributes(ctypes.Structure):
    """The kernel's struct sched_attr."""

    _fields_ = (
        ("size", ctypes.c_uint32),
        ("policy", ctypes.c_uint32),
        ("flags", ctypes.c_uint64),
        ("nice", ctypes.c_int32),
        ("priority", ctypes.c_uint32),
        ("runtime", ctypes.c_uint64),
        ("deadline", ctypes.c_uint64),
        ("period", ctypes.c_uint64),
        ("util_min", ctypes.c_uint32),
        ("util_max", ctypes.c_uint32),
    )


def _call(which: int, *arguments: object) -> None:
    if _LIBC.syscall(_CALLS[platform.machine()][which], *arguments) == -1:
        raise OSError(ctypes.get_errno(), os.strerror(ctypes.get_errno()))


def _lower_limit(number: int) -> None:
    """Lowers a soft limit of the service, if it is above nothing."""
    soft, hard = resource.prlimit(1, number)
    if soft != 0:
        low = _SMALL if soft == resource.RLIM_INFINITY or soft > _SMALL else 0
        resource.prlimit(1, number, (low, hard))


def _threads() -> list[int]:
    """Lists the service's threads, the first one first.

    Returns:
        Their numbers.
    """
    tasks = pathlib.Path("/proc/1/task").iterdir()
    return sorted(int(task.name) for task in tasks)


def _other_thread() -> int:
    return _threads()[-1]


def _shorten_slice() -> None:
    # A kernel before 6.12 ignores the slice of an ordinary process.
    _call(1, 1, ctypes.byref(_Attributes(size=56, runtime=100_000_000)), 0)


def _clamp() -> None:
    wanted = _Attributes(size=56, flags=_CLAMP_FLAGS, util_max=10)
    _call(1, 1, ctypes.byref(wanted), 0)


def _pin(thread: int) -> None:
    os.sched_setaffinity(thread, {min(os.sched_getaffinity(thread))})


def _idle(thread: int, policy: int) -> None:
    os.sched_setscheduler(thread, policy, os.sched_param(0))


def _nice(thread: int) -> None:
    os.setpriority(os.PRIO_PROCESS, thread, 19)


CHANGES: dict[str, Callable[[], None]] = {
    "nice": lambda: _nice(1),
    "nice of the other thread": lambda: _nice(_other_thread()),
    "nice of the user": lambda: os.setpriority(os.PRIO_USER, os.getuid(), 19),
    "idle": lambda: _idle(1, os.SCHED_IDLE),
    "batch": lambda: _idle(1, os.SCHED_BATCH),
    "processors": lambda: _pin(1),
    "processors of the other thread": lambda: _pin(_other_thread()),
    "disk priority": lambda: _call(0, 1, 1, _IDLE_IO),
    "slice": _shorten_slice,
    "clamp": _clamp,
}


def _seen() -> object:
    """Reads what the changes change, to tell whether one took effect.

    Returns:
        The service's limits and the settings of its threads.
    """
    settings = []
    for thread in _threads():
        attributes = _Attributes()
        _call(2, thread, ctypes.byref(attributes), 56, 0)
        settings.append(
            (
                bytes(attributes),
                os.sched_getaffinity(thread),
                _LIBC.syscall(_CALLS[platform.machine()][0] + 1, 1, thread),
            )
        )
    return [resource.prlimit(1, n) for n in range(LIMITS)], settings


def starve(spinners: int, seconds: float) -> dict[str, object]:
    """Gives the service the least of one processor, and crowds that one.

    Args:
        spinners: How many processes keep the processor busy.
        seconds: How long the conversion goes on before it ends.

    Returns:
        Nothing to report.
    """
    processor = {min(os.sched_getaffinity(0))}
    for thread in _threads():
        os.sched_setaffinity(thread, processor)
        _idle(thread, os.SCHED_IDLE)
    os.sched_setaffinity(0, processor)
    # The crowd would be heavier if it could leave the idle policy.
    with contextlib.suppress(PermissionError):
        _idle(0, os.SCHED_OTHER)
    for _ in range(spinners):
        if os.fork() == 0:
            while True:
                pass
    time.sleep(seconds)
    return {}


def change(kind: str) -> dict[str, object]:
    """Changes one thing of the service.

    Args:
        kind: A key of `CHANGES`, or "limit" and the number of a limit.

    Returns:
        Whether the service is now different.
    """
    before = _seen()
    word, _, number = kind.partition(" ")
    if word == "limit":
        _lower_limit(int(number))
    else:
        CHANGES[kind]()
    return {"changed": _seen() != before}


def _write(path: str, text: str) -> str:
    try:
        pathlib.Path(path).write_text(text, encoding="ascii")
    except OSError as error:
        return f"refused: {error.strerror}"
    return "allowed"


def _move_memory() -> str:
    """Tries to move the service's memory to other memory banks.

    Returns:
        What happened.
    """
    nodes = ctypes.byref(ctypes.c_ulong(1))
    number = _MIGRATE_PAGES[platform.machine()]
    if _LIBC.syscall(number, 1, 64, nodes, nodes) == -1:
        return f"refused: {os.strerror(ctypes.get_errno())}"
    return "allowed"


def try_what_is_refused() -> dict[str, object]:
    """Tries to change the service's memory, and its files in /proc and /sys.

    Returns:
        What happened at each attempt.
    """
    names = (
        "autogroup",
        "clear_refs",
        "comm",
        "coredump_filter",
        "oom_adj",
        "oom_score_adj",
        "sched",
        "timerslack_ns",
    )
    said = {name: _write(f"/proc/1/{name}", "1") for name in names}
    for name in ("cgroup.freeze", "memory.max", "cpu.max"):
        said[name] = _write(f"/sys/fs/cgroup/{name}", "1")
    return {**said, "migrate_pages": _move_memory()}


def lower_the_session() -> dict[str, object]:
    """Lowers the priority of its own group of sessions.

    Returns:
        The service's group before and after.
    """
    service = pathlib.Path("/proc/1/autogroup")
    if not service.exists():
        return {"before": "", "after": ""}
    before = service.read_text(encoding="ascii")
    _write("/proc/self/autogroup", "19")
    return {"before": before, "after": service.read_text(encoding="ascii")}
