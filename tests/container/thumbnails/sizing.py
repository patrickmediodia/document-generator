"""Measures a restricted subset of blank Word pages under the reader limits."""

from lxml import etree

from app.word import markup
from app.word import opening
from app.word import sample
from app.word.isolation import isolated


def dimensions(document: bytes) -> bytes:
    """Returns twips only for fixture content and unambiguous page breaks."""
    roots = opening.open_package(document)
    word = markup.WORD
    fixture_tags = (
        "document background pict body p pPr spacing r rPr t sz color br "
        "sdt sdtPr tag text sdtContent sectPr pgSz pgMar"
    )
    allowed = {word + name for name in fixture_tags.split()}
    allowed.add("{urn:schemas-microsoft-com:vml}rect")
    if len(roots) != 1:
        return b""
    root = roots[0]
    if any(node.tag not in allowed for node in root.iter()):
        return b""

    for control in root.iter(word + "sdt"):
        text_field = control.find(word + "sdtPr/" + word + "text")
        if text_field is None or any(control.itertext()):
            return b""
    return _first_section_size(root)


def _first_section_size(root: etree._Element) -> bytes:
    """Returns twips when paragraph sections precede one final section."""
    word = markup.WORD
    bodies = root.findall(word + "body")
    if len(bodies) != 1:
        return b""
    body = bodies[0]
    terminal = body.findall(word + "sectPr")
    breaks = body.findall(word + "p/" + word + "pPr/" + word + "sectPr")
    sections = list(root.iter(word + "sectPr"))
    if (
        len(terminal) != 1
        or body[-1] != terminal[0]
        or sections != breaks + terminal
    ):
        return b""
    sizes = sections[0].findall(word + "pgSz")
    if len(sizes) != 1:
        return b""
    return _twips(sizes[0])


def _valid_side(value: str) -> bool:
    """Returns whether canonical decimal twips span 2 through 22 inches."""
    twips_per_inch = 1440
    if not (4 <= len(value) <= 5 and value.isascii() and value.isdigit()):
        return False
    return not value.startswith("0") and (
        2 * twips_per_inch <= int(value) <= 22 * twips_per_inch
    )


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
