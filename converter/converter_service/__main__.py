"""Connects to the app, and handles one document after another."""

import logging
import socket
import time

from converter_service import conversion
from converter_service import ending
from converter_service import leftovers
from converter_service import messages
from converter_service import result
from converter_service import stop_signal

SOCKET = "/run/converter/converter.sock"
RETRY_SECONDS = 0.5
# Sentences are fixed: nothing of a document may reach the logs.
_log = logging.getLogger("converter")


def _clean() -> None:
    ending.end_all_others()
    leftovers.empty()


def _handle(connection: socket.socket, document: bytes) -> None:
    """Converts one document and answers, always in this order."""
    process = conversion.run(document, connection)
    statuses = ending.end_all_others()
    pdf = None
    if process is not None and statuses.get(process) == 0:
        pdf = result.read(conversion.RESULT)
    leftovers.empty()
    if messages.has_spoken(connection):
        messages.expect_stop(connection)
        pdf = None
    messages.send_answer(connection, pdf)


def _connect() -> socket.socket:
    """Tries until the app listens.

    Returns:
        The connection.
    """
    while True:
        connection = socket.socket(socket.AF_UNIX)
        try:
            connection.connect(SOCKET)
        except OSError:
            connection.close()
            time.sleep(RETRY_SECONDS)
        else:
            return connection


def _serve(connection: socket.socket) -> None:
    while True:
        messages.send_ready(connection)
        _handle(connection, messages.read_document(connection))


def main() -> None:
    """Serves one connection after another, each from a clean start."""
    logging.basicConfig(format="%(message)s")
    stop_signal.handle()
    while True:
        _clean()
        with _connect() as connection:
            try:
                _serve(connection)
            except OSError, messages.BrokenError:
                _log.warning("The connection ended. Connecting again.")
        time.sleep(RETRY_SECONDS)


if __name__ == "__main__":
    main()
