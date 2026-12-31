"""Compares two-page blank PDFs and their page-one Writer PNGs."""

import base64
import subprocess
import sys

from container_checks import failures

from thumbnails import paper
from thumbnails import png

_LONG_SIDE_PX = 512


def _bounds(pixels: list[int], width: int) -> tuple[int, ...]:
    """Returns left, right, top and bottom in pixels for one text marker."""
    columns = [pixel % width for pixel in pixels]
    return (
        min(columns),
        max(columns),
        min(pixels) // width,
        max(pixels) // width,
    )


def _unchecked(ink: list[int], width: int) -> tuple[int, ...]:
    """Returns the bounds of one small outline with no ink in the middle."""
    failures.require(ink, "missing unchecked box")
    left, right, top, bottom = _bounds(ink, width)
    failures.require(
        3 <= right - left <= 9 and 3 <= bottom - top <= 9,
        "unexpected dark ink around box",
    )
    for pixel in ink:
        row, column = divmod(pixel, width)
        failures.require(
            min(column - left, right - column, row - top, bottom - row) < 2,
            "ink inside unchecked box",
        )
    return left, right, top, bottom


def _positions(
    rgb: bytes, width: int, height: int, label: str
) -> tuple[int, ...]:
    """Returns red and green marker bounds, rejecting saved and page-two ink."""
    # The green source is only 128 above black. Ignore near-white fringes.
    dominance = 60
    dark_limit = 128
    minimum_pixels = 20
    ink = []
    first = []
    static = []
    pixels = zip(rgb[::3], rgb[1::3], rgb[2::3], strict=True)
    for index, (red, green, blue) in enumerate(pixels):
        failures.require(
            blue <= max(red, green) + dominance, "blue saved or page-two text"
        )
        if red > max(green, blue) + dominance:
            first.append(index)
        elif green > max(red, blue) + dominance:
            static.append(index)
        elif label == "controls" and red == green == blue and red <= 200:
            ink.append(index)
        else:
            failures.require(
                max(red, green, blue) > dark_limit, "unexpected dark ink"
            )

    failures.require(
        min(len(first), len(static)) > minimum_pixels, "missing static text"
    )
    failures.require(
        max(first) // width < height // 4
        and min(static) // width > height // 3,
        "misplaced static text",
    )
    box = _unchecked(ink, width) if label == "controls" else ()
    return _bounds(first, width) + _bounds(static, width) + box


def _reference(pdf: bytes, label: str) -> tuple[int, int, bytes]:
    """Returns page-one width, height and RGB after checking both pages."""
    text = subprocess.check_output(["pdftotext", "-", "-"], input=pdf)
    first_page = [b"FIRST", b"STATIC"] if label == "safe" else []
    if label == "controls":
        first_page = [b"FIRST", "☐".encode(), b"STATIC"]
    pages = [page.split() for page in text.split(b"\f")]
    failures.require(
        pages == [first_page, [b"LAST"], []], "wrong pages or nonblank fields"
    )

    raster = subprocess.check_output(
        [
            "pdftoppm",
            "-f",
            "1",
            "-singlefile",
            "-scale-to",
            str(_LONG_SIDE_PX),
            "-",
        ],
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
    label, columns, rows, encoded_pdf, encoded_png = line.split()
    width, height = int(columns), int(rows)
    pdf = base64.b64decode(encoded_pdf, validate=True)
    pdf_width, pdf_height, reference = _reference(pdf, label)
    failures.require(
        max(width, height) == _LONG_SIDE_PX
        and abs(pdf_width - width) <= 1
        and abs(pdf_height - height) <= 1,
        "PNG proportions differ from PDF",
    )

    data = base64.b64decode(encoded_png, validate=True)
    image = png.pixels(data, width, height)
    print(label, width, height, len(data))
    if label in ("white", "paper"):
        failures.require(
            (pdf_width, pdf_height)
            == (width, height)
            == (paper.WIDTH, paper.HEIGHT),
            "expected Letter",
        )
        paper.check(reference, image, label)
        return

    expected = _positions(reference, pdf_width, pdf_height, label)
    actual = _positions(image, width, height, label)
    max_text_shift_px = 4
    for before, after in zip(expected, actual, strict=True):
        failures.require(
            abs(before - after) <= max_text_shift_px,
            f"text moved from {expected} to {actual}",
        )
    for raster in (reference, image):
        failures.require(
            raster[:3] == raster[-3:] == b"\xff" * 3,
            "expected white paper",
        )


def main() -> None:
    """Checks all six exports in the order produced by the blank fixtures."""
    lines = sys.stdin.readlines()
    labels = [line.split()[0] for line in lines]
    failures.require(
        labels == ["controls", "safe", "safe", "safe", "white", "paper"],
        "wrong fixture sequence",
    )
    for record in lines:
        _compare(record)


if __name__ == "__main__":
    main()
