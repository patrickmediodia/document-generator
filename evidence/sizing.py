"""Measures a restricted subset of blank Word pages under the reader limits."""

from app.word import markup, opening, sample
from app.word.isolation import isolated


def dimensions(document: bytes) -> bytes:
    """Returns twips only for plain text and unambiguous page breaks."""
    roots = opening.open_package(document)
    word = markup.WORD
    allowed = {
        word + name
        for name in [
            "document",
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
    if len(roots) != 1 or any(
        node.tag not in allowed for node in roots[0].iter()
    ):
        return b""
    root = roots[0]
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
    size = sizes[0]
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
