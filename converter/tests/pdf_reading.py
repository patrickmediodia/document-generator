"""Describes a PDF by what Poppler's tools find in it."""

import pathlib
import subprocess
import tempfile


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
