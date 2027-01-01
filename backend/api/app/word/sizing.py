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
_STRICT = "{http://purl.oclc.org/ooxml/wordprocessingml/main}"
_SECTION_TAGS = (f"{_WORD}sectPr", f"{_STRICT}sectPr")
_SIZE_TAGS = (f"{_WORD}pgSz", f"{_STRICT}pgSz")
_SPEC_VANISH = (f"{_WORD}specVanish", f"{_STRICT}specVanish")
_WRITER_DEFAULT_SIDES = ("12240", "15840")
_UNKNOWN_SIDES = ("", "")
_ABOVE_A_BREAK_IN_THE_BODY = tuple(
    f"{_WORD}{name}" for name in ("pPr", "p", "body", "document")
)
_WHOLE_NUMBER = re.compile("[1-9][0-9]{3,4}")


def _is_plain_break(paragraph: etree._Element) -> bool:
    """Returns whether a break paragraph passes the checks on its settings.

    It must hold one section break and no frame, and neither it nor the
    paragraph before it may hold a style separator (specVanish).
    """
    before = paragraph.itersiblings(f"{_WORD}p", preceding=True)
    breaks = [
        section
        for settings in paragraph.iterchildren(f"{_WORD}pPr")
        for section in settings.iterchildren(*_SECTION_TAGS)
    ]
    return (
        len(breaks) == 1
        and paragraph.find(f"{_WORD}pPr/{_WORD}framePr") is None
        and all(
            next(node.iter(*_SPEC_VANISH), None) is None
            for node in (paragraph, next(before, paragraph))
        )
    )


def _page_one_sides(body: etree._Element) -> tuple[str, str]:
    """Returns the width and height of page one in twips.

    Both are empty where Writer may skip the section or its size.
    """
    section = next(body.iter(*_SECTION_TAGS), None)
    if section is None:
        return _WRITER_DEFAULT_SIDES
    above = tuple(node.tag for node in section.iterancestors())
    if above == _ABOVE_A_BREAK_IN_THE_BODY:
        usual = _is_plain_break(markup.parent_of(markup.parent_of(section)))
    else:
        usual = section is body[-1]
    if not usual:
        return _UNKNOWN_SIDES
    sizes = [
        size
        for size in section.iter(*_SIZE_TAGS)
        if next(size.iterancestors(f"{_WORD}sectPrChange"), None) is None
    ]
    if not sizes:
        return _WRITER_DEFAULT_SIDES
    if len(sizes) > 1 or sizes[0].getparent() is not section:
        return _UNKNOWN_SIDES
    return sizes[0].get(f"{_WORD}w", ""), sizes[0].get(f"{_WORD}h", "")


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
    sides = _page_one_sides(body)
    return " ".join(sides).encode() if all(map(_is_usable, sides)) else b""


def main() -> None:
    """Measures a single copy under the Word reader limits."""
    isolated.run(
        dimensions, lambda: dimensions(sample.build()) != b"", b"", seconds=10
    )


if __name__ == "__main__":
    main()
