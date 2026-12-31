"""Checks the framing and decodes the limited RGB PNGs from Writer."""

import struct
import zlib

from container_checks import failures


def _payload(data: bytes, width: int, height: int) -> bytes:
    """Returns compressed pixels only from a single opaque RGB frame."""
    failures.require(len(data) <= 128 * 1024, "PNG exceeds 128 KiB")
    failures.require(data[:8] == b"\x89PNG\r\n\x1a\n", "PNG signature")
    stream = data[8:]
    chunks = []
    compressed = bytearray()
    while stream:
        size = int.from_bytes(stream[:4], "big")
        failures.require(len(stream) >= 12 + size, "truncated PNG chunk")
        kind, body = stream[4:8], stream[8 : 8 + size]
        checksum = int.from_bytes(stream[8 + size : 12 + size], "big")
        failures.require(zlib.crc32(kind + body) == checksum, "PNG checksum")
        chunks.append(kind)
        if kind == b"IHDR":
            header = struct.pack(">II5B", width, height, 8, 2, 0, 0, 0)
            failures.require(body == header, "unexpected PNG header")
        if kind == b"pHYs":
            failures.require(len(body) == 9 and body[-1] in (0, 1), "pHYs")
        if kind == b"IEND":
            failures.require(not body, "nonempty IEND")
        if kind == b"IDAT":
            compressed.extend(body)
        stream = stream[size + 12 :]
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
    """Returns the unfiltered RGB raster within both pixel limits."""
    failures.require(
        0 < min(width, height) <= max(width, height) <= 512,
        "invalid PNG dimensions",
    )
    stride = 3 * width
    expected = height * (1 + stride)
    decoder = zlib.decompressobj()
    raw = decoder.decompress(_payload(data, width, height), expected + 1)
    failures.require(
        len(raw) == expected and decoder.eof and not decoder.unused_data,
        "wrong PNG data length",
    )
    output = bytearray()
    for index in range(0, expected, stride + 1):
        method = raw[index]
        failures.require(method <= 4, "unknown PNG filter")
        for column, value in enumerate(raw[index + 1 : index + stride + 1]):
            left = output[-3] if column >= 3 else 0
            up = output[-stride] if index else 0
            corner = output[-stride - 3] if index and column >= 3 else 0
            paeth = _paeth(left, up, corner)
            predictor = (0, left, up, (left + up) // 2, paeth)[method]
            output.append((value + predictor) % 256)
    return bytes(output)
