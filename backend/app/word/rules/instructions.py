"""Reads the instruction of each Word field in a part."""

from collections.abc import Iterator
import dataclasses

from lxml import etree

_WORD = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
# Stands in a field's instruction for a field nested in it.
NESTED = "\x00"


@dataclasses.dataclass
class _OpenField:
    """A field whose end has not been read."""

    current: list[str] = dataclasses.field(default_factory=list)
    deleted: list[str] = dataclasses.field(default_factory=list)
    # The instruction is over once the result starts.
    has_result: bool = False

    def instructions(self) -> Iterator[str]:
        """Yields the deleted and the current instruction, each on its own."""
        if self.deleted:
            yield "".join(self.deleted)
        if self.current or not self.deleted:
            yield "".join(self.current)


def _mark_nested(open_fields: list[_OpenField]) -> None:
    if open_fields and not open_fields[-1].has_result:
        open_fields[-1].current.append(NESTED)


def read(root: etree._Element) -> Iterator[str]:
    """Yields the instruction of every Word field in a part.

    A complex field spreads its instruction over several elements, and fields
    nest, so each open field collects its own text.

    Yields:
        Each instruction, with a mark where a nested field stands.
    """
    open_fields: list[_OpenField] = []
    for node in root.iter(
        f"{_WORD}fldSimple",
        f"{_WORD}fldChar",
        f"{_WORD}instrText",
        f"{_WORD}delInstrText",
    ):
        mark = node.get(f"{_WORD}fldCharType")
        if node.tag == f"{_WORD}fldSimple":
            _mark_nested(open_fields)
            yield node.get(f"{_WORD}instr", "")
        elif mark == "begin":
            _mark_nested(open_fields)
            open_fields.append(_OpenField())
        elif not open_fields:
            continue
        elif node.tag == f"{_WORD}instrText":
            open_fields[-1].current.append(node.text or "")
        elif node.tag == f"{_WORD}delInstrText":
            open_fields[-1].deleted.append(node.text or "")
        elif mark == "separate":
            open_fields[-1].has_result = True
        elif mark == "end":
            yield from open_fields.pop().instructions()
    for unclosed in reversed(open_fields):
        yield from unclosed.instructions()
