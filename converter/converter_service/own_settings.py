"""Reads what another process of the same user can change of this one."""

import ctypes
import os
import pathlib
import platform
import resource

# The kernel's numbers of ioprio_get and sched_getattr, which Python lacks.
_CALLS = {"x86_64": (252, 315), "aarch64": (31, 275)}
_IOPRIO_GET, _SCHED_GETATTR = _CALLS[platform.machine()]
_IOPRIO_WHO_PROCESS = 1
# Linux numbers its resource limits from 0 to 15.
_LIMITS = 16
# The size of the kernel's struct sched_attr, with policy and priorities.
_ATTRIBUTES_BYTES = 56
_LIBC = ctypes.CDLL(None, use_errno=True)


def _attributes(thread: int) -> bytes:
    attributes = ctypes.create_string_buffer(_ATTRIBUTES_BYTES)
    if _LIBC.syscall(_SCHED_GETATTR, thread, attributes, len(attributes), 0):
        raise OSError(ctypes.get_errno(), "sched_getattr failed")
    return attributes.raw


def read() -> dict[str, object]:
    """Reads the limits, and how each thread is scheduled.

    Returns:
        Values by name, equal as long as nothing was changed.
    """
    limits = [resource.getrlimit(number) for number in range(_LIMITS)]
    tasks = pathlib.Path("/proc/self/task").iterdir()
    threads = sorted(int(task.name) for task in tasks)
    return {
        "limits": limits,
        "threads": threads,
        "scheduling": [_attributes(thread) for thread in threads],
        "processors": [os.sched_getaffinity(thread) for thread in threads],
        "disk priority": [
            _LIBC.syscall(_IOPRIO_GET, _IOPRIO_WHO_PROCESS, thread)
            for thread in threads
        ],
    }
