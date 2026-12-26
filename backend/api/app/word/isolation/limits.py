"""Takes away from a process what checking a document does not need.

The limits work on Linux. Elsewhere a check has only its own process and a
time limit.
"""

import ctypes
import sys

# Address space, of which Python and its libraries use about 280 MB.
ADDRESS_SPACE_BYTES = 768 * 1024 * 1024
CPU_SECONDS = 12


def forbid_dumps() -> None:
    """Stops other processes of this user from reading this one's memory.

    It also stops this process from leaving memory dumps.

    Raises:
        OSError: The system did not allow the change.
    """
    set_dumpable = 4
    libc = ctypes.CDLL(None, use_errno=True)
    if libc.prctl(set_dumpable, 0, 0, 0, 0) != 0:
        raise OSError(ctypes.get_errno(), "Cannot forbid memory dumps")


def restrict() -> None:
    """Limits this process, which cannot be undone.

    Raises:
        OSError: A limit cannot be set.
        ValueError: A limit cannot be set.
    """
    if sys.platform != "linux":
        return
    import resource  # pylint: disable=import-outside-toplevel

    forbid_dumps()
    # The kernel ignores this limit for dumps sent to a program, except for
    # the value 1. A system that allows no dumps at all cannot set it.
    hard = resource.getrlimit(resource.RLIMIT_CORE)[1]
    core = 1 if hard == resource.RLIM_INFINITY else min(hard, 1)
    for kind, value in (
        (resource.RLIMIT_CORE, core),
        (resource.RLIMIT_CPU, CPU_SECONDS),
        (resource.RLIMIT_FSIZE, 0),
        (resource.RLIMIT_NPROC, 0),
        (resource.RLIMIT_NOFILE, 0),
        (resource.RLIMIT_AS, ADDRESS_SPACE_BYTES),
    ):
        resource.setrlimit(kind, (value, value))
