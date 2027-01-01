"""Writes and reads the lines and lengths between the app and a converter.

Everything that a converter sends is untrusted. No line, length or result is
accepted beyond the limits here.
"""

import asyncio
import io
import socket

from app import png

# A converter's line, with its line feed.
LINE_BYTES = 32
MAX_DOCUMENT_BYTES = 20 * 1024 * 1024
MAX_PDF_BYTES = 25 * 1024 * 1024
_PDF_START = b"%PDF-"
_PIECE_BYTES = 1024 * 1024


class BrokenError(Exception):
    """The connection cannot be used any further."""


class WrongReplyError(BrokenError):
    """A reply did not match the command or the output limits."""


async def _receive(connection: socket.socket, length: int) -> bytes:
    """Reads what has come, at most that much.

    Returns:
        At least one byte.

    Raises:
        BrokenError: The connection ended.
    """
    part = await asyncio.get_running_loop().sock_recv(connection, length)
    if not part:
        raise BrokenError
    return part


async def _read_exactly(connection: socket.socket, length: int) -> bytes:
    """Reads that many bytes, and no more.

    They are collected where they stay, so that a large result is held once.

    Returns:
        The bytes.

    Raises:
        BrokenError: The connection ended first.
    """
    data = io.BytesIO()
    while data.tell() < length:
        wanted = min(length - data.tell(), _PIECE_BYTES)
        data.write(await _receive(connection, wanted))
    return data.getvalue()


async def _read_line(connection: socket.socket) -> bytes:
    """Reads one line, without taking anything that follows it.

    Returns:
        The line without its line feed.

    Raises:
        BrokenError: The connection ended.
        WrongReplyError: The line is too long.
    """
    line = bytearray()
    while len(line) < LINE_BYTES:
        line += await _receive(connection, 1)
        if line.endswith(b"\n"):
            return bytes(line[:-1])
    raise WrongReplyError


async def read_ready(connection: socket.socket) -> None:
    """Reads that the converter can take a document.

    Raises:
        BrokenError: The connection ended.
        WrongReplyError: The converter did not say "ready".
    """
    if await _read_line(connection) != b"ready":
        raise WrongReplyError


async def read_answer(
    connection: socket.socket, size: tuple[int, int] | None = None
) -> bytes | None:
    """Reads what became of a document.

    Returns:
        The PDF or PNG, or nothing if the converter could not make one.

    Raises:
        BrokenError: The connection ended.
        WrongReplyError: The reply or output was not as requested.
    """
    line = await _read_line(connection)
    if line == b"failed":
        return None
    word, _, digits = line.partition(b" ")
    if not digits.isdigit():
        raise WrongReplyError
    length = int(digits)
    if size is not None:
        if word != b"picture" or not 0 < length <= png.MAX_BYTES:
            raise WrongReplyError
        picture = await _read_exactly(connection, length)
        if not png.valid(picture, size):
            raise WrongReplyError
        return picture
    if word != b"done" or not len(_PDF_START) <= length <= MAX_PDF_BYTES:
        raise WrongReplyError
    pdf = await _read_exactly(connection, length)
    if not pdf.startswith(_PDF_START):
        raise WrongReplyError
    return pdf


async def send_document(
    connection: socket.socket,
    document: bytes,
    size: tuple[int, int] | None = None,
) -> None:
    """Sends the Word bytes for a PDF or a sized first-page PNG."""
    loop = asyncio.get_running_loop()
    line = b"convert %d\n" % len(document)
    if size is not None:
        line = b"picture %d %d %d\n" % (len(document), *size)
    await loop.sock_sendall(connection, line)
    await loop.sock_sendall(connection, document)


async def send_stop(connection: socket.socket) -> None:
    """Asks the converter to give up the document that it has."""
    await asyncio.get_running_loop().sock_sendall(connection, b"stop\n")
