"""Collects the names and fields that stay as they are, by where they stand."""

from collections.abc import Iterator
import enum
import re
from typing import NamedTuple
import urllib.parse

from lxml import etree

from app.word import controls
from app.word import markers
from app.word import markup
from app.word import parts

MAX_QUOTED = 5
# Names counted of one kind, so that a document cannot make the app keep many.
MAX_COUNTED = 1_000
# Longer than what a notice quotes of a name.
_KEPT_LENGTH = 100


class Where(enum.Enum):
    """The kinds of place, in the order that their notices come."""

    LINK = enum.auto()
    COMMENT = enum.auto()
    PICTURE = enum.auto()
    PROPERTY = enum.auto()
    INSTRUCTION = enum.auto()
    FIELD = enum.auto()
    CONTROL = enum.auto()


class Group(NamedTuple):
    """What was found in one kind of place."""

    where: Where
    # The first few names, as they are written.
    names: list[str]
    # How many more there are, and whether the count stopped short of them.
    more: int
    is_over: bool


_HYPERLINK = f"{markup.OFFICE_RELATIONSHIPS}/hyperlink"
_COMMENTS = f"{markup.WORD}comments"
_PACKAGE = "http://schemas.openxmlformats.org/package/2006"
_OFFICE = "http://schemas.openxmlformats.org/officeDocument/2006"
_DC = "{http://purl.org/dc/elements/1.1/}"
# The elements of each properties part that hold what people type. Every
# element of the custom ones does.
_PROPERTIES = {
    f"{{{_PACKAGE}/metadata/core-properties}}coreProperties": (
        f"{_DC}title",
        f"{_DC}subject",
    ),
    f"{{{_OFFICE}/extended-properties}}Properties": (
        f"{{{_OFFICE}/extended-properties}}Company",
    ),
    f"{{{_OFFICE}/custom-properties}}Properties": ("*",),
}
_PARAGRAPH = f"{markup.WORD}p"
_TEXTS = (*markers.TEXT_ELEMENTS, f"{markup.MATH}t")
_FIELD_MARK = f"{markup.WORD}fldChar"
_SIMPLE_FIELD = f"{markup.WORD}fldSimple"
_CODE = f"{markup.WORD}instrText"
_VML = "{urn:schemas-microsoft-com:vml}"
# The attributes that describe a drawing and an older picture.
_DRAWING_WORDS = ("descr", "title")
_PICTURE_WORDS = ("alt", "title", f"{markup.OFFICE_VML}title")
_STORY = (
    *controls.REMOVED,
    _FIELD_MARK,
    _SIMPLE_FIELD,
    _CODE,
    "{*}docPr",
    "{*}cNvPr",
    f"{_VML}*",
)
_MERGE_NAME = re.compile(r'\s*(?:"([^"]*)"|([^\s"\\]+))?')


def _paragraph_texts(root: etree._Element) -> Iterator[str]:
    """Joins the text of each paragraph, without what was removed.

    Yields:
        The text of each paragraph. One inside another is by itself.
    """
    open_paragraphs: list[list[str]] = []
    walker = etree.iterwalk(
        root,
        events=("start", "end"),
        tag=(*controls.REMOVED, _PARAGRAPH, *_TEXTS),
    )
    for event, node in walker:
        if node.tag == _PARAGRAPH:
            if event == "start":
                open_paragraphs.append([])
            else:
                yield "".join(open_paragraphs.pop())
        elif event == "start" and node.tag in controls.REMOVED:
            walker.skip_subtree()
        elif event == "start" and open_paragraphs:
            # Only text elements have text that counts; a break parts names.
            text = node.text if str(node.tag).endswith("}t") else "\n"
            open_paragraphs[-1].append(text or "")


def _form_field_name(mark: etree._Element) -> str | None:
    """Reads the name of an older form field.

    Returns:
        The name, which can be empty, or None if the mark starts none.
    """
    data = mark.find(f"{markup.WORD}ffData")
    if data is None:
        return None
    name = data.find(f"{markup.WORD}name")
    return "" if name is None else name.get(f"{markup.WORD}val", "")


class LeftNames:
    """The names and fields found so far, without copies."""

    def __init__(self) -> None:
        """Starts with nothing found."""
        # What is quoted of each name, by what tells the names apart.
        self._found: dict[Where, dict[str, str]] = {}

    def add(self, where: Where, text: str, key: str | None = None) -> None:
        """Takes in one name, field or control.

        Args:
            where: The kind of place.
            text: What a notice can quote of it.
            key: What tells it from the others, if not its text.
        """
        kept = text[: _KEPT_LENGTH + 1]
        found = self._found.setdefault(where, {})
        if len(found) <= MAX_COUNTED:
            found.setdefault(
                kept if key is None else key,
                kept if len(found) < MAX_QUOTED else "",
            )

    def _add_markers(self, where: Where, text: str) -> None:
        for marker in markers.read(text):
            self.add(where, marker.name, marker.key)

    def _add_instruction(self, instruction: str, where: Where | None) -> None:
        """Takes in one field's instruction.

        Args:
            instruction: The whole instruction.
            where: The kind of place, if the part decides it.
        """
        code, _, rest = instruction.strip().partition(" ")
        if where is None and code.upper() == "MERGEFIELD":
            # It matches at the start, as every part of it is optional.
            _, quoted, bare, switches = _MERGE_NAME.split(rest, maxsplit=1)
            self.add(Where.FIELD, quoted or bare or "")
            self._add_markers(Where.INSTRUCTION, switches)
        elif code.upper() == "HYPERLINK":
            address = urllib.parse.unquote(instruction)
            self._add_markers(where or Where.LINK, address)
        else:
            self._add_markers(where or Where.INSTRUCTION, instruction)

    def _add_description(self, node: etree._Element, where: Where) -> None:
        tag = str(node.tag)
        words = _PICTURE_WORDS if tag.startswith(_VML) else _DRAWING_WORDS
        for attribute in words:
            self._add_markers(where, node.get(attribute, ""))

    def read_story(
        self, root: etree._Element, where: Where | None = None
    ) -> None:
        """Reads the instructions and picture descriptions of one part.

        Args:
            root: The part's root element.
            where: The kind of place, if the part decides it.
        """
        # The pieces of each instruction that is open, the innermost last.
        codes: list[list[str]] = []
        walker = etree.iterwalk(root, events=("start",), tag=_STORY)
        for _, node in walker:
            if node.tag in controls.REMOVED:
                walker.skip_subtree()
            elif node.tag == _CODE:
                if codes:
                    codes[-1].append(node.text or "")
            elif node.tag == _FIELD_MARK:
                self._add_field_mark(node, codes, where)
            elif node.tag == _SIMPLE_FIELD:
                instruction = node.get(f"{markup.WORD}instr", "")
                self._add_instruction(instruction, where)
            else:
                self._add_description(node, where or Where.PICTURE)
        for pieces in codes:
            self._add_instruction("".join(pieces), where)

    def _add_field_mark(
        self,
        mark: etree._Element,
        codes: list[list[str]],
        where: Where | None,
    ) -> None:
        """Follows where the instructions of complex fields start and end."""
        kind = mark.get(f"{markup.WORD}fldCharType")
        if kind == "begin":
            if codes:
                # No name reaches across a field inside an instruction.
                codes[-1].append("\n")
            codes.append([])
            name = _form_field_name(mark)
            if name is not None and where is None:
                self.add(Where.FIELD, name)
        elif codes:
            self._add_instruction("".join(codes[-1]), where)
            # What follows the separator is the field's result.
            codes[-1].clear()
            if kind == "end":
                codes.pop()

    def _add_comments(self, root: etree._Element) -> None:
        for text in _paragraph_texts(root):
            self._add_markers(Where.COMMENT, text)
        self.read_story(root, Where.COMMENT)

    def _add_links(self, root: etree._Element) -> None:
        for node in parts.relationship_elements(root):
            if node.get("Type") == _HYPERLINK:
                address = urllib.parse.unquote(node.get("Target", ""))
                self._add_markers(Where.LINK, address)

    def read(self, root: etree._Element) -> None:
        """Reads a part that holds no fields to fill.

        Those are links, comments and properties. Any other is passed over.
        """
        if root.tag == _COMMENTS:
            self._add_comments(root)
        elif root.tag in _PROPERTIES:
            for node in root.iter(*_PROPERTIES[str(root.tag)]):
                self._add_markers(Where.PROPERTY, "".join(node.itertext()))
        else:
            self._add_links(root)

    def groups(self) -> Iterator[Group]:
        """Puts together what was found.

        Yields:
            Each kind of place that something was found in, in order.
        """
        for where in Where:
            if found := self._found.get(where):
                yield Group(
                    where,
                    list(found.values())[:MAX_QUOTED],
                    max(min(len(found), MAX_COUNTED) - MAX_QUOTED, 0),
                    len(found) > MAX_COUNTED,
                )
