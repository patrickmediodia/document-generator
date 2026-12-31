"""Measures unambiguous first pages of blank copies under the Word limits."""

from lxml import etree

from app import errors
from app.word import markup
from app.word import opening
from app.word import sample
from app.word.isolation import isolated

_WORD = markup.WORD
MIN_TWIPS = 2 * 1440
MAX_TWIPS = 22 * 1440
_UNSAFE = tuple(
    "{*}" + name
    for name in (
        "fldChar",
        "fldSimple",
        "instrText",
        "fld",
        "dataBinding",
        "date",
        "dropDownList",
        "comboBox",
        "checkbox",
        "showingPlcHdr",
        "placeholder",
        "commentReference",
        "delText",
        "altChunk",
        "sectPrChange",
        "pgSzChange",
    )
)


def _static(root: etree._Element) -> bool:
    """Returns whether Writer can draw this story without field substitution."""
    if next(root.iter(*_UNSAFE), None) is not None:
        return False
    for control in root.iter("{*}sdt"):
        properties = control.find(_WORD + "sdtPr")
        if (
            properties is None
            or properties.find(_WORD + "text") is None
            or any(control.itertext())
        ):
            return False
    text = "".join(root.itertext())
    return "{{" not in text and "}}" not in text


def dimensions(document: bytes) -> bytes:
    """Returns first-section twips or an empty reply to skip the picture."""
    try:
        roots = opening.open_package(document)
    except errors.RefusedError:
        return b""
    if not all(map(_static, roots)):
        return b""
    return _first_section_size(roots[0])


def _first_section_size(root: etree._Element) -> bytes:
    """Returns twips when paragraph sections precede one final section."""
    bodies = root.findall(_WORD + "body")
    if len(bodies) != 1:
        return b""
    body = bodies[0]
    terminal = body.findall(_WORD + "sectPr")
    breaks = body.findall(_WORD + "p/" + _WORD + "pPr/" + _WORD + "sectPr")
    sections = list(root.iter(_WORD + "sectPr"))
    if (
        len(terminal) != 1
        or body[-1] != terminal[0]
        or sections != breaks + terminal
    ):
        return b""
    for section in sections:
        for kind in section.findall(_WORD + "type"):
            if kind.get(_WORD + "val") != "nextPage":
                return b""
    sizes = sections[0].findall(_WORD + "pgSz")
    if len(sizes) != 1:
        return b""
    return _twips(sizes[0])


def _valid_side(value: str) -> bool:
    """Returns whether canonical decimal twips span 2 through 22 inches."""
    if not (4 <= len(value) <= 5 and value.isascii() and value.isdigit()):
        return False
    return not value.startswith("0") and (MIN_TWIPS <= int(value) <= MAX_TWIPS)


def _twips(size: etree._Element) -> bytes:
    """Returns width and height only if they agree with the orientation."""
    width = size.get(markup.WORD + "w", "")
    height = size.get(markup.WORD + "h", "")
    if not _valid_side(width) or not _valid_side(height):
        return b""
    orientation = "landscape" if int(width) > int(height) else "portrait"
    if size.get(markup.WORD + "orient", "portrait") != orientation:
        return b""
    return f"{width} {height}".encode()


def main() -> None:
    """Measures a single blank under the Word reader limits."""
    isolated.run(
        dimensions, lambda: dimensions(sample.build()) == b"", b"", seconds=10
    )


if __name__ == "__main__":
    main()
