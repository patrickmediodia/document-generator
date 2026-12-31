"""Checks the single opaque Writer frame allowed through the gallery."""

import asyncio
import socket

import png_frames as frames
import pytest

from app import png
from app.processing.pdf import wire

_HEADER = frames.START + frames.SCALE


def test_limits() -> None:
    """Checks exact bounds independently of the requested dimensions."""
    assert png.valid(frames.IMAGE, (396, 512))
    assert not png.valid(frames.IMAGE, (512, 396))
    padding = 128 * 1024 - len(_HEADER + frames.chunk(b"IDAT") + frames.END)
    assert png.valid(
        _HEADER + frames.chunk(b"IDAT", bytes(padding)) + frames.END
    )
    assert not png.valid(
        _HEADER + frames.chunk(b"IDAT", bytes(padding + 1)) + frames.END
    )


_BODY = frames.SCALE + frames.PIXELS + frames.END


@pytest.mark.parametrize(
    "data",
    [
        frames.IMAGE[1:],
        frames.IMAGE[:-1],
        frames.IMAGE + b"0",
        frames.IMAGE[:-1] + b"0",
        frames.header(0, 512) + _BODY,
        frames.header(513, 512) + _BODY,
        frames.header(512, 513) + _BODY,
        frames.header(396, 512, 6) + _BODY,
        _HEADER + frames.END,
        _HEADER + frames.chunk(b"IDAT") + frames.END,
        _HEADER + frames.chunk(b"acTL") + frames.PIXELS + frames.END,
        _HEADER + frames.PIXELS + frames.chunk(b"tEXt") + frames.END,
        _HEADER + frames.PIXELS + frames.SCALE + frames.END,
        _HEADER + frames.PIXELS + frames.chunk(b"IEND", b"!"),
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
            server.sendall(b"picture %d\n" % len(frames.IMAGE) + frames.IMAGE)
            return await wire.read_answer(client, size)

    assert asyncio.run(read((396, 512))) == frames.IMAGE
    with pytest.raises(wire.BrokenError):
        asyncio.run(read((512, 396)))
