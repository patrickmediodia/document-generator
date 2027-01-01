"""Plays a converter for the browser tests, as a process of its own.

Its arguments are the folder shared with the app, and what it does with a
PDF request: "convert" and "pictures" answer with the PDF from stdin, "fail"
refuses it, and "hold" answers only once the app says "stop". Only "pictures"
makes pictures, which are blank, and the others refuse them. It reports
connections, PDF requests and stops on standard output. It keeps a PDF back
while the shared folder holds a file named "hold".
"""

import pathlib
import select
import socket
import sys
import time
import zlib

import png_frames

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
            readable, _, _ = select.select([connection], [], [], _HELD_SECONDS)
            # A background PDF could satisfy the download test's "received"
            # signal too early. Pictures have no such signal.
            if not readable or connection.recv(1, socket.MSG_PEEK) == b"p":
                return connection
        except OSError:
            pass
        connection.close()
        time.sleep(_HELD_SECONDS)
    raise TimeoutError("The app held no connection.")


def _answers(mode: str) -> dict[bytes, bytes]:
    """Says what to send for each word that the app sends.

    Returns:
        The answers, by the app's word.
    """
    pdf = sys.stdin.buffer.read()
    converted = b"done %d\n" % len(pdf) + pdf + b"ready\n"
    failed = b"failed\nready\n"
    answers = {
        "convert": {b"convert": converted},
        "pictures": {b"convert": converted},
        "fail": {b"convert": failed},
        "hold": {b"stop": failed},
    }[mode]
    answers[b"picture"] = failed
    return answers


def _picture(width: int, height: int) -> bytes:
    """Returns the reply with a blank picture of the size that was asked."""
    # Each row is its filter byte and then three bytes for each pixel.
    rows = bytes(height * (width * 3 + 1))
    image = (
        png_frames.header(width, height)
        + png_frames.SCALE
        + png_frames.chunk(b"IDAT", zlib.compress(rows))
        + png_frames.END
    )
    return b"picture %d\n" % len(image) + image + b"ready\n"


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
            word, *arguments = line.split()
            if word in (b"convert", b"picture"):
                requests.read(int(arguments[0]))
            if word == b"picture" and mode == "pictures":
                connection.sendall(_picture(*map(int, arguments[1:])))
                continue
            if word == b"convert":
                _say("received")
                while pathlib.Path(folder, "hold").exists():
                    time.sleep(0.05)
            elif word == b"stop":
                _say("stopped")
            connection.sendall(answers.get(word, b""))


if __name__ == "__main__":
    main()
