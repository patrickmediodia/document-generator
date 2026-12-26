"""Writes text as Word holds it."""

import re

from lxml import etree

from app.word import markup

_TEXT = f"{markup.WORD}t"
_SPACE = "{http://www.w3.org/XML/1998/namespace}space"
# Includes Word's own line break, the vertical tab.
_LINE_ENDING = re.compile("\r\n|[\r\x0b\x85\u2028\u2029]")
_NOT_XML = re.compile("[\x00-\x08\x0c\x0e-\x1f\ud800-\udfff\ufffe\uffff]")
_ELEMENTS = {"\n": f"{markup.WORD}br", "\t": f"{markup.WORD}tab"}
_PIECE = re.compile("([\n\t])")
# What XML counts as space.
_SPACES = " \t\r\n"


def _keeps_spaces(element: etree._Element) -> bool:
    """Checks the nearest mark on an element or around it.

    Returns:
        True if it says to keep the outer spaces.
    """
    for node in (element, *element.iterancestors()):
        mark = node.get(_SPACE)
        if mark is not None:
            return mark == "preserve"
    return False


def shown(element: etree._Element) -> tuple[str, int]:
    """Reads what Word shows of a text element.

    Args:
        element: The text element.

    Returns:
        The text, and how many characters Word leaves out before it.
    """
    text = element.text or ""
    if text == text.strip(_SPACES) or _keeps_spaces(element):
        return text, 0
    return text.strip(_SPACES), len(text) - len(text.lstrip(_SPACES))


def clean(text: str) -> str:
    """Prepares text for a document.

    Args:
        text: An answer, as it was sent.

    Returns:
        The text with one kind of line ending and without the characters that
        XML cannot hold.
    """
    return _NOT_XML.sub("", _LINE_ENDING.sub("\n", text))


def text_element(text: str) -> etree._Element:
    """Builds a text element that keeps every space of its text.

    Args:
        text: Text without breaks or tabs, as XML can hold it.

    Returns:
        The element.
    """
    element = etree.Element(_TEXT, {_SPACE: "preserve"})
    element.text = text
    return element


def retype(element: etree._Element, text: str) -> None:
    """Changes what a text element says, keeping every space of its text.

    Args:
        element: The text element.
        text: Text without breaks or tabs, as XML can hold it.
    """
    element.text = text
    if text != text.strip():
        element.set(_SPACE, "preserve")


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
            written.append(text_element(piece))
    return written
