"""Checks the single opaque Writer frame allowed through the gallery."""

import asyncio
import socket
import struct
import zlib

import pytest

from app import png
from app.processing.pdf import wire


def _chunk(kind: bytes, body: bytes = b"") -> bytes:
    prefix = struct.pack(">I", len(body))
    return prefix + kind + body + struct.pack(">I", zlib.crc32(kind + body))


def _header(width: int, height: int, color: int = 2) -> bytes:
    return b"\x89PNG\r\n\x1a\n" + _chunk(
        b"IHDR", struct.pack(">II5B", width, height, 8, color, 0, 0, 0)
    )


_START = _header(396, 512)
_SCALE = _chunk(b"pHYs", struct.pack(">IIB", 1700, 1700, 1))
_PIXELS = _chunk(b"IDAT", zlib.compress(bytes(512 * (396 * 3 + 1))))
_END = _chunk(b"IEND")
_IMAGE = _START + _SCALE + _PIXELS + _END


def test_limits() -> None:
    """Checks exact bounds independently of the requested dimensions."""
    assert png.valid(_IMAGE, (396, 512))
    assert not png.valid(_IMAGE, (512, 396))
    header = _START + _SCALE
    padding = 128 * 1024 - len(header + _chunk(b"IDAT") + _END)
    assert png.valid(header + _chunk(b"IDAT", bytes(padding)) + _END)
    assert not png.valid(header + _chunk(b"IDAT", bytes(padding + 1)) + _END)


@pytest.mark.parametrize(
    "data",
    [
        _IMAGE[1:],
        _IMAGE[:-1],
        _IMAGE + b"0",
        _IMAGE[:-1] + b"0",
        _header(0, 512) + _SCALE + _PIXELS + _END,
        _header(513, 512) + _SCALE + _PIXELS + _END,
        _header(512, 513) + _SCALE + _PIXELS + _END,
        _header(396, 512, 6) + _SCALE + _PIXELS + _END,
        _START + _SCALE + _END,
        _START + _SCALE + _chunk(b"IDAT") + _END,
        _START + _SCALE + _chunk(b"acTL") + _PIXELS + _END,
        _START + _SCALE + _PIXELS + _chunk(b"tEXt") + _END,
        _START + _SCALE + _PIXELS + _SCALE + _END,
        _START + _SCALE + _PIXELS + _chunk(b"IEND", b"!"),
    ],
    ids=(
        "signature",
        "truncated",
        "trailing",
        "checksum",
        "zero",
        "wide",
        "tall",
        "alpha",
        "no-data",
        "empty",
        "animation",
        "comment",
        "order",
        "end",
    ),
)
def test_bad_frames(data: bytes) -> None:
    """Rejects malformed, animated and unexpected Writer outputs."""
    assert not png.valid(data)


def test_wire_picture() -> None:
    """The converter must answer with the size and format the app requested."""

    async def read(size: tuple[int, int]) -> bytes | None:
        server, client = socket.socketpair()
        with server, client:
            client.setblocking(False)
            server.sendall(b"picture %d\n" % len(_IMAGE) + _IMAGE)
            return await wire.read_answer(client, size)

    assert asyncio.run(read((396, 512))) == _IMAGE
    with pytest.raises(wire.BrokenError):
        asyncio.run(read((512, 396)))
