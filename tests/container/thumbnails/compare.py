"""Compares two-page blank PDFs and their page-one Writer PNGs."""

import base64
import subprocess
import sys

from container_checks import failures

from thumbnails import paper
from thumbnails import png


def _positions(rgb: bytes, width: int, height: int) -> tuple[int, ...]:
    """Returns red and green marker bounds, rejecting saved and page-two ink."""
    # Require a dominant channel even on antialiased text. The green
    # source is only 128 above black; near-white fringes carry little ink.
    dominance = 60
    minimum_pixels = 20
    red = []
    green = []
    for i, (r, g, b) in enumerate(
        zip(rgb[::3], rgb[1::3], rgb[2::3], strict=True)
    ):
        failures.require(
            b <= max(r, g) + dominance, "blue saved or page-two text"
        )
        if r > max(g, b) + dominance:
            red.append(i)
        elif g > max(r, b) + dominance:
            green.append(i)
        else:
            failures.require(max(r, g, b) > 128, "unexpected dark ink")
    failures.require(
        min(len(red), len(green)) > minimum_pixels, "missing static text"
    )
    failures.require(
        max(red) // width < height // 4 and min(green) // width > height // 3,
        "misplaced static text",
    )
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


def _reference(pdf: bytes, label: str) -> tuple[int, int, bytes]:
    """Returns only page one after checking both pages for leaked text."""
    text = subprocess.check_output(["pdftotext", "-", "-"], input=pdf)
    expected = [b"FIRST", b"STATIC"] if label == "safe" else []
    failures.require(
        [p.split() for p in text.split(b"\f")]
        == [
            expected,
            [b"LAST"],
            [],
        ],
        "wrong pages or nonblank fields",
    )
    raster = subprocess.check_output(
        ["pdftoppm", "-f", "1", "-singlefile", "-scale-to", "512", "-"],
        input=pdf,
    )
    signature, dimensions, depth, rgb = raster.split(b"\n", 3)
    width, height = map(int, dimensions.split())
    failures.require(
        signature == b"P6"
        and depth == b"255"
        and len(rgb) == width * height * 3,
        "invalid PDF raster",
    )
    return width, height, rgb


def _compare(line: str) -> None:
    """Checks paper, privacy and static marks against the actual blank PDF."""
    label, x, y, encoded, picture = line.split()
    width, height = int(x), int(y)
    w, h, rgb = _reference(base64.b64decode(encoded, validate=True), label)
    failures.require(
        max(width, height) == 512
        and abs(w - width) <= 1
        and abs(h - height) <= 1,
        "PNG proportions differ from PDF",
    )
    data = base64.b64decode(picture, validate=True)
    image = png.pixels(data, width, height)
    print(label, width, height, len(data))
    if label in ("white", "paper"):
        failures.require(
            (w, h) == (width, height) == (paper.WIDTH, paper.HEIGHT),
            "expected Letter",
        )
        paper.check(rgb, image, label)
        return
    reference = _positions(rgb, w, h)
    measured = _positions(image, width, height)
    max_text_shift_px = 4
    failures.require(
        all(
            abs(a - b) <= max_text_shift_px
            for a, b in zip(reference, measured, strict=True)
        ),
        f"text moved from {reference} to {measured}",
    )
    failures.require(
        rgb[:3] == rgb[-3:] == image[:3] == image[-3:] == b"\xff" * 3,
        "expected white paper",
    )


if __name__ == "__main__":
    lines = sys.stdin.readlines()
    failures.require(
        [line.split()[0] for line in lines]
        == ["safe"] * 4 + ["white", "paper"],
        "wrong fixture sequence",
    )
    for record in lines:
        _compare(record)
