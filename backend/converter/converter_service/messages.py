"""Reads and writes the lines and lengths between a converter and the app."""

import select
import socket
import time
from typing import NamedTuple

LINE_BYTES = 32
MAX_DOCUMENT_BYTES = 20 * 1024 * 1024
ARRIVAL_SECONDS = 5
_MAX_SIDE = 512


class BrokenError(Exception):
    """The connection cannot be used any further."""


def _receive(connection: socket.socket, length: int) -> bytes:
    part = connection.recv(length)
    if not part:
        raise BrokenError
    return part


def _read_line(connection: socket.socket) -> bytes:
    """Reads one line, without taking anything that follows it.

    Returns:
        The line without its line feed.

    Raises:
        BrokenError: The line is too long, or the connection was lost.
    """
    line = bytearray()
    while len(line) < LINE_BYTES:
        line += _receive(connection, 1)
        if line.endswith(b"\n"):
            return bytes(line[:-1])
    raise BrokenError


class Request(NamedTuple):
    """A Word document with optional first-page PNG dimensions."""

    document: bytes
    size: tuple[int, int] | None


def _number(digits: bytes, limit: int) -> int:
    """Returns a bounded positive integer.

    Raises:
        BrokenError: The value cannot be used.
    """
    if not digits.isdigit() or not 0 < int(digits) <= limit:
        raise BrokenError
    return int(digits)


def _read_exactly(connection: socket.socket, length: int) -> bytes:
    """Reads a document, which must all arrive in time.

    Returns:
        The document.

    Raises:
        BrokenError: It took too long, or the connection was lost.
    """
    deadline = time.monotonic() + ARRIVAL_SECONDS
    data = bytearray()
    while len(data) < length:
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise BrokenError
        connection.settimeout(remaining)
        data += _receive(connection, length - len(data))
    return bytes(data)


def read_document(connection: socket.socket) -> Request:
    """Waits for the next document. A "stop" without a conversion is ignored.

    Returns:
        The document and requested format.

    Raises:
        BrokenError: The request is invalid.
    """
    connection.settimeout(None)
    line = _read_line(connection)
    while line == b"stop":
        line = _read_line(connection)
    match line.split(b" "):
        case [b"convert", digits]:
            size = None
        case [b"picture", digits, width, height]:
            size = (_number(width, _MAX_SIDE), _number(height, _MAX_SIDE))
            if min(size) < 2 or max(size) != _MAX_SIDE:
                raise BrokenError
        case _:
            raise BrokenError
    length = _number(digits, MAX_DOCUMENT_BYTES)
    return Request(_read_exactly(connection, length), size)


def has_spoken(connection: socket.socket) -> bool:
    """Looks for something from the app, without waiting.

    Returns:
        True if a line or the loss of the connection is waiting to be read.
    """
    return bool(select.select([connection], [], [], 0)[0])


def expect_stop(connection: socket.socket) -> None:
    """Reads what interrupted a conversion, which only "stop" may do.

    Raises:
        BrokenError: It is something else, or the connection was lost.
    """
    connection.settimeout(ARRIVAL_SECONDS)
    if _read_line(connection) != b"stop":
        raise BrokenError


def send_ready(connection: socket.socket) -> None:
    """Says that the next document can come."""
    connection.settimeout(None)
    connection.sendall(b"ready\n")


def send_answer(
    connection: socket.socket, data: bytes | None, *, picture: bool
) -> None:
    """Answers with the requested output or reports failure."""
    connection.settimeout(None)
    if data is None:
        connection.sendall(b"failed\n")
    else:
        header = b"picture %d\n" if picture else b"done %d\n"
        connection.sendall(header % len(data))
        connection.sendall(data)
