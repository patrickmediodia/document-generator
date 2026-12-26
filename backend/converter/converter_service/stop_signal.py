"""Ends the service when the container runtime asks, and at no other time."""

import os
import signal
import threading

# What a kill() leaves in a signal's details. No sender inside can forge it.
_FROM_KILL = 0


def _wait() -> None:
    while True:
        received = signal.sigwaitinfo([signal.SIGTERM])
        # A sender outside the container has no process number inside it.
        if received.si_code == _FROM_KILL and received.si_pid == 0:
            # Only this ends the whole process from a second thread.
            os._exit(0)  # pylint: disable=protected-access


def handle() -> None:
    """Heeds the stop signal only from outside the container.

    Process 1 ignores every other signal from inside, as long as it has no
    handler for it.
    """
    signal.signal(signal.SIGINT, signal.SIG_DFL)
    signal.pthread_sigmask(signal.SIG_BLOCK, [signal.SIGTERM])
    threading.Thread(target=_wait, daemon=True).start()
