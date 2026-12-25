"""Walks a part and reads what its fields are made of, in document order.

A field element anywhere Word does not write one refuses the document, and so
does anything inside a field's code that `elements` does not list. What can be
read is handed to `readings`, with the tracked changes around it.
"""

from collections.abc import Callable
import functools
from typing import NamedTuple

from lxml import etree

from app.word import markup
from app.word import refusals
from app.word.rules import elements
from app.word.rules import equations
from app.word.rules import readings
from app.word.rules import tracked_changes


class _Around(NamedTuple):
    """What surrounds an element."""

    changes: tuple[tracked_changes.Change, ...] = ()
    # How many of the changes are around the whole story.
    outside: int = 0
    # Word writes field elements here.
    written: bool = True

    def inside(self, changes: tuple[tracked_changes.Change, ...]) -> _Around:
        return self._replace(changes=self.changes + changes)

    def enter(self, reading: readings.Reading) -> None:
        reading.enter(self.changes[self.outside :])

    def in_code(self, reading: readings.Reading) -> bool:
        return reading.in_code(self.changes[self.outside :])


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
        around.enter(reading)

    ways: list[Callable[[], None]] = []
    for child in node:
        if child.tag in elements.BRANCHES:
            ways.append(functools.partial(branch, child))
        else:
            # Only the branches are read, so no field belongs elsewhere.
            _element(child, around._replace(written=False), reading)
    if node.find(elements.FALLBACK) is None:
        # A reader that understands no choice sees nothing.
        ways.append(lambda: None)
    around.enter(reading)
    reading.fork(ways)


def _letters(node: etree._Element) -> str:
    """Reads the letters in an element, leaving comments out.

    Returns:
        The letters.
    """
    # Far quicker than XPath's string value, which is the same.
    return etree.tostring(
        node, method="text", encoding="unicode", with_tail=False
    )


def _field_element(
    node: etree._Element, around: _Around, reading: readings.Reading
) -> None:
    refusals.require_field(around.written)
    around.enter(reading)
    if node.tag == elements.SIMPLE_FIELD:
        _simple_field(node, around, reading)
    elif node.tag == elements.FIELD_MARK:
        _field_mark(node, reading)
    else:
        _instruction(node, around, reading)


def _simple_field(
    node: etree._Element, around: _Around, reading: readings.Reading
) -> None:
    instruction = node.get(f"{markup.WORD}instr")
    refusals.require_field(instruction is not None)
    reading.begin()
    reading.code(str(instruction))
    reading.separate()
    reading.end()
    # Its content is the result.
    _story(node, around)


def _field_mark(node: etree._Element, reading: readings.Reading) -> None:
    kind = node.get(f"{markup.WORD}fldCharType")
    refusals.require_field(kind in ("begin", "separate", "end"))
    if kind == "begin":
        reading.begin()
    elif kind == "separate":
        reading.separate()
    else:
        reading.end()


def _instruction(
    node: etree._Element, around: _Around, reading: readings.Reading
) -> None:
    refusals.require_field(next(node.iterchildren(etree.Element), None) is None)
    if node.tag == elements.DELETED_CODE:
        refusals.require_field(any(change.removes for change in around.changes))
    reading.code(_letters(node))


def _shown(node: etree._Element, reading: readings.Reading) -> None:
    """Reads text or a space that stands in a code."""
    if node.tag in elements.SPACES:
        reading.space(" ")
        return
    letters = _letters(node)
    if letters.strip():
        reading.text()
    elif letters:
        reading.space(letters)


def _is_in_run(node: etree._Element) -> bool:
    parent = node.getparent()
    return parent is not None and parent.tag in elements.RUNS


def _other(
    node: etree._Element, around: _Around, reading: readings.Reading
) -> None:
    """Reads what is no field element and holds no more of a code."""
    # What can be seen keeps the changes before and after it apart, and so does
    # anything in a run.
    if node.tag not in elements.MARKERS or _is_in_run(node):
        around.enter(reading)
    # Outside a code, text and spaces change nothing.
    shown = node.tag in elements.TEXT or node.tag in elements.SPACES
    if shown and around.in_code(reading):
        _shown(node, reading)


def _require_no_letters(text: str | None) -> None:
    # Only what XML ignores between elements: any other space is a letter here.
    refusals.require_field(not (text or "").strip(" \t\r\n"))


def _is_written_inside(node: etree._Element, around: _Around) -> bool:
    """Checks whether Word writes field elements inside an element.

    Returns:
        True if it does.
    """
    tag = str(node.tag)
    written = tag in elements.AROUND_FIELDS or (
        tag.startswith(markup.MATH) and not tag.endswith("Pr")
    )
    # A text box starts afresh, whatever drawing elements hold it.
    return written and (around.written or tag == elements.TEXT_BOX)


def _inside(
    node: etree._Element, around: _Around, reading: readings.Reading
) -> None:
    written = _is_written_inside(node, around)
    if written != around.written:
        around = around._replace(written=written)
    if node.tag == elements.ALTERNATIVES:
        _alternatives(node, around, reading)
    elif node.tag in elements.STORIES:
        _story(node, around)
    else:
        _children(node, around, reading)


def _holds_nothing(node: etree._Element) -> bool:
    """Checks for an empty element in a line of text.

    Returns:
        True if it is one, with at most settings in it, or marks outside a
        run. Such an element keeps the changes on its two sides apart.
    """
    if node.tag not in elements.IN_LINE:
        return False
    # A mark in a run parts changes by itself, but not the change it is in.
    marks = frozenset() if node.tag in elements.RUNS else elements.MARKERS
    for child in node.iterchildren(etree.Element):
        if child.tag not in marks and not _is_skipped(str(child.tag)):
            return False
    return True


def _walk(
    node: etree._Element, around: _Around, reading: readings.Reading
) -> None:
    """Reads what a judged element holds, but not what follows it."""
    if node.tag in elements.FIELD:
        _field_element(node, around, reading)
    elif node.tag not in elements.CODE_CONTAINERS:
        _other(node, around, reading)
    # A field element can have just started a code.
    text = node.text
    if text and node.tag not in elements.LETTERED and around.in_code(reading):
        _require_no_letters(text)
    if node.tag not in elements.READ_WHOLE:
        # Parted before and after, whichever changes are around it.
        parts_changes = _holds_nothing(node) or equations.parts_changes(node)
        if parts_changes:
            reading.enter(())
        _inside(node, around, reading)
        if parts_changes:
            reading.enter(())
    if node.tag == elements.PARAGRAPH:
        around.inside(tracked_changes.recorded(node)).enter(reading)
        reading.space(" ")


def _is_skipped(tag: str) -> bool:
    """Checks for Word's or math's own properties, or a field's own data.

    Returns:
        True if the element is not walked into.
    """
    if tag in elements.FIELD_DATA:
        return True
    return tag.startswith((markup.WORD, markup.MATH)) and tag.endswith("Pr")


def _skipped(
    node: etree._Element, around: _Around, reading: readings.Reading
) -> None:
    """Judges an element that is not walked into."""
    if not around.in_code(reading):
        return
    refusals.require_field(node.tag in elements.SETTINGS_IN_CODE)
    # A field's data is written as letters, and holds no elements.
    if node.tag != elements.STORED_TEXT or len(node) > 0:
        _require_no_letters(_letters(node))


def _named(
    node: etree._Element, around: _Around, reading: readings.Reading
) -> None:
    """Judges an element with a name, then walks into it if it is read."""
    tag = str(node.tag)
    if changes := tracked_changes.around_content(node):
        around = around.inside(changes)
    if tag.endswith("Pr") or tag in elements.FIELD_DATA:
        # Neither is read, so neither can hold a field.
        refusals.require_field(next(node.iter(*elements.FIELD), None) is None)
    if _is_skipped(tag):
        _skipped(node, around, reading)
    else:
        refusals.require_field(
            tag in elements.ALLOWED_IN_CODE or not around.in_code(reading)
        )
        _walk(node, around, reading)


def _element(
    node: etree._Element, around: _Around, reading: readings.Reading
) -> None:
    """Judges one element and what follows it, then walks into it.

    Every element is met here, so what a code can hold is decided here.
    """
    # A comment or an instruction to software has no name, and is not read.
    if isinstance(node.tag, str):
        _named(node, around, reading)
    # What follows the element is outside any change that it is.
    if node.tail and around.in_code(reading):
        _require_no_letters(node.tail)


def check(root: etree._Element) -> None:
    """Refuses a part with a field that is not allowed.

    Raises:
        errors.RefusedError: A field element is where Word writes none, or some
            way of reading the part has a field that is not allowed.
    """
    found = False
    names = (etree.QName(tag).localname for tag in elements.FIELD)
    for node in root.iter(*(f"{{*}}{name}" for name in names)):
        # Word's own namespace is the only one that is read.
        refusals.require_field(node.tag in elements.FIELD)
        found = True
    if found:
        written = str(root.tag) in elements.AROUND_FIELDS
        _story(root, _Around(written=written))
