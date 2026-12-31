"""Compares synthetic page markers and dimensions in the sealed Poppler test image."""

import base64
import struct
import subprocess
import sys
import zlib


def pixels(data: bytes, width: int, height: int) -> bytes:
    """Returns the RGB raster of Writer's opaque test PNG."""
    assert data[:8] == b"\x89PNG\r\n\x1a\n"
    stream = data[8:]
    chunks = []
    compressed = bytearray()
    while stream:
        size = int.from_bytes(stream[:4], "big")
        kind, body = stream[4:8], stream[8 : 8 + size]
        assert zlib.crc32(kind + body) == int.from_bytes(
            stream[8 + size : 12 + size], "big"
        )
        chunks.append(kind)
        if kind == b"IHDR":
            assert body == struct.pack(">II5B", width, height, 8, 2, 0, 0, 0)
        if kind == b"IDAT":
            compressed.extend(body)
        stream = stream[size + 12 :]
    assert chunks[:2] == [b"IHDR", b"pHYs"] and chunks[-1] == b"IEND"
    assert set(chunks[2:-1]) == {b"IDAT"}
    stride = 3 * width
    expected = height * (1 + stride)
    decoder = zlib.decompressobj()
    raw = decoder.decompress(compressed, expected + 1)
    assert len(raw) == expected and decoder.eof and not decoder.unused_data
    output = bytearray()
    for index in range(0, expected, stride + 1):
        method = raw[index]
        assert method <= 4
        for column, value in enumerate(raw[index + 1 : index + stride + 1]):
            left = output[-3] if column >= 3 else 0
            up = output[-stride] if index else 0
            corner = output[-stride - 3] if index and column >= 3 else 0
            guess = left + up - corner
            paeth = min((left, up, corner), key=lambda n: abs(guess - n))
            predictor = (0, left, up, (left + up) // 2, paeth)[method]
            output.append((value + predictor) % 256)
    return bytes(output)


def markers(rgb: bytes) -> tuple[int, int]:
    """Returns counts of red and blue marker pixels on white paper."""
    assert rgb[:3] == rgb[-3:] == b"\xff\xff\xff"
    red = blue = 0
    for r, g, b in zip(rgb[::3], rgb[1::3], rgb[2::3], strict=True):
        red += r > max(g, b) + 60
        blue += b > max(g, r) + 60
    return red, blue


def compare(line: str) -> None:
    """Checks page count, aspect ratio, marker color and position."""
    x, y, encoded, *pictures = line.split()
    width, height = int(x), int(y)
    assert max(width, height) == 512
    pdf = base64.b64decode(encoded, validate=True)
    info = subprocess.check_output(["pdfinfo", "-"], input=pdf)
    assert b"Pages: 2" in b" ".join(info.split())
    for page in ("1", "2"):
        raster = subprocess.check_output(
            ["pdftoppm", "-f", page, "-singlefile", "-scale-to", "512", "-"],
            input=pdf,
        )
        signature, dimensions, depth, rgb = raster.split(b"\n", 3)
        assert signature == b"P6" and depth == b"255"
        w, h = map(int, dimensions.split())
        assert abs(w - width) <= 1 and abs(h - height) <= 1
        red, blue = markers(rgb)
        print("pdf", page, w, h, red, blue)
        if page == "2":
            assert blue > 20 and red == 0
            continue
        assert red > 20 and blue == 0
        if pictures:
            image = pixels(
                base64.b64decode(pictures[0], validate=True), width, height
            )
            red, blue = markers(image)
            print("png", width, height, red, blue)
            assert (
                red > 20
                and blue == 0
                and markers(image[: width * (height // 3) * 3])[0] == red
            )


def positions(rgb: bytes, width: int, height: int) -> tuple[int, ...]:
    """Returns first-page marker bounds, rejecting switched or extra colors."""
    red = []
    green = []
    for i, (r, g, b) in enumerate(
        zip(rgb[::3], rgb[1::3], rgb[2::3], strict=True)
    ):
        assert b <= max(r, g) + 60
        if r > max(g, b) + 60:
            red.append(i)
        if g > max(r, b) + 60:
            green.append(i)
    assert len(red) > 20 and len(green) > 20
    assert max(red) // width < height // 4 and min(green) // width > height // 3
    return tuple(
        value
        for group in (red, green)
        for value in (
            min(i % width for i in group),
            max(i % width for i in group),
            min(group) // width,
            max(group) // width,
        )
    )


def blank(line: str) -> None:
    """Checks paper, privacy and static marks against actual blank PDF output."""
    label, x, y, encoded, picture = line.split()
    width, height = int(x), int(y)
    assert min(width, height) > 0 and max(width, height) == 512
    pdf = base64.b64decode(encoded, validate=True)
    text = subprocess.check_output(["pdftotext", "-", "-"], input=pdf)
    assert [p.split() for p in text.split(b"\f")] == [
        [b"FIRST", b"STATIC"],
        [b"LAST"],
        [],
    ]
    raster = subprocess.check_output(
        ["pdftoppm", "-f", "1", "-singlefile", "-scale-to", "512", "-"],
        input=pdf,
    )
    signature, dimensions, depth, rgb = raster.split(b"\n", 3)
    assert signature == b"P6" and depth == b"255"
    w, h = map(int, dimensions.split())
    assert abs(w - width) <= 1 and abs(h - height) <= 1
    png = base64.b64decode(picture, validate=True)
    assert len(png) <= 131072
    image = pixels(png, width, height)
    reference = positions(rgb, w, h)
    measured = positions(image, width, height)
    print(label, width, height, len(png), reference, measured)
    assert all(
        abs(a - b) <= 4 for a, b in zip(reference, measured, strict=True)
    )
    white = b"\xff" * 3
    if label == "paper":
        yellow = b"\xff\xf2\xcc"
        assert rgb[:3] == rgb[-6:-3] == image[:3] == yellow
        assert rgb.count(white) == 0
        assert image[-3 * width :] == white * width
        assert all(
            image[i - 3 : i] == white
            for i in range(3 * width, len(image) + 1, 3 * width)
        )
        assert image.count(white) == width + height - 1
        print(
            "Fallback required: white right and bottom edge", width + height - 1
        )
        return
    assert (
        label == "safe"
        and rgb[:3] == rgb[-3:] == image[:3] == image[-3:] == white
    )


if __name__ == "__main__":
    lines = sys.stdin.readlines()
    if sys.argv[1:] == ["blank"]:
        assert [line.split()[0] for line in lines] == ["safe"] * 4 + ["paper"]
        for record in lines:
            blank(record)
        sys.exit(0)
    assert len(lines) == 3
    for record in lines:
        compare(record)
