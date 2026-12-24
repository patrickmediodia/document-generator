"""Reads the instruction of every Word field in a part, piece by piece.

Word can show a part's text in more than one way: each AlternateContent branch
is one alternative, and each tracked change can be accepted or rejected. A
field therefore begins and ends inside one branch or text box, and each piece
of its instruction carries the tracked changes it depends on. A field element
anywhere Word does not write one refuses the document.
"""

from collections.abc import Iterator
import dataclasses
import itertools

from lxml import etree

from app import errors
from app.word.rules import refusals

_WORD = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
_MATH = "{http://schemas.openxmlformats.org/officeDocument/2006/math}"
_COMPATIBILITY = "{http://schemas.openxmlformats.org/markup-compatibility/2006}"
_ALTERNATE = f"{_COMPATIBILITY}AlternateContent"
# Stands in a field's instruction for a field nested in it.
NESTED = "\x00"

_SIMPLE = f"{_WORD}fldSimple"
_CHARACTER = f"{_WORD}fldChar"
_INSTRUCTION = f"{_WORD}instrText"
_DELETED_INSTRUCTION = f"{_WORD}delInstrText"
_FIELD_NAMES = ("fldSimple", "fldChar", "instrText", "delInstrText")
_FIELD_ELEMENTS = frozenset(_WORD + name for name in _FIELD_NAMES)
_TEXT = (f"{_WORD}t", f"{_WORD}delText", f"{_MATH}t")

_TEXT_BOX = f"{_WORD}txbxContent"
# A field begins and ends inside one of these.
_STORIES = frozenset(
    [
        _TEXT_BOX,
        _SIMPLE,
        f"{_COMPATIBILITY}Choice",
        f"{_COMPATIBILITY}Fallback",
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
# A change adds content, which rejecting it removes, or removes content.
_ADDING = (f"{_WORD}ins", f"{_WORD}moveTo")
_REMOVING = (f"{_WORD}del", f"{_WORD}moveFrom")
# A table row or cell records its change in its properties.
_MARKED = {
    f"{_WORD}tr": (f"{_WORD}trPr", f"{_WORD}ins", f"{_WORD}del"),
    f"{_WORD}tc": (f"{_WORD}tcPr", f"{_WORD}cellIns", f"{_WORD}cellDel"),
}


@dataclasses.dataclass(frozen=True)
class Change:
    """One tracked change."""

    number: int
    # Accepting the change keeps what it adds and drops what it removes.
    adds: bool


@dataclasses.dataclass(frozen=True)
class Piece:
    """Part of a field's instruction."""

    text: str
    # The changes, beyond the field's own, that decide whether it is there.
    changes: frozenset[Change]


@dataclasses.dataclass
class _OpenField:
    """A field whose end has not been read."""

    changes: frozenset[Change]
    pieces: list[Piece] = dataclasses.field(default_factory=list)
    # The instruction is over once the result starts.
    has_result: bool = False

    def add(self, text: str, changes: frozenset[Change]) -> None:
        self.pieces.append(Piece(text, changes - self.changes))


@dataclasses.dataclass(frozen=True)
class _Place:
    """What surrounds an element."""

    changes: frozenset[Change] = frozenset()
    # Word writes field elements here.
    written: bool = True
    # A field around this story has not reached its result.
    in_outer_code: bool = False


def _require(holds: bool) -> None:
    """Refuses a field that Word would not have written this way.

    Raises:
        errors.RefusedError: The condition does not hold.
    """
    if not holds:
        raise errors.RefusedError(*refusals.FIELD)


def _in_code(place: _Place, fields: list[_OpenField]) -> bool:
    return place.in_outer_code or bool(fields and not fields[-1].has_result)


def _kinds(changes: frozenset[Change]) -> set[bool]:
    return {change.adds for change in changes}


class _Reader:
    """Walks a part and yields each field's instruction."""

    def __init__(self) -> None:
        self._numbers = itertools.count()

    def story(
        self, node: etree._Element, place: _Place
    ) -> Iterator[list[Piece]]:
        """Reads content in which every field begins and ends.

        Yields:
            Each instruction.
        """
        fields: list[_OpenField] = []
        yield from self._children(node, place, fields)
        _require(not fields)

    def _children(
        self, node: etree._Element, place: _Place, fields: list[_OpenField]
    ) -> Iterator[list[Piece]]:
        for child in node:
            yield from self._element(child, place, fields)

    def _element(
        self, node: etree._Element, place: _Place, fields: list[_OpenField]
    ) -> Iterator[list[Piece]]:
        tag = node.tag
        if tag in _FIELD_ELEMENTS:
            parent = node.getparent()
            # AlternateContent holds only its branches.
            _require(place.written)
            _require(parent is None or parent.tag != _ALTERNATE)
        if tag == _SIMPLE:
            yield self._simple(node, place, fields)
        elif tag == _CHARACTER:
            yield from self._character(node, place, fields)
        elif tag in (_INSTRUCTION, _DELETED_INSTRUCTION):
            self._instruction(node, place, fields)
            return
        elif tag in _TEXT and _in_code(place, fields):
            _require(not str(node.xpath("string()")).strip())
        inside = self._enter(node, place, fields)
        if tag in _STORIES:
            yield from self.story(node, inside)
        else:
            yield from self._children(node, inside, fields)

    def _enter(
        self, node: etree._Element, place: _Place, fields: list[_OpenField]
    ) -> _Place:
        """Describes what surrounds the children of an element.

        Returns:
            Their place.
        """
        tag = str(node.tag)
        written = tag in _AROUND_FIELDS or (
            tag.startswith(_MATH) and not tag.endswith("Pr")
        )
        changes = place.changes | self._changes_of(node)
        # A text box starts afresh, whatever drawing elements hold it.
        written = written and (place.written or tag == _TEXT_BOX)
        if tag == _SIMPLE:
            # It holds a result, even inside another field's instruction.
            return _Place(changes, written)
        in_outer_code = place.in_outer_code
        if tag in _STORIES:
            in_outer_code = _in_code(place, fields)
            # Word writes no branch or text box inside an instruction.
            written = written and not in_outer_code
        return _Place(changes, written, in_outer_code)

    def _changes_of(self, node: etree._Element) -> frozenset[Change]:
        if node.tag in _ADDING or node.tag in _REMOVING:
            return frozenset([Change(next(self._numbers), node.tag in _ADDING)])
        if node.tag not in _MARKED:
            return frozenset()
        properties, added, removed = _MARKED[str(node.tag)]
        return frozenset(
            Change(next(self._numbers), mark.tag == added)
            for mark in node.iterfind(f"{properties}/*")
            if mark.tag in (added, removed)
        )

    def _simple(
        self, node: etree._Element, place: _Place, fields: list[_OpenField]
    ) -> list[Piece]:
        if fields and not fields[-1].has_result:
            fields[-1].add(NESTED, place.changes)
        return [Piece(node.get(f"{_WORD}instr", ""), frozenset())]

    def _character(
        self, node: etree._Element, place: _Place, fields: list[_OpenField]
    ) -> Iterator[list[Piece]]:
        kind = node.get(f"{_WORD}fldCharType")
        if kind == "begin":
            if fields and not fields[-1].has_result:
                fields[-1].add(NESTED, place.changes)
            fields.append(_OpenField(place.changes))
            return
        _require(kind in ("separate", "end") and bool(fields))
        # Otherwise accepting a change could leave half a field.
        _require(_kinds(place.changes) == _kinds(fields[-1].changes))
        if kind == "separate":
            fields[-1].has_result = True
        else:
            yield fields.pop().pieces

    def _instruction(
        self, node: etree._Element, place: _Place, fields: list[_OpenField]
    ) -> None:
        _require(bool(fields) and not fields[-1].has_result)
        _require(next(node.iterchildren(etree.Element), None) is None)
        if node.tag == _DELETED_INSTRUCTION:
            _require(False in _kinds(place.changes))
        # The string value leaves comments out and keeps the text after them.
        fields[-1].add(str(node.xpath("string()")), place.changes)


def read(root: etree._Element) -> Iterator[list[Piece]]:
    """Yields the instruction of every Word field in a part.

    Args:
        root: The part's root element.

    Yields:
        Each instruction, with a mark where a nested field stands.

    Raises:
        errors.RefusedError: A field element is where Word writes none.
    """
    found = False
    for node in root.iter(*(f"{{*}}{name}" for name in _FIELD_NAMES)):
        # Word's own namespace is the only one that is read.
        _require(node.tag in _FIELD_ELEMENTS)
        found = True
    if not found:
        return
    reader = _Reader()
    written = root.tag in _AROUND_FIELDS
    yield from reader.story(root, _Place(written=written))
