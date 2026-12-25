"""Forbids reading the service's memory."""

import ctypes
import os

_PR_SET_DUMPABLE = 4


def forbid_reading() -> None:
    """Closes this process's memory and open files to its own user.

    Raises:
        OSError: The system refused.
    """
    library = ctypes.CDLL(None, use_errno=True)
    if library.prctl(_PR_SET_DUMPABLE, 0, 0, 0, 0) != 0:
        raise OSError(ctypes.get_errno(), os.strerror(ctypes.get_errno()))
