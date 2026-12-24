"""Walks a part and reads what its fields are made of, in document order.

A field element anywhere Word does not write one refuses the document. What
stands elsewhere is handed to `readings`, with the tracked changes around it.
"""

from collections.abc import Callable
import functools
from typing import NamedTuple

from lxml import etree

from app import errors
from app.word.rules import readings
from app.word.rules import refusals

_WORD = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
_MATH = "{http://schemas.openxmlformats.org/officeDocument/2006/math}"
_COMPATIBILITY = "{http://schemas.openxmlformats.org/markup-compatibility/2006}"
_ALTERNATE = f"{_COMPATIBILITY}AlternateContent"
_CHOICE = f"{_COMPATIBILITY}Choice"
_FALLBACK = f"{_COMPATIBILITY}Fallback"

_SIMPLE = f"{_WORD}fldSimple"
_CHARACTER = f"{_WORD}fldChar"
_INSTRUCTION = f"{_WORD}instrText"
_DELETED_INSTRUCTION = f"{_WORD}delInstrText"
_FIELD_NAMES = ("fldSimple", "fldChar", "instrText", "delInstrText")
_FIELD_ELEMENTS = frozenset(_WORD + name for name in _FIELD_NAMES)
_TEXT = frozenset([f"{_WORD}t", f"{_WORD}delText", f"{_MATH}t"])
_SPACES = frozenset(_WORD + name for name in ("tab", "ptab", "br", "cr"))
_SYMBOLS = frozenset(
    _WORD + name for name in ("sym", "noBreakHyphen", "softHyphen")
)

_TEXT_BOX = f"{_WORD}txbxContent"
# A field begins and ends inside one of these.
_STORIES = frozenset(
    [
        _TEXT_BOX,
        *(
            _WORD + name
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
            _WORD + name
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
_CHANGES = tuple(_WORD + name for name in ("ins", "del", "moveFrom", "moveTo"))
_REMOVING = frozenset(_WORD + name for name in ("del", "moveFrom", "cellDel"))
# Where a paragraph, table row or cell records its own change.
_MARKS = {
    f"{_WORD}p": f"{_WORD}pPr/{_WORD}rPr",
    f"{_WORD}tr": f"{_WORD}trPr",
    f"{_WORD}tc": f"{_WORD}tcPr",
}
_MARK_TAGS = frozenset([*_CHANGES, f"{_WORD}cellIns", f"{_WORD}cellDel"])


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


def _require(holds: bool) -> None:
    """Refuses a field that Word would not have written this way.

    Raises:
        errors.RefusedError: The condition does not hold.
    """
    if not holds:
        raise errors.RefusedError(*refusals.FIELD)


def _change(node: etree._Element) -> _Change:
    # Without an author nothing says that two changes are one.
    author = node.get(f"{_WORD}author") or node
    return _Change(str(node.tag), author, node.get(f"{_WORD}date"))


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
    _require(around.written)
    _enter(around, reading)
    if node.tag == _SIMPLE:
        instruction = node.get(f"{_WORD}instr")
        _require(instruction is not None)
        reading.begin()
        reading.code(str(instruction))
        reading.separate()
        reading.end()
        # Its content is the result.
        _story(node, around)
    elif node.tag == _CHARACTER:
        kind = node.get(f"{_WORD}fldCharType")
        _require(kind in ("begin", "separate", "end"))
        if kind == "begin":
            reading.begin()
        elif kind == "separate":
            reading.separate()
        else:
            reading.end()
    else:
        _require(next(node.iterchildren(etree.Element), None) is None)
        if node.tag == _DELETED_INSTRUCTION:
            _require(any(change.tag in _REMOVING for change in around.changes))
        # The string value leaves comments out and keeps the text after them.
        reading.code(str(node.xpath("string()")))


def _ordinary(node: etree._Element, reading: readings.Reading) -> None:
    """Reads what is not a field element but can stand in a code."""
    if node.tag in _TEXT:
        value = str(node.xpath("string()"))
        if value.strip():
            reading.text()
        elif value:
            reading.space()
    elif node.tag in _SPACES:
        reading.space()
    elif node.tag in _SYMBOLS:
        reading.text()


def _element(
    node: etree._Element, around: _Around, reading: readings.Reading
) -> None:
    tag = str(node.tag)
    if tag.endswith("Pr"):
        # Properties are not read, so they cannot hold a field.
        _require(next(node.iter(*_FIELD_ELEMENTS), None) is None)
        return
    if tag in _CHANGES:
        around = around._replace(changes=(*around.changes, _change(node)))
    elif marked := _marked(node) if tag != f"{_WORD}p" else ():
        around = around._replace(changes=around.changes + marked)
    if tag in _FIELD_ELEMENTS:
        _field_element(node, around, reading)
        return
    parent = node.getparent()
    if parent is not None and parent.tag == f"{_WORD}r":
        # Anything in a run keeps the changes before and after it apart.
        _enter(around, reading)
        _ordinary(node, reading)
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
    if tag == f"{_WORD}p":
        _enter(around._replace(changes=around.changes + _marked(node)), reading)
        reading.space()


def check(root: etree._Element) -> None:
    """Refuses a part with a field that is not allowed.

    Raises:
        errors.RefusedError: A field element is where Word writes none, or some
            way of reading the part has a field that is not allowed.
    """
    found = False
    for node in root.iter(*(f"{{*}}{name}" for name in _FIELD_NAMES)):
        # Word's own namespace is the only one that is read.
        _require(node.tag in _FIELD_ELEMENTS)
        found = True
    if found:
        written = str(root.tag) in _AROUND_FIELDS
        _story(root, _Around(written=written))
