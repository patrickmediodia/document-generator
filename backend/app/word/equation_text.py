"""Finds `{{name}}` in the text of one equation."""

from collections.abc import Iterator

from lxml import etree

from app import api_models
from app.word import controls
from app.word import markers
from app.word import markup
from app.word import places

_EQUATION = f"{markup.MATH}oMath"
_RUN = f"{markup.MATH}r"
_TEXT = f"{markup.MATH}t"
_BRACKETS = f"{markup.MATH}d"
_ARGUMENT = f"{markup.MATH}e"
_CHOICE = f"{markup.COMPATIBILITY}Choice"
_FALLBACK = f"{markup.COMPATIBILITY}Fallback"
# No marker reaches across this.
_APART = "\n"


def _character(brackets: etree._Element, name: str, default: str) -> str:
    """Reads one of the characters that a bracket object is written with.

    Returns:
        The character, or nothing if the object shows none.
    """
    setting = brackets.find(f"{markup.MATH}dPr/{markup.MATH}{name}")
    if setting is None:
        return default
    return setting.get(f"{markup.MATH}val", "")[:1]


def _bracketed(brackets: etree._Element) -> Iterator[str]:
    """Reads a bracket object as if its brackets had been typed.

    Yields:
        The pieces of its text.
    """
    yield _character(brackets, "begChr", "(")
    separator = _character(brackets, "sepChr", "|")
    for number, argument in enumerate(brackets.iterchildren(_ARGUMENT)):
        if number:
            yield separator
        yield from _pieces(argument)
    yield _character(brackets, "endChr", ")")


def _is_unread(node: etree._Element, *, has_choice: bool) -> bool:
    """Checks for deleted content, settings and a second saved form.

    Returns:
        True if it adds nothing to what the equation shows.
    """
    tag = str(node.tag)
    if tag == _FALLBACK:
        return has_choice
    return tag in controls.REMOVED or tag.endswith("Pr")


def _pieces(node: etree._Element) -> Iterator[str]:
    """Reads the math text below a node, in order.

    A fraction, root or other structure is apart from the text around it, and
    so are its parts from each other. A bracket object is not.

    Yields:
        The pieces of text.
    """
    # Looked for once, as an element can have very many children.
    has_choice = node.find(_CHOICE) is not None
    for child in node.iterchildren(etree.Element):
        tag = str(child.tag)
        if _is_unread(child, has_choice=has_choice):
            continue
        if tag == _TEXT:
            yield child.text or ""
        elif tag == _BRACKETS:
            yield from _bracketed(child)
        elif tag == _EQUATION:
            # It is read by itself.
            yield _APART
        elif tag == _RUN or not tag.startswith(markup.MATH):
            yield from _pieces(child)
        else:
            yield _APART
            yield from _pieces(child)
            yield _APART


def find(equation: etree._Element) -> Iterator[places.Skipped]:
    """Finds the names that stay in an equation, as it cannot be filled.

    Args:
        equation: The equation. One inside it is not read.

    Yields:
        Each name, in order.
    """
    text = "".join(_pieces(equation))
    for marker in markers.read(text):
        yield places.Skipped(
            api_models.NoticeCode.MARKER_IN_EQUATION, marker.name
        )
