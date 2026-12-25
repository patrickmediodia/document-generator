"""Writes an answer's text as Word holds it."""

import re

from lxml import etree

from app.word import markup

_SPACE = "{http://www.w3.org/XML/1998/namespace}space"
# Includes Word's own line break, the vertical tab.
_LINE_ENDING = re.compile("\r\n|[\r\x0b\x85\u2028\u2029]")
_NOT_XML = re.compile("[\x00-\x08\x0c\x0e-\x1f\ud800-\udfff\ufffe\uffff]")
_ELEMENTS = {"\n": f"{markup.WORD}br", "\t": f"{markup.WORD}tab"}
_PIECE = re.compile("([\n\t])")


def clean(text: str) -> str:
    """Prepares text for a document.

    Args:
        text: An answer, as it was sent.

    Returns:
        The text with one kind of line ending and without the characters that
        XML cannot hold.
    """
    return _NOT_XML.sub("", _LINE_ENDING.sub("\n", text))


def elements(text: str) -> list[etree._Element]:
    """Builds what a run holds to show some text.

    Args:
        text: An answer, as it was sent.

    Returns:
        The text, line break and tab elements, in order.
    """
    written: list[etree._Element] = []
    for piece in _PIECE.split(clean(text)):
        if piece in _ELEMENTS:
            written.append(etree.Element(_ELEMENTS[piece]))
        elif piece:
            element = etree.Element(f"{markup.WORD}t", {_SPACE: "preserve"})
            element.text = piece
            written.append(element)
    return written
