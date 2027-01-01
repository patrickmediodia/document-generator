"""Checks the bounded RGB PNG framing emitted by Writer without decoding."""

from collections.abc import Iterator
import struct
import zlib

MAX_BYTES = 128 * 1024
MAX_SIDE = 512
_SIGNATURE = b"\x89PNG\r\n\x1a\n"
_RGB = bytes((8, 2, 0, 0, 0))


def _chunks(data: bytes) -> Iterator[tuple[bytes, bytes]]:
    """Yields complete, checksummed chunks, stopping at any framing error."""
    start = len(_SIGNATURE)
    while start + 12 <= len(data):
        length, kind = struct.unpack_from(">I4s", data, start)
        end = start + 8 + length
        if end + 4 > len(data):
            return
        checksum = struct.unpack_from(">I", data, end)[0]
        if checksum != zlib.crc32(data[start + 4 : end]):
            return
        if kind == b"IEND" and end + 4 != len(data):
            return
        yield kind, data[start + 8 : end]
        start = end + 4


def _header(body: bytes, size: tuple[int, int] | None) -> bool:
    """Returns whether this is the requested opaque RGB frame."""
    if body[8:] != _RGB:
        return False
    width, height = struct.unpack_from(">II", body)
    return (
        0 < width <= MAX_SIDE
        and 0 < height <= MAX_SIDE
        and (size is None or (width, height) == size)
    )


def valid(data: bytes, size: tuple[int, int] | None = None) -> bool:
    """Returns whether one opaque frame fits the limits and requested size."""
    if len(data) > MAX_BYTES or not data.startswith(_SIGNATURE):
        return False
    chunks = _chunks(data)
    kind, header = next(chunks, (b"", b""))
    if kind != b"IHDR" or not _header(header, size):
        return False
    kind, density = next(chunks, (b"", b""))
    if kind != b"pHYs" or len(density) != 9 or density[-1] > 1:
        return False
    pixels = 0
    for kind, body in chunks:
        if kind == b"IEND":
            return pixels > 0 and not body
        if kind != b"IDAT":
            return False
        pixels += len(body)
    return False
