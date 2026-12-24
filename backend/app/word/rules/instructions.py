"""Walks a part and reads what its fields are made of, in document order.

A field element anywhere Word does not write one refuses the document, and so
does anything inside a field's code that is not listed here. What can be read is
handed to `readings`, with the tracked changes around it.
"""

from collections.abc import Callable
import functools
from typing import NamedTuple

from lxml import etree

from app.word import markup
from app.word import refusals
from app.word.rules import elements
from app.word.rules import readings
from app.word.rules import tracked_changes


class _Around(NamedTuple):
    """What surrounds an element."""

    changes: tuple[tracked_changes._Change, ...] = ()
    # How many of the changes are around the whole story.
    outside: int = 0
    # Word writes field elements here.
    written: bool = True


def _enter(around: _Around, reading: readings.Reading) -> None:
    reading.enter(around.changes[around.outside :])


def _children(
    node: etree._Element, around: _Around, reading: readings.Reading
) -> None:
    for child in node:
        _element(child, around, reading)


def _story(node: etree._Element, around: _Around) -> None:
    reading = readings.Reading()
    _children(node, around._replace(outside=len(around.changes)), reading)
    reading.close()


def _alternatives(
    node: etree._Element, around: _Around, reading: readings.Reading
) -> None:
    """Reads AlternateContent, of which a reader sees one branch."""

    def branch(child: etree._Element) -> None:
        _element(child, around, reading)
        _enter(around, reading)

    ways: list[Callable[[], None]] = []
    for child in node:
        if child.tag in (elements._CHOICE, elements._FALLBACK):
            ways.append(functools.partial(branch, child))
        else:
            # Only the branches are read, so no field belongs elsewhere.
            _element(child, around._replace(written=False), reading)
    if node.find(elements._FALLBACK) is None:
        # A reader that understands no choice sees nothing.
        ways.append(lambda: None)
    _enter(around, reading)
    reading.fork(ways)


def _field_element(
    node: etree._Element, around: _Around, reading: readings.Reading
) -> None:
    refusals.require_field(around.written)
    _enter(around, reading)
    if node.tag == elements._SIMPLE:
        instruction = node.get(f"{markup.WORD}instr")
        refusals.require_field(instruction is not None)
        reading.begin()
        reading.code(str(instruction))
        reading.separate()
        reading.end()
        # Its content is the result.
        _story(node, around)
    elif node.tag == elements._CHARACTER:
        kind = node.get(f"{markup.WORD}fldCharType")
        refusals.require_field(kind in ("begin", "separate", "end"))
        if kind == "begin":
            reading.begin()
        elif kind == "separate":
            reading.separate()
        else:
            reading.end()
    else:
        refusals.require_field(
            next(node.iterchildren(etree.Element), None) is None
        )
        if node.tag == elements._DELETED_INSTRUCTION:
            refusals.require_field(
                any(
                    change.tag in tracked_changes._REMOVING
                    for change in around.changes
                )
            )
        reading.code(_string(node))


def _string(node: etree._Element) -> str:
    """Reads the letters in an element, leaving comments out.

    Returns:
        The letters.
    """
    # Far quicker than XPath's string value, which is the same.
    return etree.tostring(
        node, method="text", encoding="unicode", with_tail=False
    )


def _ordinary(node: etree._Element, reading: readings.Reading) -> None:
    """Reads what is not a field element but can stand in a code."""
    if node.tag in elements._TEXT:
        value = _string(node)
        if value.strip():
            reading.text()
        elif value:
            reading.space(value)
    elif node.tag in elements._SPACES:
        reading.space(" ")


def _is_skipped(tag: str) -> bool:
    """Checks for Word's or math's own properties, or a field's own data.

    Returns:
        True if the element is not walked into.
    """
    if tag in elements._FIELD_DATA:
        return True
    return tag.startswith((markup.WORD, elements._MATH)) and tag.endswith("Pr")


def _is_in_run(node: etree._Element) -> bool:
    parent = node.getparent()
    return parent is not None and parent.tag in elements._RUNS


def _require_no_letters(text: str | None) -> None:
    # Only what XML ignores between elements: any other space is a letter here.
    refusals.require_field(not (text or "").strip(" \t\r\n"))


def _element(
    node: etree._Element, around: _Around, reading: readings.Reading
) -> None:
    """Judges one element and what follows it, then walks into it.

    Every element is met here, so what a code can hold is decided here.
    """
    if not isinstance(node.tag, str):
        # A comment or instruction to software, of which only the tail counts.
        if reading.in_code(around.changes[around.outside :]):
            _require_no_letters(node.tail)
        return
    tag = node.tag
    inside = around
    if tag in tracked_changes._CHANGES:
        inside = around._replace(
            changes=(*around.changes, tracked_changes._change(node))
        )
    elif tag != f"{markup.WORD}p" and (marked := tracked_changes._marked(node)):
        inside = around._replace(changes=around.changes + marked)
    here = inside.changes[inside.outside :]
    if tag.endswith("Pr") or tag in elements._FIELD_DATA:
        # Neither is read, so neither can hold a field.
        refusals.require_field(
            next(node.iter(*elements._FIELD_ELEMENTS), None) is None
        )
    if _is_skipped(tag):
        if reading.in_code(here):
            refusals.require_field(tag in elements._SETTINGS)
            # A field's data is written as letters, and holds no elements.
            if tag != f"{markup.WORD}fldData" or len(node) > 0:
                _require_no_letters(_string(node))
    else:
        refusals.require_field(
            tag in elements._LISTED or not reading.in_code(here)
        )
        _walk(node, inside, reading)
    # What follows the element is outside any change that it is.
    tail = node.tail
    if tail and reading.in_code(around.changes[around.outside :]):
        _require_no_letters(tail)


def _walk(
    node: etree._Element, around: _Around, reading: readings.Reading
) -> None:
    """Reads what a judged element holds, but not what follows it."""
    tag = str(node.tag)
    if tag in elements._FIELD_ELEMENTS:
        _field_element(node, around, reading)
    elif tag not in elements._CONTAINERS:
        # What can be seen keeps the changes before and after it apart, and
        # so does anything in a run.
        if tag not in elements._MARKERS or _is_in_run(node):
            _enter(around, reading)
        # Outside a code, text and spaces change nothing.
        shown = tag in elements._TEXT or tag in elements._SPACES
        if shown and reading.in_code(around.changes[around.outside :]):
            _ordinary(node, reading)
    # A field element can have just started a code.
    text = node.text
    if (
        text
        and tag not in elements._LETTERED
        and reading.in_code(around.changes[around.outside :])
    ):
        _require_no_letters(text)
    if tag in (
        elements._INSTRUCTION,
        elements._DELETED_INSTRUCTION,
        elements._SIMPLE,
    ):
        return
    written = tag in elements._AROUND_FIELDS or (
        tag.startswith(elements._MATH) and not tag.endswith("Pr")
    )
    # A text box starts afresh, whatever drawing elements hold it.
    written = written and (around.written or tag == elements._TEXT_BOX)
    inside = around
    if written != around.written:
        inside = around._replace(written=written)
    if tag == elements._ALTERNATE:
        _alternatives(node, inside, reading)
    elif tag in elements._STORIES:
        _story(node, inside)
    else:
        _children(node, inside, reading)
    if tag == f"{markup.WORD}p":
        _enter(
            around._replace(
                changes=around.changes + tracked_changes._marked(node)
            ),
            reading,
        )
        reading.space(" ")


def check(root: etree._Element) -> None:
    """Refuses a part with a field that is not allowed.

    Raises:
        errors.RefusedError: A field element is where Word writes none, or some
            way of reading the part has a field that is not allowed.
    """
    found = False
    for node in root.iter(*(f"{{*}}{name}" for name in elements._FIELD_NAMES)):
        # Word's own namespace is the only one that is read.
        refusals.require_field(node.tag in elements._FIELD_ELEMENTS)
        found = True
    if found:
        written = str(root.tag) in elements._AROUND_FIELDS
        _story(root, _Around(written=written))
