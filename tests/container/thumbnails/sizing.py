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
    allowed = {
        word + name
        for name in [
            "document",
            "background",
            "pict",
            "body",
            "p",
            "pPr",
            "spacing",
            "r",
            "rPr",
            "t",
            "sz",
            "color",
            "br",
            "sdt",
            "sdtPr",
            "tag",
            "text",
            "sdtContent",
            "sectPr",
            "pgSz",
            "pgMar",
        ]
    }
    allowed.add("{urn:schemas-microsoft-com:vml}rect")
    if len(roots) != 1 or any(
        node.tag not in allowed for node in roots[0].iter()
    ):
        return b""
    return _measure(roots[0])


def _measure(root: etree._Element) -> bytes:
    """Returns the first section's dimensions when the blank is safe."""
    word = markup.WORD
    for control in root.iter(word + "sdt"):
        if control.find(word + "sdtPr/" + word + "text") is None or any(
            control.itertext()
        ):
            return b""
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


def _twips(size: etree._Element) -> bytes:
    """Returns canonical dimensions within the fixture range of 2 to 22 in."""
    word = markup.WORD
    sides = [size.get(word + name, "") for name in ("w", "h")]
    if not all(
        4 <= len(n) <= 5
        and n.isascii()
        and n.isdigit()
        and n[0] != "0"
        and 2880 <= int(n) <= 31680
        for n in sides
    ):
        return b""
    orientation = "landscape" if int(sides[0]) > int(sides[1]) else "portrait"
    if size.get(word + "orient", "portrait") != orientation:
        return b""
    return " ".join(sides).encode()


if __name__ == "__main__":
    isolated.run(dimensions, lambda: dimensions(sample.build()) == b"", b"", 10)
