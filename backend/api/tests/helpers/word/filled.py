"""Fills documents built in test code and reads the result."""

import io
import zipfile

from lxml import etree

from app.word import check
from app.word import results
from app.word.filling import package
from app.word.filling import prepare

NAMESPACES = {
    "w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main",
    "w14": "http://schemas.microsoft.com/office/word/2010/wordml",
    "mc": "http://schemas.openxmlformats.org/markup-compatibility/2006",
}


def qualified(name: str) -> str:
    """Spells out a name such as `w:p`.

    Returns:
        The name with its namespace.
    """
    prefix, local = name.split(":")
    return f"{{{NAMESPACES[prefix]}}}{local}"


def fill(
    content: bytes, answers: dict[str, str | bool], *, for_pdf: bool = False
) -> bytes:
    """Fills a document as the two runs and the app do, in this process.

    Args:
        content: The document.
        answers: The answers, by field ID.
        for_pdf: Whether LibreOffice is to make a PDF of it.

    Returns:
        The filled file.
    """
    scan = check.examine(content)
    assert isinstance(scan, results.Accepted), scan
    return package.fill(content, prepare.make(scan, answers, for_pdf=for_pdf))


def entries(data: bytes) -> dict[str, bytes]:
    """Unzips a package.

    Returns:
        The content of each entry.
    """
    with zipfile.ZipFile(io.BytesIO(data)) as zipped:
        return {name: zipped.read(name) for name in zipped.namelist()}


def part(data: bytes, name: str = "word/document.xml") -> etree._Element:
    """Reads one XML part of a package.

    Returns:
        Its root.
    """
    return etree.fromstring(entries(data)[name])


def find(root: etree._Element, path: str) -> list[etree._Element]:
    """Finds elements by a path with prefixes.

    Returns:
        The elements.
    """
    return root.findall(path, NAMESPACES)


def shown(node: etree._Element) -> str:
    """Reads what a reader sees of the runs below a node.

    Returns:
        The text, with line breaks and tabs.
    """
    kinds = {qualified("w:br"): "\n", qualified("w:tab"): "\t"}
    text = []
    for run in node.iter(qualified("w:r")):
        for child in run:
            if child.tag == qualified("w:t"):
                text.append(child.text or "")
            text.append(kinds.get(str(child.tag), ""))
    return "".join(text)


def paragraphs(root: etree._Element) -> list[str]:
    """Reads the text of each paragraph.

    Returns:
        One string for each paragraph.
    """
    return [shown(node) for node in root.iter(qualified("w:p"))]
