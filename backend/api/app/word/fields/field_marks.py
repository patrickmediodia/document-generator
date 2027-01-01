"""Reads what each Word field of a checked part is made of."""

import dataclasses

from lxml import etree

from app.word import markup
from app.word.rules import elements

_KIND = f"{markup.WORD}fldCharType"
_SHOWN = elements.TEXT | elements.SPACES
_REMOVED = (f"{markup.WORD}del", f"{markup.WORD}moveFrom")


@dataclasses.dataclass(eq=False)
class Field:
    """A field that stands in no other field's code."""

    code: str = ""
    # Whether it has a saved result, which can be empty.
    saved: bool = False
    # Whether its code holds another field.
    nested: bool = False
    # A simple field's element, or else the marks and what the code holds.
    parts: list[etree._Element] = dataclasses.field(default_factory=list)


class _UnclearError(Exception):
    """The marks do not say what each field holds."""


class _Reader:
    """Follows the marks of a part, in document order."""

    def __init__(self) -> None:
        self.fields: list[Field] = []
        self._open: list[Field] = []

    def read(self, node: etree._Element) -> None:
        """Takes in a field element, or text or a space that a code can hold.

        Raises:
            _UnclearError: The marks do not pair plainly.
        """
        # The outermost field whose code this stands in.
        coded = next((field for field in self._open if not field.saved), None)
        kind = node.get(_KIND) if node.tag == elements.FIELD_MARK else None
        self._take(node, kind, coded)
        self._keep_part(node, kind, coded)
        if kind == "separate":
            self._open[-1].saved = True
        elif kind == "end":
            self._open.pop()

    def _take(
        self, node: etree._Element, kind: str | None, coded: Field | None
    ) -> None:
        """Adds what a node says to the fields."""
        if kind == "begin":
            self._open.append(Field())
            self._add(self._open[-1], coded)
        elif kind is not None:
            self._require_open(kind)
        elif node.tag == elements.SIMPLE_FIELD:
            self._add_simple(node, coded)
        elif node.tag == elements.CODE:
            self._add_code(node, coded)

    def _keep_part(
        self, node: etree._Element, kind: str | None, coded: Field | None
    ) -> None:
        """Notes what goes when a field gives way to its result."""
        if coded is not None:
            # Tab stops in a paragraph's settings are no part of a code.
            if node.tag not in _SHOWN or _is_in_run(node):
                coded.parts.append(node)
        elif kind is not None:
            self._open[-1].parts.append(node)

    def finish(self) -> list[Field]:
        """Ends the part.

        Returns:
            Its fields.

        Raises:
            _UnclearError: A field never ends.
        """
        if self._open:
            raise _UnclearError
        return self.fields

    def _add(self, field: Field, coded: Field | None) -> None:
        if coded is None:
            self.fields.append(field)
        else:
            coded.nested = True

    def _add_simple(self, node: etree._Element, coded: Field | None) -> None:
        held = any(
            child.tag not in elements.FIELD_DATA
            for child in node.iterchildren(etree.Element)
        )
        instruction = node.get(f"{markup.WORD}instr", "")
        self._add(Field(instruction, saved=held, parts=[node]), coded)

    def _add_code(self, node: etree._Element, coded: Field | None) -> None:
        if coded is None:
            raise _UnclearError
        if coded is self._open[-1]:
            coded.code += node.text or ""

    def _require_open(self, kind: str) -> None:
        if not self._open or (kind == "separate" and self._open[-1].saved):
            raise _UnclearError


def _is_in_run(node: etree._Element) -> bool:
    return markup.parent_of(node).tag in elements.RUNS


def read(root: etree._Element) -> list[Field] | None:
    """Reads the fields of a part.

    Returns:
        The fields, or None if a tracked removal or an unusual order of marks
        leaves it uncertain what each one holds.
    """
    if next(root.iter(*elements.FIELD), None) is None:
        return []
    if next(root.iter(*_REMOVED), None) is not None:
        return None
    reader = _Reader()
    try:
        for node in root.iter(*elements.FIELD, *_SHOWN):
            reader.read(node)
        return reader.finish()
    except _UnclearError:
        return None
