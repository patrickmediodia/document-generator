"""Plays the app: runs the steps given as JSON, and prints what happened.

It runs in a second container, beside the converter.
"""

import base64
import contextlib
import json
import pathlib
import queue
import socket
import sys
import threading
import time

import pdf_reading

FOLDER = pathlib.Path("/run/converter")
LINE_SECONDS = 40.0
KEPT_CHARACTERS = 20_000


class Doorway:
    """Listens on the socket, and holds one connection at a time."""

    def __init__(self) -> None:
        """Listens on a new socket in the shared folder."""
        path = FOLDER / "converter.sock"
        path.unlink(missing_ok=True)
        self._listener = socket.socket(socket.AF_UNIX)
        self._listener.bind(str(path))
        path.chmod(0o666)
        self._listener.listen()
        self._waiting: queue.Queue[socket.socket] = queue.Queue()
        self._connection: socket.socket | None = None
        self._free = threading.Event()
        self._free.set()
        self.refused = 0
        threading.Thread(target=self._accept, daemon=True).start()

    def _accept(self) -> None:
        while True:
            connection, _ = self._listener.accept()
            if self._free.is_set():
                self._free.clear()
                self._waiting.put(connection)
            else:
                self.refused += 1
                connection.close()

    def take(self, seconds: float) -> None:
        """Waits for the converter to connect."""
        self._connection = self._waiting.get(timeout=seconds)

    def drop(self) -> None:
        """Hangs up, so that the next connection is accepted."""
        if self._connection is not None:
            self._connection.close()
            self._connection = None
        self._free.set()

    def send(self, data: bytes) -> None:
        """Sends to the converter. A closed connection shows when reading."""
        with contextlib.suppress(BrokenPipeError, ConnectionResetError):
            self._current().sendall(data)

    def _current(self) -> socket.socket:
        if self._connection is None:
            raise RuntimeError("No converter is connected.")
        return self._connection

    def read(self, length: int) -> bytes:
        """Reads that many bytes, or fewer if the converter hangs up.

        Returns:
            What arrived.
        """
        data = bytearray()
        self._current().settimeout(LINE_SECONDS)
        with contextlib.suppress(ConnectionResetError):
            while len(data) < length:
                part = self._current().recv(min(length - len(data), 1 << 20))
                if not part:
                    break
                data += part
        return bytes(data)

    def line(self) -> str | None:
        """Reads one line.

        Returns:
            The line without its end, "silent" if none came in time, or
            nothing if the converter hung up.
        """
        line = b""
        try:
            while not line.endswith(b"\n"):
                part = self.read(1)
                if not part:
                    self.drop()
                    return None
                line += part
        except TimeoutError:
            return "silent"
        return line[:-1].decode("ascii", errors="replace")


def _document(step: dict[str, object]) -> bytes:
    if "filler" in step:
        return b"x" * _number(step["filler"])
    if "base64" in step:
        return base64.b64decode(str(step["base64"]))
    return str(step["document"]).encode()


def _number(value: object) -> int:
    if not isinstance(value, int):
        raise TypeError(value)
    return value


def _seconds(step: dict[str, object], otherwise: float) -> float:
    value = step.get("seconds", otherwise)
    if not isinstance(value, int | float):
        raise TypeError(value)
    return value


def _answer(door: Doorway, step: dict[str, object]) -> dict[str, object]:
    """Reads the answer to a document, and the "ready" after it.

    Returns:
        The answer word, the PDF and whether the converter is ready.
    """
    line = door.line()
    if line is None:
        return {"answer": "closed"}
    word, _, length = line.partition(" ")
    result: dict[str, object] = {"answer": word}
    if word in ("done", "picture"):
        pdf = door.read(int(length))
        result["length"] = len(pdf)
        result["text"] = pdf[:KEPT_CHARACTERS].decode("latin-1")
        if word == "done" and step.get("describe"):
            result["described"] = pdf_reading.describe(pdf)
        if step.get("look"):
            result["looked"] = pdf_reading.look(pdf)
    result["ready"] = door.line() == "ready"
    return result


def _start(door: Doorway, step: dict[str, object]) -> None:
    document = _document(step)
    header = b"picture %d 396 512\n" if step.get("picture") else b"convert %d\n"
    door.send(header % len(document) + document)


def _convert(door: Doorway, step: dict[str, object]) -> dict[str, object]:
    started = time.monotonic()
    _start(door, step)
    result = _answer(door, step)
    result["seconds"] = time.monotonic() - started
    return result


def _accept(door: Doorway, step: dict[str, object]) -> dict[str, object]:
    started = time.monotonic()
    try:
        door.take(_seconds(step, 30))
    except queue.Empty:
        return {"line": "nobody came"}
    return {"line": door.line(), "seconds": time.monotonic() - started}


def _line(door: Doorway, step: dict[str, object]) -> dict[str, object]:
    del step  # Reading a line takes no settings.
    started = time.monotonic()
    line = door.line()
    return {"line": line, "seconds": time.monotonic() - started}


def _nothing_back(door: Doorway, step: dict[str, object]) -> None:
    """Runs a step that only does something.

    Raises:
        ValueError: The step has no known operation.
    """
    match step["op"]:
        case "start":
            _start(door, step)
        case "send":
            door.send(str(step["text"]).encode())
        case "sleep":
            time.sleep(_seconds(step, 1))
        case "drop":
            door.drop()
        case "announce":
            (FOLDER / "announced").touch()
        case operation:
            raise ValueError(operation)


def _run(door: Doorway, step: dict[str, object]) -> dict[str, object]:
    """Runs one step.

    Returns:
        What the step saw.
    """
    match step["op"]:
        case "accept":
            return _accept(door, step)
        case "convert":
            return _convert(door, step)
        case "answer":
            return _answer(door, step)
        case "line":
            return _line(door, step)
    _nothing_back(door, step)
    return {}


def main() -> None:
    """Runs the steps read from standard input."""
    steps = json.load(sys.stdin)
    door = Doorway()
    results = [_run(door, step) for step in steps]
    report = {
        "results": results,
        "refused": door.refused,
        "folder_owner": FOLDER.stat().st_uid,
    }
    sys.stdout.write(json.dumps(report))


if __name__ == "__main__":
    main()
