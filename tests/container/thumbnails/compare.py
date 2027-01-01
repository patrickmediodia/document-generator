"""Compares the Writer PDFs of gallery copies with their page-one PNGs."""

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


# The shade of a box, DCE9F8, which renderers round a little.
_BOX = (220, 233, 248)


def _colour(red: int, green: int, blue: int) -> str:
    """Names the ink of one pixel.

    Returns:
        The name, or an empty string for paper.
    """
    pixel = zip((red, green, blue), _BOX, strict=True)
    if all(abs(value - box) <= 2 for value, box in pixel):
        return "box"
    # The green source is only 128 above black. Ignore near-white fringes.
    dominance = 60
    dark_limit = 128
    if min(red, blue) > green + dominance:
        return "magenta"
    for name, value, others in (
        ("red", red, max(green, blue)),
        ("green", green, max(red, blue)),
        ("blue", blue, max(red, green)),
    ):
        if value > others + dominance:
            return name
    if min(red, green) > blue + dominance:
        return "gold"
    # Black is gray. The text of a box is not, and its edges vary.
    gray = max(red, green, blue) - min(red, green, blue) <= dominance // 2
    return "dark" if gray and max(red, green, blue) <= dark_limit else ""


def _positions(
    rgb: bytes, width: int, height: int, label: str
) -> dict[str, tuple[int, ...]]:
    """Checks the inks of a first page.

    Returns:
        The bounds of each.
    """
    ink: dict[str, list[int]] = {}
    pixels = zip(rgb[::3], rgb[1::3], rgb[2::3], strict=True)
    for index, pixel in enumerate(pixels):
        if name := _colour(*pixel):
            ink.setdefault(name, []).append(index)
    failures.require("magenta" not in ink, "page-two, comment or hidden text")
    minimum_pixels = 20
    if label not in ("white", "paper"):
        failures.require(len(ink.get("box", ())) > minimum_pixels, "no box")
    if label != "offer":
        # Writer colors a tracked deletion gold for its first author.
        inks = ["red", "green", "blue"]
        if label == "review":
            inks.append("gold")
        failures.require(
            all(len(ink.get(name, ())) > minimum_pixels for name in inks),
            "missing static text or uploaded value",
        )
        failures.require(
            max(ink["red"]) // width < height // 4
            and min(ink["green"]) // width > height // 3,
            "misplaced static text",
        )
        # Grey fringes of coloured text come and go between renderers.
        if label not in ("fields", "page"):
            ink.pop("dark", None)
    return {name: _bounds(found, width) for name, found in ink.items()}


_PLAIN = ["FIRST", "placeholder", "PRIVATE"]
_SAFE = [[*_PLAIN, "STATIC"], ["LAST"]]
_OFFER = (
    "Offer of employment Dear name , We offer you the post of Engineer "
    "starting 2 April 2034 Contract Permanent \u2612 Relocation ending End"
)
_PAPER_PAGES = [[], ["LAST"]]
_PAGE_WORDS_IN_ANY_ORDER = {
    "letter": _SAFE,
    "wide": _SAFE,
    "narrow": _SAFE,
    "sections": _SAFE,
    "missing": _SAFE,
    "ambiguous": _SAFE,
    "continuous": _SAFE,
    "deleted-break": _SAFE,
    "controls": [
        [*_PLAIN, "APRIL", "SECOND", "\u2612", "SHOWN", "STATIC"],
        ["LAST"],
    ],
    "date": [[*_PLAIN, "SAVED", "STATIC"], ["LAST"]],
    "fields": [
        [
            *_PLAIN,
            *("09:15", "CLAUSE", "CONTENTS", "LINK", "TYPED", "CHOSEN"),
            "STATIC",
        ],
        ["LAST"],
    ],
    "page": [[*_PLAIN, "STATIC", "P1OF2"], ["LAST", "P2OF2"]],
    "offer": [_OFFER.split()],
    "review": [
        [*_PLAIN, "NOTED", "DELETED", "DAMAGED", "STATIC"],
        ["LAST"],
    ],
}
_LINKS = {"fields": ["https://example.com/"]}


def _check_links(pdf: bytes, label: str) -> None:
    """Requires the web links of the upload, and no other, in the PDF."""
    listed = subprocess.check_output(["pdfinfo", "-url", "-"], input=pdf)
    links = [line.split()[-1] for line in listed.decode().splitlines()[1:]]
    failures.require(
        links == _LINKS.get(label, []), f"wrong links in {label}: {links}"
    )


def _check_private(pdf: bytes) -> None:
    """Requires no annotation, and no comment or hidden text in properties."""
    failures.require(b"/Annot" not in pdf, "annotation in the PDF")
    for option in ("-isodates", "-meta"):
        shown = subprocess.check_output(["pdfinfo", option, "-"], input=pdf)
        failures.require(
            not any(
                word in shown
                for word in (b"COMMENTTEXT", b"COMMENTAUTHOR", b"HIDDENTEXT")
            ),
            "comment or hidden text in the properties",
        )


def _reference(pdf: bytes, label: str) -> tuple[int, int, bytes]:
    """Returns page-one width, height and RGB after checking every page."""
    text = subprocess.check_output(["pdftotext", "-", "-"], input=pdf)
    pages = [sorted(page.split()) for page in text.decode().split("\f")]
    expected = _PAGE_WORDS_IN_ANY_ORDER.get(label, _PAPER_PAGES)
    failures.require(
        pages == [*map(sorted, expected), []],
        f"wrong words in {label}: {pages}",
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
    """Checks the words of the PDF, and the PNG against its first page."""
    label, columns, rows, encoded_pdf, encoded_png = line.split()
    width, height = int(columns), int(rows)
    pdf = base64.b64decode(encoded_pdf, validate=True)
    _check_links(pdf, label)
    if label == "review":
        _check_private(pdf)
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
    failures.require(
        expected.keys() == actual.keys()
        and all(
            abs(before - after) <= max_text_shift_px
            for name, bounds in expected.items()
            for before, after in zip(bounds, actual[name], strict=True)
        ),
        f"ink moved from {expected} to {actual}",
    )
    for raster in (reference, image):
        failures.require(
            raster[:3] == raster[-3:] == b"\xff" * 3,
            "expected white paper",
        )


def main() -> None:
    """Checks all the exports in the order produced by the fixtures."""
    lines = sys.stdin.readlines()
    labels = [line.split()[0] for line in lines]
    failures.require(
        labels == [*_PAGE_WORDS_IN_ANY_ORDER, "white", "paper"],
        "wrong fixture sequence",
    )
    for record in lines:
        _compare(record)


if __name__ == "__main__":
    main()
