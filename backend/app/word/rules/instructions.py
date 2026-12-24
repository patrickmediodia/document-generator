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
from app.word.rules import readings

_MATH = "{http://schemas.openxmlformats.org/officeDocument/2006/math}"
_ALTERNATE = f"{markup.COMPATIBILITY}AlternateContent"
_CHOICE = f"{markup.COMPATIBILITY}Choice"
_FALLBACK = f"{markup.COMPATIBILITY}Fallback"

_SIMPLE = f"{markup.WORD}fldSimple"
_CHARACTER = f"{markup.WORD}fldChar"
_INSTRUCTION = f"{markup.WORD}instrText"
_DELETED_INSTRUCTION = f"{markup.WORD}delInstrText"
_FIELD_NAMES = ("fldSimple", "fldChar", "instrText", "delInstrText")
_FIELD_ELEMENTS = frozenset(markup.WORD + name for name in _FIELD_NAMES)
_TEXT = frozenset([f"{markup.WORD}t", f"{markup.WORD}delText", f"{_MATH}t"])
_SPACES = frozenset(markup.WORD + name for name in ("tab", "ptab", "br", "cr"))

_TEXT_BOX = f"{markup.WORD}txbxContent"
# A field begins and ends inside one of these.
_STORIES = frozenset(
    [
        _TEXT_BOX,
        *(
            markup.WORD + name
            for name in (
                "hdr",
                "ftr",
                "footnote",
                "endnote",
                "comment",
                "docPartBody",
            )
        ),
    ]
)
# The elements, besides math, that Word writes around fields.
_AROUND_FIELDS = _STORIES | frozenset(
    [
        _ALTERNATE,
        _CHOICE,
        _FALLBACK,
        _SIMPLE,
        *(
            markup.WORD + name
            for name in (
                "document",
                "body",
                "p",
                "r",
                "tbl",
                "tr",
                "tc",
                "sdt",
                "sdtContent",
                "hyperlink",
                "smartTag",
                "customXml",
                "ins",
                "del",
                "moveFrom",
                "moveTo",
                "dir",
                "bdo",
                "ruby",
                "rt",
                "rubyBase",
                "footnotes",
                "endnotes",
                "comments",
                "glossaryDocument",
                "docParts",
                "docPart",
            )
        ),
    ]
)
# The list of what a field's code can hold, in three parts: what is walked into,
# what is read, and markers that hold nothing a reader sees. Anything else is
# refused there, as are letters outside what is read. Content controls are not
# listed, because Word can replace their text with data kept elsewhere.
_CONTAINERS = frozenset(
    [
        _ALTERNATE,
        _CHOICE,
        _FALLBACK,
        _SIMPLE,
        *(
            markup.WORD + name
            for name in (
                "p",
                "r",
                "tbl",
                "tr",
                "tc",
                "hyperlink",
                "smartTag",
                "customXml",
                "ins",
                "del",
                "moveFrom",
                "moveTo",
                "dir",
                "bdo",
            )
        ),
        *(_MATH + name for name in ("oMathPara", "oMath", "r")),
    ]
)
_PIECES = _FIELD_ELEMENTS | _TEXT | _SPACES
# Their letters are read, so they need no other judging.
_LETTERED = _TEXT | {_INSTRUCTION, _DELETED_INSTRUCTION}
_MARKERS = frozenset(
    markup.WORD + name
    for name in (
        "tblGrid",
        "gridCol",
        "bookmarkStart",
        "bookmarkEnd",
        "proofErr",
        "permStart",
        "permEnd",
        "commentRangeStart",
        "commentRangeEnd",
        "commentReference",
        "lastRenderedPageBreak",
        "moveFromRangeStart",
        "moveFromRangeEnd",
        "moveToRangeStart",
        "moveToRangeEnd",
        "customXmlInsRangeStart",
        "customXmlInsRangeEnd",
        "customXmlDelRangeStart",
        "customXmlDelRangeEnd",
        "customXmlMoveFromRangeStart",
        "customXmlMoveFromRangeEnd",
        "customXmlMoveToRangeStart",
        "customXmlMoveToRangeEnd",
    )
)
_LISTED = _CONTAINERS | _PIECES | _MARKERS
# A content control, an equation and the arguments of its structures draw
# nothing that stays when what they hold is gone. One with nothing to read in it
# can show as an empty box, so it keeps the changes on each side of it apart.
_WRAPPERS = frozenset(
    [
        f"{markup.WORD}sdt",
        f"{markup.WORD}sdtContent",
        *(
            _MATH + name
            for name in (
                "oMath",
                "e",
                "num",
                "den",
                "sub",
                "sup",
                "deg",
                "lim",
                "fName",
                "mr",
            )
        ),
    ]
)
_RUNS = frozenset([f"{markup.WORD}r", f"{_MATH}r"])
# The data a field keeps beside its mark, which is no part of its code.
_FIELD_DATA = frozenset([f"{markup.WORD}fldData", f"{markup.WORD}ffData"])
# The settings a code's containers can have. They and the field's data are not
# walked, and hold nothing a reader sees.
_SETTINGS = _FIELD_DATA | frozenset(
    [
        *(
            markup.WORD + name
            for name in (
                "pPr",
                "rPr",
                "tblPr",
                "tblPrEx",
                "trPr",
                "tcPr",
                "smartTagPr",
                "customXmlPr",
            )
        ),
        *(_MATH + name for name in ("oMathParaPr", "rPr")),
    ]
)
_CHANGES = tuple(
    markup.WORD + name for name in ("ins", "del", "moveFrom", "moveTo")
)
_REMOVING = frozenset(
    markup.WORD + name for name in ("del", "moveFrom", "cellDel")
)
# Where a paragraph, table row or cell records its own change.
_MARKS = {
    f"{markup.WORD}p": f"{markup.WORD}pPr/{markup.WORD}rPr",
    f"{markup.WORD}tr": f"{markup.WORD}trPr",
    f"{markup.WORD}tc": f"{markup.WORD}tcPr",
}
_MARK_TAGS = frozenset(
    [*_CHANGES, f"{markup.WORD}cellIns", f"{markup.WORD}cellDel"]
)


class _Change(NamedTuple):
    """A tracked change. Neighbours that compare equal are shown as one."""

    tag: str
    author: object
    date: str | None


class _Around(NamedTuple):
    """What surrounds an element."""

    changes: tuple[_Change, ...] = ()
    # How many of the changes are around the whole story.
    outside: int = 0
    # Word writes field elements here.
    written: bool = True


def _change(node: etree._Element) -> _Change:
    # Without an author nothing says that two changes are one.
    author = node.get(f"{markup.WORD}author") or node
    return _Change(str(node.tag), author, node.get(f"{markup.WORD}date"))


def _marked(node: etree._Element) -> tuple[_Change, ...]:
    """Reads the change that a paragraph, row or cell records about itself.

    Returns:
        The change, or nothing.
    """
    path = _MARKS.get(str(node.tag))
    # A large document can be mostly empty paragraphs.
    if path is None or len(node) == 0:
        return ()
    return tuple(
        _change(mark)
        for mark in node.iterfind(f"{path}/*")
        if mark.tag in _MARK_TAGS
    )


def _drawn(node: etree._Element) -> tuple[_Change, ...]:
    """Reads the changes that a math structure records about what it draws.

    Returns:
        The changes, outermost first, or nothing.
    """
    tag = str(node.tag)
    if not tag.startswith(_MATH):
        return ()
    # Far quicker than a path, and a large document can hold many structures.
    return tuple(
        _change(mark)
        for properties in node.iterchildren(f"{tag}Pr")
        for control in properties.iterchildren(f"{_MATH}ctrlPr")
        for mark in control.iter(*_CHANGES)
    )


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
        if child.tag in (_CHOICE, _FALLBACK):
            ways.append(functools.partial(branch, child))
        else:
            # Only the branches are read, so no field belongs elsewhere.
            _element(child, around._replace(written=False), reading)
    if node.find(_FALLBACK) is None:
        # A reader that understands no choice sees nothing.
        ways.append(lambda: None)
    _enter(around, reading)
    reading.fork(ways)


def _field_element(
    node: etree._Element, around: _Around, reading: readings.Reading
) -> None:
    refusals.require_field(around.written)
    _enter(around, reading)
    if node.tag == _SIMPLE:
        instruction = node.get(f"{markup.WORD}instr")
        refusals.require_field(instruction is not None)
        reading.begin()
        reading.code(str(instruction))
        reading.separate()
        reading.end()
        # Its content is the result.
        _story(node, around)
    elif node.tag == _CHARACTER:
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
        if node.tag == _DELETED_INSTRUCTION:
            refusals.require_field(
                any(change.tag in _REMOVING for change in around.changes)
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
    if node.tag in _TEXT:
        value = _string(node)
        if value.strip():
            reading.text()
        elif value:
            reading.space(value)
    elif node.tag in _SPACES:
        reading.space(" ")


def _is_skipped(tag: str) -> bool:
    """Checks for Word's or math's own properties, or a field's own data.

    Returns:
        True if the element is not walked into.
    """
    if tag in _FIELD_DATA:
        return True
    return tag.startswith((markup.WORD, _MATH)) and tag.endswith("Pr")


def _is_in_run(node: etree._Element) -> bool:
    parent = node.getparent()
    return parent is not None and parent.tag in _RUNS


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
    if tag in _CHANGES:
        inside = around._replace(changes=(*around.changes, _change(node)))
    elif tag != f"{markup.WORD}p" and (marked := _marked(node)):
        inside = around._replace(changes=around.changes + marked)
    here = inside.changes[inside.outside :]
    if tag.endswith("Pr") or tag in _FIELD_DATA:
        # Neither is read, so neither can hold a field.
        refusals.require_field(next(node.iter(*_FIELD_ELEMENTS), None) is None)
    if _is_skipped(tag):
        if reading.in_code(here):
            refusals.require_field(tag in _SETTINGS)
            # A field's data is written as letters, and holds no elements.
            if tag != f"{markup.WORD}fldData" or len(node) > 0:
                _require_no_letters(_string(node))
    else:
        refusals.require_field(tag in _LISTED or not reading.in_code(here))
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
    entered = reading.entered
    if tag in _FIELD_ELEMENTS:
        _field_element(node, around, reading)
    elif tag not in _CONTAINERS:
        # What can be seen keeps the changes before and after it apart, and
        # so does anything in a run. A math structure can be part of a change.
        if tag not in _WRAPPERS and (tag not in _MARKERS or _is_in_run(node)):
            # A large document enters mostly text, which holds no elements.
            drawn = _drawn(node) if len(node) else ()
            if drawn:
                changes = around.changes + drawn
                _enter(around._replace(changes=changes), reading)
            else:
                _enter(around, reading)
        # Outside a code, text and spaces change nothing.
        shown = tag in _TEXT or tag in _SPACES
        if shown and reading.in_code(around.changes[around.outside :]):
            _ordinary(node, reading)
    # A field element can have just started a code.
    text = node.text
    if (
        text
        and tag not in _LETTERED
        and reading.in_code(around.changes[around.outside :])
    ):
        _require_no_letters(text)
    if tag in (_INSTRUCTION, _DELETED_INSTRUCTION, _SIMPLE):
        return
    written = tag in _AROUND_FIELDS or (
        tag.startswith(_MATH) and not tag.endswith("Pr")
    )
    # A text box starts afresh, whatever drawing elements hold it.
    written = written and (around.written or tag == _TEXT_BOX)
    inside = around
    if written != around.written:
        inside = around._replace(written=written)
    if tag == _ALTERNATE:
        _alternatives(node, inside, reading)
    elif tag in _STORIES:
        _story(node, inside)
    else:
        _children(node, inside, reading)
    if tag in _WRAPPERS and reading.entered == entered:
        _enter(around, reading)
    if tag == f"{markup.WORD}p":
        _enter(around._replace(changes=around.changes + _marked(node)), reading)
        reading.space(" ")


def check(root: etree._Element) -> None:
    """Refuses a part with a field that is not allowed.

    Raises:
        errors.RefusedError: A field element is where Word writes none, or some
            way of reading the part has a field that is not allowed.
    """
    found = False
    for node in root.iter(*(f"{{*}}{name}" for name in _FIELD_NAMES)):
        # Word's own namespace is the only one that is read.
        refusals.require_field(node.tag in _FIELD_ELEMENTS)
        found = True
    if found:
        written = str(root.tag) in _AROUND_FIELDS
        _story(root, _Around(written=written))
