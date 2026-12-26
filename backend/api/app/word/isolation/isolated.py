"""Runs work on a document in a process that has limited itself.

A file comes on standard input and the answer goes to standard output. The
process warms up before it limits itself, because Python and its libraries
open files the first time they need some of their parts. It reads the file
only once it is limited, so that the file cannot act on an unlimited process.
"""

from collections.abc import Callable
import signal
import sys

from app.word.isolation import limits
from app.word.isolation import system_calls

SETUP_FAILED_EXIT = 3


def run(
    work: Callable[[bytes], bytes],
    warm_up: Callable[[], bool],
    too_large: bytes,
    seconds: int,
) -> None:
    """Limits the process, reads a file, does the work and writes the result.

    Args:
        work: Turns the input into the output under the limits.
        warm_up: Does the same kind of work on a sample, and says whether it
            succeeded.
        too_large: The output when memory runs out. It is made beforehand,
            while there is memory to make it with.
        seconds: When the process ends, whatever it is doing.
    """
    if sys.platform != "win32":
        signal.alarm(seconds)
    if not warm_up():
        sys.exit(SETUP_FAILED_EXIT)
    try:
        turn_filter_on = system_calls.prepare()
        limits.restrict()
        turn_filter_on()
        system_calls.require_on()
    except OSError, ValueError:
        sys.exit(SETUP_FAILED_EXIT)
    try:
        output = work(sys.stdin.buffer.read())
    except MemoryError:
        output = too_large
    sys.stdout.buffer.write(output)
