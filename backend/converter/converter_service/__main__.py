"""Connects to the app, and handles one document after another."""

# Python runs a package through a module of this name.
# pylint: disable=invalid-name

import logging
import socket
import sys
import time
import traceback

from converter_service import conversion
from converter_service import ending
from converter_service import leftovers
from converter_service import messages
from converter_service import own_settings
from converter_service import privacy
from converter_service import result
from converter_service import stop_signal

SOCKET = "/run/converter/converter.sock"
RETRY_SECONDS = 0.5
_CONNECTION_ENDED = (OSError, messages.BrokenError)
# Sentences are fixed: nothing of a document may reach the logs.
_log = logging.getLogger("converter")


def _empty() -> None:
    """Empties the places, or ends the service so that it restarts clean."""
    try:
        leftovers.empty()
    except leftovers.KeptError:
        _log.error("A place could not be emptied. Stopping.")
        sys.exit(1)


def _end_others(noted: dict[str, object]) -> dict[int, int]:
    """Ends all others, and ends the service too if one of them changed it.

    Nothing is repaired: the restart gives a process with fresh settings.

    Returns:
        The wait status of every process collected.
    """
    statuses = ending.end_all_others()
    try:
        now = own_settings.read()
    except OSError:
        now = {}
    changed = [name for name in noted if now.get(name) != noted[name]]
    if changed:
        # The names are the service's own, so nothing of a document shows.
        _log.error("Changed: %s. Stopping.", ", ".join(changed))
        sys.exit(1)
    return statuses


def _clean(noted: dict[str, object]) -> None:
    _end_others(noted)
    _empty()


def _handle(
    connection: socket.socket,
    request: messages.Request,
    noted: dict[str, object],
) -> None:
    """Converts one document and answers, always in this order."""
    process = conversion.run(request.document, connection, request.size)
    picture = request.size is not None
    statuses = _end_others(noted)
    output = None
    if process is not None and statuses.get(process) == 0:
        path = conversion.PICTURE if picture else conversion.RESULT
        output = result.read(path, picture=picture)
    _empty()
    if messages.has_spoken(connection):
        messages.expect_stop(connection)
        output = None
    messages.send_answer(connection, output, picture=picture)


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


def _serve(connection: socket.socket, noted: dict[str, object]) -> None:
    while True:
        messages.send_ready(connection)
        _handle(connection, messages.read_document(connection), noted)


def _cause(error: BaseException) -> str:
    """Names what went wrong and where, but nothing that a document made.

    Returns:
        The kind of error, its number if it has one, and the function.
    """
    frame = traceback.extract_tb(error.__traceback__)[-1]
    number = getattr(error, "errno", None)
    return f"{type(error).__name__} {number} in {frame.name}"


def _log_only_a_sentence(*_: object) -> None:
    # A traceback could name a file that a document made.
    _log.error("The converter stopped on an unexpected error.")


def main() -> None:
    """Serves one connection after another, each from a clean start."""
    logging.basicConfig(format="%(message)s")
    sys.excepthook = _log_only_a_sentence
    privacy.forbid_reading()
    stop_signal.handle()
    # After the last thread has started, and before any document.
    noted = own_settings.read()
    while True:
        _clean(noted)
        with _connect() as connection:
            try:
                _serve(connection, noted)
            except _CONNECTION_ENDED as error:
                _log.warning("The connection ended. Cause: %s.", _cause(error))
        time.sleep(RETRY_SECONDS)


if __name__ == "__main__":
    main()
