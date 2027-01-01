"""Measures the first page of gallery copies under the Word limits."""

import re

from lxml import etree

from app import errors
from app.word import markup
from app.word import opening
from app.word import sample
from app.word.isolation import isolated

_WORD = markup.WORD
MIN_TWIPS = 2 * 1440
MAX_TWIPS = 22 * 1440
_WRITER_DEFAULT_SIDES = ("12240", "15840")
_WHOLE_NUMBER = re.compile("[1-9][0-9]{3,4}")


def _writers_first_section(body: etree._Element) -> etree._Element | None:
    """Returns the section that Writer takes page one from."""
    for section in body.iterfind(f".//{_WORD}pPr/{_WORD}sectPr"):
        if next(section.iterancestors(f"{_WORD}txbxContent"), None) is None:
            return section
    return next(body.iterchildren(f"{_WORD}sectPr", reversed=True), None)


def _writers_sides(section: etree._Element | None) -> tuple[str, str]:
    """Returns the width and height that Writer gives a section."""
    sizes = [] if section is None else section.findall(f"{_WORD}pgSz")
    if not sizes:
        return _WRITER_DEFAULT_SIDES
    return sizes[-1].get(f"{_WORD}w", ""), sizes[-1].get(f"{_WORD}h", "")


def _is_usable(side: str) -> bool:
    """Returns whether decimal twips span 2 through 22 inches."""
    return bool(_WHOLE_NUMBER.fullmatch(side)) and (
        MIN_TWIPS <= int(side) <= MAX_TWIPS
    )


def dimensions(document: bytes) -> bytes:
    """Returns the twips of page one, or an empty reply to skip the picture."""
    try:
        root = opening.open_package(document)[0]
    except errors.RefusedError:
        return b""
    body = root.find(f"{_WORD}body")
    if body is None:
        return b""
    sides = _writers_sides(_writers_first_section(body))
    return " ".join(sides).encode() if all(map(_is_usable, sides)) else b""


def main() -> None:
    """Measures a single copy under the Word reader limits."""
    isolated.run(
        dimensions, lambda: dimensions(sample.build()) != b"", b"", seconds=10
    )


if __name__ == "__main__":
    main()
