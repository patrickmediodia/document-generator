"""Plays a converter for the browser tests, as a process of its own.

Its arguments are the folder shared with the app, and what it does with a
document: "convert" answers with a PDF, "fail" says that there is none, and
"hold" answers only once the app says "stop". It writes a line to standard
output when the app holds its connection, has sent a document or has stopped.
"""

import pathlib
import select
import socket
import sys
import time

import converter_stand_in

# The app closes a second connection at once, and keeps a folder taken for a
# moment after the last one. One that stays open this long is held.
_HELD_SECONDS = 0.6
# No app that is starting or running takes longer, so a run that is cut short
# leaves no process behind that keeps trying.
_CONNECT_SECONDS = 30.0


def _say(line: str) -> None:
    sys.stdout.write(f"{line}\n")
    sys.stdout.flush()


def _connect(path: pathlib.Path) -> socket.socket:
    """Tries until the app holds the connection.

    Returns:
        The connection, on which "ready" has been said.

    Raises:
        TimeoutError: The app held none in time.
    """
    deadline = time.monotonic() + _CONNECT_SECONDS
    while time.monotonic() < deadline:
        connection = socket.socket(socket.AF_UNIX)
        try:
            connection.connect(str(path))
            connection.sendall(b"ready\n")
        except OSError:
            connection.close()
        else:
            if not select.select([connection], [], [], _HELD_SECONDS)[0]:
                return connection
            connection.close()
        time.sleep(_HELD_SECONDS)
    raise TimeoutError("The app held no connection.")


def _answers(mode: str) -> dict[bytes, bytes]:
    """Says what to send for each word that the app sends.

    Returns:
        The answers, by the app's word.
    """
    pdf = converter_stand_in.PDF
    converted = b"done %d\n" % len(pdf) + pdf + b"ready\n"
    failed = b"failed\nready\n"
    return {
        "convert": {b"convert": converted},
        "fail": {b"convert": failed},
        "hold": {b"stop": failed},
    }[mode]


def main() -> None:
    """Serves the app until it hangs up or this process is ended."""
    folder, mode = sys.argv[1:]
    answers = _answers(mode)
    with (
        _connect(pathlib.Path(folder, "converter.sock")) as connection,
        connection.makefile("rb") as requests,
    ):
        _say("connected")
        for line in requests:
            word, _, length = line.strip().partition(b" ")
            if word == b"convert":
                requests.read(int(length))
                _say("received")
            else:
                _say("stopped")
            connection.sendall(answers.get(word, b""))


if __name__ == "__main__":
    main()
