"""Checks the framing and decodes the limited RGB PNGs from Writer."""

import struct
import zlib

from container_checks import failures


def _payload(data: bytes, width: int, height: int) -> bytes:
    """Returns compressed pixels only from a single opaque RGB frame."""
    max_bytes = 128 * 1024
    failures.require(len(data) <= max_bytes, "PNG exceeds 128 KiB")
    failures.require(data[:8] == b"\x89PNG\r\n\x1a\n", "PNG signature")
    stream = data[8:]
    chunks = []
    compressed = bytearray()
    # Eight-bit truecolor, standard compression and filtering, no interlace.
    expected_header = struct.pack(">II5B", width, height, 8, 2, 0, 0, 0)
    while stream:
        size = int.from_bytes(stream[:4], "big")
        body_end = 8 + size
        chunk_end = body_end + 4
        failures.require(len(stream) >= chunk_end, "truncated PNG chunk")
        kind, body = stream[4:8], stream[8:body_end]
        checksum = int.from_bytes(stream[body_end:chunk_end], "big")
        failures.require(zlib.crc32(kind + body) == checksum, "PNG checksum")
        chunks.append(kind)
        if kind == b"IHDR":
            failures.require(body == expected_header, "unexpected PNG header")
        elif kind == b"pHYs":
            failures.require(len(body) == 9 and body[-1] in (0, 1), "pHYs")
        elif kind == b"IEND":
            failures.require(not body, "nonempty IEND")
        elif kind == b"IDAT":
            compressed.extend(body)
        stream = stream[chunk_end:]
    failures.require(
        chunks[:2] == [b"IHDR", b"pHYs"]
        and chunks[-1] == b"IEND"
        and set(chunks[2:-1]) == {b"IDAT"},
        "unexpected PNG chunks",
    )
    return bytes(compressed)


def _paeth(left: int, up: int, corner: int) -> int:
    """Returns the closest neighbor, breaking ties in PNG filter order."""
    guess = left + up - corner
    return min((left, up, corner), key=lambda n: abs(guess - n))


def pixels(data: bytes, width: int, height: int) -> bytes:
    """Returns the Writer image as packed RGB in row order.

    Args:
        data: Complete PNG file.
        width: Expected pixel width.
        height: Expected pixel height.

    Raises:
        failures.CheckError: A limit, framing check or filter check failed.
        zlib.error: The compressed image data is invalid.
    """
    max_side = 512
    failures.require(
        0 < width <= max_side and 0 < height <= max_side,
        "invalid PNG dimensions",
    )
    row_bytes = 3 * width
    expected = height * (1 + row_bytes)
    decoder = zlib.decompressobj()
    raw = decoder.decompress(_payload(data, width, height), expected + 1)
    failures.require(
        len(raw) == expected and decoder.eof and not decoder.unused_data,
        "wrong PNG data length",
    )
    return _unfilter(raw, row_bytes)


def _unfilter(raw: bytes, row_bytes: int) -> bytes:
    """Returns RGB bytes after undoing each scanline's PNG filter."""
    scanline = 1 + row_bytes
    output = bytearray()
    for start in range(0, len(raw), scanline):
        method = raw[start]
        failures.require(method <= 4, "unknown PNG filter")
        row = raw[start + 1 : start + scanline]
        for column, value in enumerate(row):
            left = output[-3] if column >= 3 else 0
            up = output[-row_bytes] if start else 0
            corner = output[-row_bytes - 3] if start and column >= 3 else 0
            paeth = _paeth(left, up, corner)
            predictor = (0, left, up, (left + up) // 2, paeth)[method]
            output.append((value + predictor) % 256)
    return bytes(output)
