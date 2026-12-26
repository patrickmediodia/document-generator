"""Ends every other process in the container, and collects what ended."""

import contextlib
import os
import signal
import sys


def end_all_others() -> dict[int, int]:
    """Kills every process this one may signal, which none can escape.

    Only process 1 of a container may do this. Anywhere else it would end
    the session of whoever runs the program.

    Returns:
        The wait status of every process collected, by process number.
    """
    if os.getpid() != 1:
        sys.exit("The converter runs only as process 1 of its container.")
    statuses: dict[int, int] = {}
    # A process that the runtime puts beside the service, for a health check
    # say, may refuse the signal. All others still get it, and the loop below
    # waits for every one that descends from the service.
    with contextlib.suppress(ProcessLookupError, PermissionError):
        os.kill(-1, signal.SIGKILL)
    while True:
        try:
            process, status = os.waitpid(-1, 0)
        except ChildProcessError:
            return statuses
        statuses[process] = status
