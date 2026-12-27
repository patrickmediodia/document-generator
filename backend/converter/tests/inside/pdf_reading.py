"""Describes a PDF by what Poppler's tools find in it."""

import hashlib
import pathlib
import subprocess
import tempfile
import unicodedata

# Dots for each inch of a rendered page, two for each of the PDF's points.
_DOTS = 144
_SCALE = _DOTS / 72
# A dot darker than this is ink, on a scale up to 255 for white.
_INK = 200


def _output(*command: str) -> str:
    return subprocess.run(
        command, capture_output=True, check=True, timeout=60
    ).stdout.decode()


def _rows(listing: str) -> list[list[str]]:
    """Splits a Poppler table, without its two heading lines.

    Returns:
        The words of each row.
    """
    return [line.split() for line in listing.splitlines()[2:]]


def describe(pdf: bytes) -> dict[str, object]:
    """Reads the text of each page, the fonts and the pictures.

    Returns:
        The words of each page, the names of the fonts without their subset
        prefix and "Regular", and the size of each picture.
    """
    with tempfile.TemporaryDirectory() as folder:
        path = pathlib.Path(folder, "result.pdf")
        path.write_bytes(pdf)
        # In the order of the PDF, so that a table reads row by row.
        text = _output("pdftotext", "-raw", "-enc", "UTF-8", str(path), "-")
        fonts = _rows(_output("pdffonts", str(path)))
        images = _rows(_output("pdfimages", "-list", str(path)))
    return {
        # Poppler ends each page with a form feed.
        "pages": [" ".join(page.split()) for page in text.split("\f")[:-1]],
        "fonts": sorted(
            {row[0].partition("+")[2].removesuffix("-Regular") for row in fonts}
        ),
        "pictures": [
            [int(row[3]), int(row[4])] for row in images if row[2] == "image"
        ],
    }


def letters(text: str) -> list[str]:
    """Lists the visible characters, in no order.

    A PDF's text can order them as drawn and mark the direction of writing.

    Returns:
        The characters.
    """
    return sorted(
        character
        for character in "".join(text.split())
        if unicodedata.category(character) != "Cf"
    )


def _dots(path: pathlib.Path) -> tuple[int, bytes]:
    """Reads a gray picture that pdftoppm wrote.

    Returns:
        Its width, and one byte for each dot, row by row.
    """
    _, size, _, dots = path.read_bytes().split(b"\n", 3)
    return int(size.split()[0]), dots


def _inked(dots: bytes) -> bool:
    return any(dot < _INK for dot in dots)


def _words(listing: str) -> list[list[tuple[str, list[float]]]]:
    """Reads the words that pdftotext lists, with their places.

    Returns:
        For each page, each word and its box in points: left, top, right and
        bottom.
    """
    pages: list[list[tuple[str, list[float]]]] = []
    # A row holds its level, five numbers, a box, a confidence and the text.
    for row in listing.splitlines()[1:]:
        level, *_, left, top, width, height, _, text = row.split("\t", 11)
        if level == "1":
            pages.append([])
        elif level == "5":
            x, y = float(left), float(top)
            box = [x, y, x + float(width), y + float(height)]
            pages[-1].append((text, box))
    return pages


def _word(
    text: str, box: list[float], width: int, dots: bytes
) -> dict[str, object]:
    """Looks at the place of one word on its page.

    Returns:
        The word, its place and whether anything is drawn there.
    """
    left, top, right, bottom = (round(side * _SCALE) for side in box)
    inked = any(
        _inked(dots[row * width + left : row * width + right])
        for row in range(top, bottom)
    )
    return {"text": text, "box": box, "inked": inked}


def look(pdf: bytes) -> list[dict[str, object]]:
    """Renders each page and looks at what is drawn.

    Returns:
        For each page, whether anything is drawn, a digest of the picture and
        its words.
    """
    with tempfile.TemporaryDirectory() as folder:
        path = pathlib.Path(folder, "result.pdf")
        path.write_bytes(pdf)
        listing = _output("pdftotext", "-tsv", str(path), "-")
        _output(
            "pdftoppm", "-gray", "-r", str(_DOTS), str(path), f"{folder}/page"
        )
        pages = []
        for words, picture in zip(
            _words(listing),
            sorted(pathlib.Path(folder).glob("page-*.pgm")),
            strict=True,
        ):
            width, dots = _dots(picture)
            pages.append(
                {
                    "inked": _inked(dots),
                    "digest": hashlib.sha256(dots).hexdigest(),
                    "words": [_word(*word, width, dots) for word in words],
                }
            )
    return pages
