"""Finds `{{name}}` in the text of one equation."""

from collections.abc import Iterator

from lxml import etree

from app import shared_models
from app.word import markup
from app.word.places import controls
from app.word.places import markers
from app.word.places import places

_EQUATION = f"{markup.MATH}oMath"
_RUN = f"{markup.MATH}r"
_TEXT = f"{markup.MATH}t"
_BRACKETS = f"{markup.MATH}d"
_ARGUMENT = f"{markup.MATH}e"
_CHOICE = f"{markup.COMPATIBILITY}Choice"
_FALLBACK = f"{markup.COMPATIBILITY}Fallback"
# No marker reaches across this.
_APART = "\n"


def _character(settings: etree._Element | None, name: str, default: str) -> str:
    """Reads one of the characters that a bracket object is written with.

    Returns:
        The character, or nothing if the object shows none.
    """
    if settings is None:
        return default
    setting = settings.find(f"{markup.MATH}{name}")
    if setting is None:
        return default
    return setting.get(f"{markup.MATH}val", "")[:1]


def _add_bracketed(brackets: etree._Element, pieces: list[str]) -> None:
    """Adds a bracket object's text, as if its brackets had been typed."""
    settings = brackets.find(f"{markup.MATH}dPr")
    pieces.append(_character(settings, "begChr", "("))
    separator = _character(settings, "sepChr", "|")
    for number, argument in enumerate(brackets.iterchildren(_ARGUMENT)):
        if number:
            pieces.append(separator)
        _add_pieces(argument, pieces)
    pieces.append(_character(settings, "endChr", ")"))


def _is_unread(node: etree._Element, *, has_choice: bool) -> bool:
    """Checks for deleted content, settings and a second saved form.

    Returns:
        True if it adds nothing to what the equation shows.
    """
    tag = str(node.tag)
    if tag == _FALLBACK:
        return has_choice
    return tag in controls.REMOVED or tag.endswith("Pr")


def _add_pieces(node: etree._Element, pieces: list[str]) -> None:
    """Adds the math text below a node, in order.

    A fraction, root or other structure is apart from the text around it, and
    so are its parts from each other. A bracket object is not.

    Args:
        node: The element.
        pieces: The text so far. One list serves every level, so the work does
            not grow with the depth.
    """
    # Looked for once, as an element can have very many children.
    has_choice = node.find(_CHOICE) is not None
    for child in node.iterchildren(etree.Element):
        tag = str(child.tag)
        if _is_unread(child, has_choice=has_choice):
            continue
        if tag == _TEXT:
            pieces.append(child.text or "")
        elif tag == _BRACKETS:
            _add_bracketed(child, pieces)
        elif tag == _EQUATION:
            # It is read by itself.
            pieces.append(_APART)
        elif tag == _RUN or not tag.startswith(markup.MATH):
            _add_pieces(child, pieces)
        else:
            pieces.append(_APART)
            _add_pieces(child, pieces)
            pieces.append(_APART)


def find(equation: etree._Element) -> Iterator[places.Skipped]:
    """Finds the names that stay in an equation, as it cannot be filled.

    Args:
        equation: The equation. One inside it is not read.

    Yields:
        Each name, in order.
    """
    pieces: list[str] = []
    _add_pieces(equation, pieces)
    for marker in markers.read("".join(pieces)):
        yield places.Skipped(
            shared_models.NoticeCode.MARKER_IN_EQUATION, marker.name
        )
