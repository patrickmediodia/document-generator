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
    with contextlib.suppress(ProcessLookupError):
        os.kill(-1, signal.SIGKILL)
    while True:
        try:
            process, status = os.waitpid(-1, 0)
        except ChildProcessError:
            return statuses
        statuses[process] = status
