"""Reads what a control holds, which is what its field starts with."""

import dataclasses
import datetime
import enum
import re
from typing import Annotated

from lxml import etree
import pydantic

from app.word import markup
from app.word.places import controls
from app.word.places import markers
from app.word.places import places
from app.word.places import prompts
from app.word.rules import elements
from app.word.rules import tracked_changes
from app.word.values import answers
from app.word.values import run_text

MAX_SHOWN_DATE_LENGTH = 200
_STORED_DATE = re.compile("([0-9]{4}-[0-9]{2}-[0-9]{2})(T[0-9:.+Z-]{0,30})?")
_TEXT = f"{markup.WORD}t"
_PARAGRAPH = f"{markup.WORD}p"
_BREAK = f"{markup.WORD}br"
_CHARACTERS = {
    f"{markup.WORD}tab": "\t",
    f"{markup.WORD}cr": "\n",
    f"{markup.WORD}noBreakHyphen": "\u2011",
}
# What can stand around the paragraphs of a control.
_AROUND_PARAGRAPHS = frozenset(
    f"{markup.WORD}{name}"
    for name in ("sdt", "sdtContent", "customXml", "tr", "tc")
)
# Within a line, what is in them shows as if they were not there.
_CONTAINERS = frozenset(
    f"{markup.WORD}{name}"
    for name in (
        *("r", "hyperlink", "sdt", "sdtContent", "smartTag", "customXml"),
        *("ins", "moveTo", "dir", "bdo"),
    )
)
# They add nothing to what a reader sees of the text.
_SILENT = (
    frozenset(controls.REMOVED)
    | elements.RANGE_MARKS
    | elements.tags(
        markup.WORD,
        """
        pPr rPr sdtPr sdtEndPr tblPrEx trPr tcPr smartTagPr customXmlPr
        proofErr lastRenderedPageBreak softHyphen commentReference
        """,
    )
)


class Problem(enum.StrEnum):
    """Why a field starts empty although the document holds something."""

    DIFFERS = "differs"
    UNSHOWABLE = "unshowable"
    NOT_AN_OPTION = "not_an_option"
    UNKNOWN_DATE = "unknown_date"
    TOO_LONG = "too_long"
    TOO_MUCH = "too_much"


@dataclasses.dataclass(frozen=True, slots=True)
class Start:
    """What one place, or all places of a field, start with.

    A place of a date control has the text that it shows as its value, until
    the text is compared with the stored date.
    """

    value: Annotated[
        str, pydantic.Field(max_length=answers.MAX_ANSWER_LENGTH)
    ] = ""
    problem: Problem | None = None
    # The date that a date control stores.
    stored: datetime.date | None = None


def merged(one: Start, other: Start) -> Start:
    """Puts together what two places of one field hold.

    Returns:
        What both hold, or that they differ.
    """
    return one if one == other else Start(problem=Problem.DIFFERS)


class _UnshowableError(Exception):
    """The content holds something that is no text."""


def _line_break(node: etree._Element) -> str:
    """Reads a break, which is a line break unless it says otherwise.

    Returns:
        The line break.

    Raises:
        _UnshowableError: It breaks a page or column.
    """
    if node.get(f"{markup.WORD}type", "textWrapping") != "textWrapping":
        raise _UnshowableError
    return "\n"


def _add_line(node: etree._Element, pieces: list[str]) -> None:
    """Adds what a reader sees of a line, in order.

    Args:
        node: An element of the line.
        pieces: The text so far.

    Raises:
        _UnshowableError: Something below the node is not known to be text.
    """
    for child in node.iterchildren(etree.Element):
        tag = str(child.tag)
        if tag == _TEXT:
            # A comment or an element inside would part the text in pieces.
            if len(child):
                raise _UnshowableError
            pieces.append(child.text or "")
        elif tag in _CHARACTERS:
            pieces.append(_CHARACTERS[tag])
        elif tag == _BREAK:
            pieces.append(_line_break(child))
        elif tag in _CONTAINERS:
            _add_line(child, pieces)
        elif tag not in _SILENT:
            raise _UnshowableError


def _line(node: etree._Element) -> str:
    pieces: list[str] = []
    _add_line(node, pieces)
    return "".join(pieces)


def _add_paragraphs(node: etree._Element, lines: list[str]) -> None:
    """Adds the line of each paragraph below a node, in order.

    Args:
        node: The content of a control with paragraphs, or a step into it.
        lines: The lines so far.

    Raises:
        _UnshowableError: Something beside a paragraph is not known.
    """
    for child in node.iterchildren(etree.Element):
        tag = str(child.tag)
        if tag == _PARAGRAPH:
            lines.append(_line(child))
        elif tracked_changes.is_deleted_row(child):
            continue
        elif tag in _AROUND_PARAGRAPHS:
            _add_paragraphs(child, lines)
        elif tag not in _SILENT:
            raise _UnshowableError


def shown_text(content: etree._Element) -> str | None:
    """Reads the text of a control, with line breaks between paragraphs.

    Returns:
        The text as a reader sees it, or None if the control holds something
        that is not known to be text.
    """
    try:
        if next(content.iter(_PARAGRAPH), None) is None:
            return _line(content)
        lines: list[str] = []
        _add_paragraphs(content, lines)
    except _UnshowableError:
        return None
    return "\n".join(lines)


def _text(content: etree._Element) -> str:
    """Reads what a control starts its field with.

    Returns:
        The text, as an answer would be sent.

    Raises:
        _UnshowableError: It holds something that is not known to be text, or
            `{{name}}`.
    """
    text = shown_text(content)
    if text is None or next(markers.read(text), None) is not None:
        raise _UnshowableError
    return run_text.clean(text)


def _limited(value: str) -> Start:
    if len(value) > answers.MAX_ANSWER_LENGTH:
        return Start(problem=Problem.TOO_LONG)
    return Start(value)


def _choice(place: places.Place, text: str) -> Start:
    """Reads what a list control starts with.

    Returns:
        The label of the option that it shows. A combo box can also show a
        line of its own.
    """
    label = next(
        (label for label, _ in place.options if run_text.clean(label) == text),
        None,
    )
    if label is None and not place.allows_other:
        return Start(problem=Problem.NOT_AN_OPTION)
    if place.allows_other and "\n" in text:
        return Start(problem=Problem.UNSHOWABLE)
    return _limited(text if label is None else label)


def _date(properties: etree._Element | None, text: str) -> Start:
    """Reads what a date control stores and shows.

    Returns:
        Both, or that there is no date to compare the text with.
    """
    node = None if properties is None else properties.find(f"{markup.WORD}date")
    full = "" if node is None else node.get(f"{markup.WORD}fullDate", "")
    found = _STORED_DATE.fullmatch(full)
    # One date typed with other kinds of space is the same text.
    shown = " ".join(text.split())
    if found and len(shown) <= MAX_SHOWN_DATE_LENGTH:
        try:
            return Start(shown, stored=datetime.date.fromisoformat(found[1]))
        except ValueError:
            pass
    return Start(problem=Problem.UNKNOWN_DATE)


def _held(
    place: places.Place, properties: etree._Element | None, text: str
) -> Start:
    """Reads what a control with some text starts with, by its kind.

    Returns:
        The start.
    """
    if place.kind is places.Kind.DATE:
        return _date(properties, text)
    if place.kind is places.Kind.CHOICE:
        return _choice(place, text)
    return _limited(text)


def read(place: places.Place) -> Start:
    """Reads what one place holds.

    Args:
        place: A place that is no checkbox.

    Returns:
        Nothing for a marker, a prompt or only spaces.
    """
    if place.slices:
        return Start()
    properties = place.element.find(f"{markup.WORD}sdtPr")
    content = place.element.find(f"{markup.WORD}sdtContent")
    if content is None or prompts.is_shown(properties):
        return Start()
    try:
        text = _text(content)
    except _UnshowableError:
        return Start(problem=Problem.UNSHOWABLE)
    return _held(place, properties, text) if text.strip() else Start()
