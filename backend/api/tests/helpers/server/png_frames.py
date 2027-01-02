"""Builds synthetic Writer PNG frames for socket and format tests."""

import struct
import zlib


def chunk(kind: bytes, body: bytes = b"") -> bytes:
    """Returns a checksummed PNG chunk."""
    prefix = struct.pack(">I", len(body))
    return prefix + kind + body + struct.pack(">I", zlib.crc32(kind + body))


def header(width: int, height: int, color: int = 2) -> bytes:
    """Returns the PNG signature and image header."""
    return b"\x89PNG\r\n\x1a\n" + chunk(
        b"IHDR", struct.pack(">II5B", width, height, 8, color, 0, 0, 0)
    )


START = header(396, 512)
SCALE = chunk(b"pHYs", struct.pack(">IIB", 1700, 1700, 1))


def pixels(width: int, height: int) -> bytes:
    """Returns the data of a blank picture of this size."""
    filter_byte, rgb = 1, 3
    rows = bytes(height * (filter_byte + width * rgb))
    return chunk(b"IDAT", zlib.compress(rows))


PIXELS = pixels(396, 512)
END = chunk(b"IEND")
IMAGE = START + SCALE + PIXELS + END
